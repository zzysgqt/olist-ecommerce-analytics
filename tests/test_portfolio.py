"""Offline checks for SQL behavior and the published Olist snapshot."""
import csv
import json
import re
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / "case_studies/delivery_route_risk"


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


class PortfolioTests(unittest.TestCase):
    def test_route_sql(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript("""
            CREATE TABLE orders(order_id, customer_id, order_status,
                order_delivered_customer_date, order_estimated_delivery_date);
            CREATE TABLE order_items(order_id, seller_id);
            CREATE TABLE customers(customer_id, customer_state);
            CREATE TABLE sellers(seller_id, seller_state);
            CREATE TABLE order_reviews(order_id, review_score);
            INSERT INTO customers VALUES (1,'RJ'), (2,'BA');
            INSERT INTO sellers VALUES (1,'SP'), (2,'MG');
            INSERT INTO order_reviews VALUES (1,1), (1,3), (2,5);
        """)
        # 100 eligible orders to RJ, 99 to BA, then three ineligible orders.
        db.executemany("INSERT INTO orders VALUES (?,?,?,?,?)", [
            (i, 2 if 101 <= i <= 199 else 1,
             "canceled" if i == 200 else "delivered",
             None if i == 201 else "2018-03-04" if i == 1 else "2018-03-01",
             "2018-03-01") for i in range(1, 203)
        ])
        db.execute("INSERT INTO order_items SELECT order_id, 1 FROM orders")
        db.execute("INSERT INTO order_items VALUES (1,1), (202,2)")
        result = db.execute((CASE / "code/route_priority.sql").read_text(encoding="utf8"))
        self.assertEqual([tuple(row) for row in result],
                         [("SP → RJ", "SP", "RJ", 100, 1, 1, 3, 2, 1, 50)])

    def test_dashboard_matches_csv(self):
        html = (CASE / "dashboard.html").read_text(encoding="utf8")
        payload, _ = json.JSONDecoder().raw_decode(html.split("window.ROUTE_DATA =", 1)[1].lstrip())
        data = rows(CASE / "data/route_priority.csv")
        routes = {r["route"]: r for r in payload["routes"]}
        self.assertEqual(len(routes), len(payload["routes"]))
        self.assertEqual(len(routes), len(data))
        self.assertEqual(len(routes), 70)
        self.assertEqual(set(routes), {r["route"] for r in data})
        fields = {"order_count": "orderCount", "late_orders": "lateOrders",
                  "late_rate_pct": "lateRate", "avg_late_days": "avgLateDays",
                  "reviewed_order_count": "reviewedOrders",
                  "low_review_orders": "lowReviewOrders", "low_review_rate_pct": "lowReviewRate"}
        for row in data:
            route = routes[row["route"]]
            self.assertEqual(row["route"], f"{route['sellerState']} → {route['customerState']}")
            for source, key in fields.items():
                value = float(row[source]) if row[source] else None
                self.assertEqual(route[key], value, (row["route"], key))
        totals = payload["meta"]["totals"]
        for key in ("orderCount", "lateOrders", "reviewedOrders", "lowReviewOrders"):
            self.assertEqual(sum(r[key] for r in routes.values()), totals[key])
        self.assertEqual(round(100 * totals["lateOrders"] / totals["orderCount"], 2),
                         totals["lateRate"])

    def test_review_denominators(self):
        delivery = rows(ROOT / "outputs/tables/delivery_review.csv")
        self.assertEqual(sum(int(r["order_count"]) for r in delivery), 96470)
        for on_time, expected in [(True, 9.19), (False, 53.99)]:
            group = [r for r in delivery if (r["delay_bucket"] == "On time") == on_time]
            low = sum(int(r["low_review_orders"]) for r in group)
            reviewed = sum(int(r["reviewed_order_count"]) for r in group)
            self.assertEqual(round(100 * low / reviewed, 2), expected)

    def test_readme_paths(self):
        for page in (ROOT / "README.md", ROOT / "README.en.md", CASE / "README.md"):
            text = page.read_text(encoding="utf8")
            for link in re.findall(r"\]\(([^)]+)\)", text):
                if link.startswith("#"):
                    self.assertIn("## " + link[1:], text)
                elif not link.startswith("https://"):
                    self.assertTrue((page.parent / link).exists(), (page, link))
