"""Validate the committed portfolio outputs against the local SQLite database."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd
from pandas.testing import assert_frame_equal


ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = ROOT / "data" / "processed" / "olist.db"
SQL_DIR = ROOT / "sql"
TABLE_DIR = ROOT / "outputs" / "tables"


def run_query(connection: sqlite3.Connection, sql_file: str) -> pd.DataFrame:
    query = (SQL_DIR / sql_file).read_text(encoding="utf-8")
    return pd.read_sql_query(query, connection)


def compare_output(actual: pd.DataFrame, csv_name: str) -> None:
    csv_path = TABLE_DIR / csv_name
    if not csv_path.exists():
        raise FileNotFoundError(f"Missing committed output: {csv_path}")

    expected = pd.read_csv(csv_path)
    assert_frame_equal(
        actual.reset_index(drop=True),
        expected.reset_index(drop=True),
        check_dtype=False,
        check_exact=False,
        rtol=1e-7,
        atol=1e-7,
    )
    print(f"PASS  {csv_name} ({len(actual):,} rows)")


def main() -> None:
    if not DATABASE_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DATABASE_PATH}. Run scripts/build_database.py first."
        )

    with sqlite3.connect(DATABASE_PATH) as connection:
        monthly = run_query(connection, "12_monthly_kpi.sql")
        monthly = monthly.query("'2017-02' <= order_month <= '2018-07'").copy()
        rfm = run_query(connection, "21_customer_rfm_segmentation.sql")
        categories = run_query(connection, "22_category_performance.sql").head(10)
        delivery = run_query(connection, "24_delivery_review_relationship.sql")

    if monthly["order_month"].duplicated().any():
        raise AssertionError("Monthly KPI output is not one row per month.")
    if rfm["customer_segment"].duplicated().any():
        raise AssertionError("RFM output is not one row per segment.")
    if categories["category_name"].duplicated().any():
        raise AssertionError("Category output contains duplicate categories.")
    if int(delivery["order_count"].sum()) != 96_470:
        raise AssertionError("Delivery analysis no longer covers 96,470 orders.")

    compare_output(monthly, "monthly_kpi.csv")
    compare_output(rfm, "rfm_segments.csv")
    compare_output(categories, "top_categories.csv")
    compare_output(delivery, "delivery_review.csv")
    print("\nAll portfolio outputs match the database queries.")


if __name__ == "__main__":
    main()
