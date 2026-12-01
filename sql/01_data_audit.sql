-- 审计订单表的粒度、时间范围和状态分布。
-- 输出每种订单状态的订单数、客户记录数和购买日期范围，
-- 为后续成交口径提供依据。

SELECT
    order_status,
    COUNT(*) AS order_rows,
    COUNT(DISTINCT order_id) AS distinct_orders,
    COUNT(DISTINCT customer_id) AS distinct_customer_records,
    MIN(order_purchase_timestamp) AS first_purchase,
    MAX(order_purchase_timestamp) AS last_purchase
FROM orders
GROUP BY order_status
ORDER BY order_rows DESC;
