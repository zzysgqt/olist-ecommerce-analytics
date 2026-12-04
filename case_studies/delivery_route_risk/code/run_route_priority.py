# -*- coding: utf-8 -*-
"""
Rebuild and validate the delivery-route result table from the repository's
SQLite database:
  1. execute code/route_priority.sql
  2. export data/route_priority.csv
  3. generate data/validation_summary.txt

依赖：仅 Python 标准库（sqlite3、csv），无需安装 pandas。
Run from the case-study directory:
    python code/run_route_priority.py
"""

import csv
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

# 输出中文时避免 Windows 控制台编码报错
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# 本文件位于 <仓库>/case_studies/delivery_route_risk/code/ 下。
CASE_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
DB = REPO_ROOT / "data" / "processed" / "olist.db"
SQL_FILE = CASE_DIR / "code" / "route_priority.sql"
OUT_CSV = CASE_DIR / "data" / "route_priority.csv"
OUT_VALID = CASE_DIR / "data" / "validation_summary.txt"

COLUMNS = [
    "route", "seller_state", "customer_state", "order_count", "late_orders",
    "late_rate_pct", "avg_late_days", "reviewed_order_count",
    "low_review_orders", "low_review_rate_pct",
]


def main() -> None:
    if not DB.exists():
        raise FileNotFoundError(f"数据库不存在：{DB}")
    if not SQL_FILE.exists():
        raise FileNotFoundError(f"SQL 文件不存在：{SQL_FILE}")

    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    result = [dict(r) for r in con.execute(SQL_FILE.read_text(encoding="utf-8"))]

    # ---------- 1. 导出 CSV ----------
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        for row in result:
            writer.writerow({c: ("" if row[c] is None else row[c]) for c in COLUMNS})

    # ---------- 2. 独立复核 ----------
    def scalar(sql: str):
        return con.execute(sql).fetchone()[0]

    # 与 route_priority.sql 相同的订单级口径，用于检查是否膨胀
    base_cte = """
    WITH item_summary AS (
        SELECT order_id, COUNT(DISTINCT seller_id) AS seller_count, MIN(seller_id) AS seller_id
        FROM order_items GROUP BY order_id
    ),
    review_summary AS (
        SELECT order_id, AVG(review_score) AS avg_review_score
        FROM order_reviews WHERE review_score IS NOT NULL GROUP BY order_id
    ),
    order_base AS (
        SELECT o.order_id, s.seller_state, c.customer_state,
               CASE WHEN o.order_delivered_customer_date > o.order_estimated_delivery_date
                    THEN 1 ELSE 0 END AS is_late,
               r.avg_review_score
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        JOIN item_summary i ON o.order_id = i.order_id AND i.seller_count = 1
        JOIN sellers s ON i.seller_id = s.seller_id
        LEFT JOIN review_summary r ON o.order_id = r.order_id
        WHERE o.order_status = 'delivered'
          AND o.order_delivered_customer_date IS NOT NULL
          AND o.order_estimated_delivery_date IS NOT NULL
    )
    """

    order_rows = scalar(base_cte + "SELECT COUNT(*) FROM order_base")
    order_distinct = scalar(base_cte + "SELECT COUNT(DISTINCT order_id) FROM order_base")
    route_all = scalar(base_cte + """
        SELECT COUNT(*) FROM (
            SELECT DISTINCT seller_state, customer_state FROM order_base
        )
    """)
    excluded = con.execute(base_cte + """
        SELECT COUNT(*) AS route_count, COALESCE(SUM(n), 0) AS order_count
        FROM (
            SELECT seller_state, customer_state, COUNT(*) AS n
            FROM order_base GROUP BY seller_state, customer_state
            HAVING COUNT(*) < 100
        )
    """).fetchone()
    max_excluded = con.execute(base_cte + """
        SELECT seller_state || ' → ' || customer_state, COUNT(*) AS n
        FROM order_base GROUP BY seller_state, customer_state
        HAVING COUNT(*) < 100 ORDER BY n DESC LIMIT 1
    """).fetchone()
    delivered_dates = scalar("""
        SELECT COUNT(*) FROM orders
        WHERE order_status = 'delivered'
          AND order_delivered_customer_date IS NOT NULL
          AND order_estimated_delivery_date IS NOT NULL
    """)
    multi_seller = delivered_dates - order_rows

    order_sum = sum(r["order_count"] for r in result)
    late_sum = sum(r["late_orders"] for r in result)
    reviewed_sum = sum(r["reviewed_order_count"] for r in result)
    low_sum = sum(r["low_review_orders"] for r in result)

    # ---------- 3. 逐项校验 ----------
    checks = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append((name, "PASS" if ok else "FAIL", detail))

    routes = [r["route"] for r in result]
    check("route 唯一性", len(routes) == len(set(routes)),
          f"结果 {len(routes)} 行，去重后 {len(set(routes))} 个 route")
    check("最低样本量 order_count >= 100",
          all(r["order_count"] >= 100 for r in result),
          f"最小 {min(r['order_count'] for r in result)}，最大 {max(r['order_count'] for r in result)}")
    check("late_orders <= order_count",
          all(r["late_orders"] <= r["order_count"] for r in result),
          f"最大 late_orders = {max(r['late_orders'] for r in result)}")
    check("reviewed_order_count <= order_count",
          all(r["reviewed_order_count"] <= r["order_count"] for r in result), "全部满足")
    check("low_review_orders <= reviewed_order_count",
          all(r["low_review_orders"] <= r["reviewed_order_count"] for r in result), "全部满足")
    check("late_rate_pct 在 0~100",
          all(0 <= r["late_rate_pct"] <= 100 for r in result),
          f"范围 {min(r['late_rate_pct'] for r in result)} ~ {max(r['late_rate_pct'] for r in result)}")
    lows = [r["low_review_rate_pct"] for r in result if r["low_review_rate_pct"] is not None]
    check("low_review_rate_pct 在 0~100", all(0 <= v <= 100 for v in lows),
          f"范围 {min(lows)} ~ {max(lows)}")

    key_cols = ["route", "seller_state", "customer_state", "order_count", "late_orders",
                "late_rate_pct", "reviewed_order_count", "low_review_orders",
                "low_review_rate_pct"]
    null_keys = {c: sum(1 for r in result if r[c] is None) for c in key_cols}
    check("关键字段无 NULL", all(v == 0 for v in null_keys.values()),
          "关键字段 NULL 计数均为 0；avg_late_days 允许为空（无迟到订单）")

    check("百分比与分子分母一致",
          all(abs(r["late_rate_pct"] - round(100.0 * r["late_orders"] / r["order_count"], 2)) <= 0.01
              for r in result)
          and all(r["reviewed_order_count"] > 0
                  and abs(r["low_review_rate_pct"]
                          - round(100.0 * r["low_review_orders"] / r["reviewed_order_count"], 2)) <= 0.01
                  for r in result),
          "按四舍五入复核全部一致")

    check("订单级未发生连接膨胀", order_rows == order_distinct,
          f"order_base 行数 {order_rows}，去重 order_id {order_distinct}")
    check("结果订单总数与订单级明细一致",
          order_sum + excluded["order_count"] == order_rows,
          f"主结果 {order_sum} + 小样本 {excluded['order_count']} = "
          f"{order_sum + excluded['order_count']}，订单级明细 {order_rows}")
    check("多卖家订单已排除", multi_seller == delivered_dates - order_rows,
          f"可比较 {delivered_dates}，单卖家 {order_rows}，多卖家 {multi_seller}")
    check("Top 线路样本充足", all(r["order_count"] >= 100 for r in result[:10]),
          f"前 10 条最小 order_count = {min(r['order_count'] for r in result[:10])}")

    sp_rj = next((r for r in result if r["route"] == "SP → RJ"), None)
    ref_ok = sp_rj is not None and (
        sp_rj["order_count"] == 8048 and sp_rj["late_orders"] == 1258
        and sp_rj["late_rate_pct"] == 15.63 and sp_rj["avg_late_days"] == 12.98
        and sp_rj["low_review_rate_pct"] == 19.69
    )
    check("SP → RJ 与预期结果一致", ref_ok,
          "订单 8048 / 迟到 1258 / 15.63% / 平均迟到 12.98 天 / 低评分率 19.69%"
          if sp_rj else "结果中缺少 SP → RJ")

    all_pass = all(s == "PASS" for _, s, _ in checks)
    null_avg = [r["route"] for r in result if r["avg_late_days"] is None]

    # ---------- 4. 写校验摘要 ----------
    lines = [
        "配送线路优先级结果表 - 校验摘要",
        f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "数据库：data/processed/olist.db",
        "SQL：case_studies/delivery_route_risk/code/route_priority.sql",
        "结果文件：case_studies/delivery_route_risk/data/route_priority.csv",
        "",
        "一、总体信息",
        f"- 结果行数（线路数）：{len(result)}",
        f"- 参与聚合的单卖家已送达订单数：{order_rows}",
        f"- 可比较的 delivered 订单数（含多卖家）：{delivered_dates}",
        f"- 因多卖家被排除的订单数：{multi_seller}",
        f"- 全量线路数（未加样本门槛）：{route_all}；其中小样本线路 "
        f"{excluded['route_count']} 条、{excluded['order_count']} 单被排除",
        f"- 结果合计 order_count：{order_sum}；late_orders：{late_sum}；"
        f"reviewed_order_count：{reviewed_sum}；low_review_orders：{low_sum}",
        f"- 被样本门槛排除的最大线路：{max_excluded[0]}（{max_excluded[1]} 单）",
        "",
        "二、逐项检查",
    ]
    lines += [f"[{s}] {n}：{d}" for n, s, d in checks]
    lines += [
        "",
        "三、口径说明",
        "- 线路 = seller_state → customer_state；仅 order_status = 'delivered'。",
        "- 实际送达与预计送达均非空；仅保留 COUNT(DISTINCT seller_id)=1 的单卖家订单。",
        "- 迟到：实际送达时间 > 预计送达时间；avg_late_days 仅对迟到订单求平均。",
        "- 低评分：订单平均 review_score <= 2；分母为有评价订单数。",
        "- 主结果仅保留 order_count >= 100，按 late_orders 降序、late_rate_pct 降序。",
        "",
        "四、备注",
        f"- avg_late_days 为 NULL 的线路：{', '.join(null_avg) if null_avg else '无'}"
        "（无迟到订单时按口径保持 NULL，不填 0）。",
        "- 评价表存在一单多行，已先按 order_id 聚合平均评分；商品表已先按 order_id 聚合卖家数。",
        f"- 总体结论：{'全部校验通过' if all_pass else '存在未通过项，见上表'}。",
    ]
    OUT_VALID.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # ---------- 5. 控制台输出 ----------
    print(f"结果行数：{len(result)}")
    print(f"CSV 已导出：{OUT_CSV}")
    print(f"校验摘要已生成：{OUT_VALID}")
    for name, status, detail in checks:
        print(f"[{status}] {name}：{detail}")
    print(f"总体结论：{'全部校验通过' if all_pass else '存在未通过项'}")
    con.close()


if __name__ == "__main__":
    main()
