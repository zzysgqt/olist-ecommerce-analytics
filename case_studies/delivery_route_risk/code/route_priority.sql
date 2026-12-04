-- ============================================================================
-- 配送线路优先级结果表
-- 业务问题：哪些“卖家州 → 客户州”的配送线路应优先排查？
--
-- 统计口径：
-- 1. 只分析 orders.order_status = 'delivered' 的订单；
-- 2. 实际送达时间、预计送达时间均不能为空；
-- 3. 只保留单卖家订单（order_items 中 COUNT(DISTINCT seller_id) = 1）；
-- 4. 线路定义为 seller_state → customer_state；
-- 5. 实际送达时间 > 预计送达时间 视为迟到；
-- 6. 一笔订单的平均 review_score <= 2 视为低评分；
-- 7. 评价表可能一单多行，必须先按 order_id 聚合；
-- 8. 低评分率分母为有评价订单数，不是全部订单；
-- 9. 主结果只保留 order_count >= 100 的线路；
-- 10. 最终按迟到订单数降序、迟到率降序排列，一条线路一行。
--
-- 防膨胀设计：
--   order_items 与 order_reviews 都先聚合到“一单一行”，
--   再与 orders / customers / sellers 连接，保证订单粒度不重复。
-- ============================================================================

WITH
-- ---------------------------------------------------------------------------
-- CTE 1: item_summary
-- 订单明细聚合到一单一行：商品行数与去重卖家数。
-- 只有 seller_count = 1 的订单才是单卖家订单，其 seller_id 唯一可归属线路。
-- ---------------------------------------------------------------------------
item_summary AS (
    SELECT
        order_id,
        COUNT(*)                    AS item_count,
        COUNT(DISTINCT seller_id)   AS seller_count,
        MIN(seller_id)              AS seller_id   -- 单卖家订单中即该订单唯一卖家
    FROM order_items
    GROUP BY order_id
),

-- ---------------------------------------------------------------------------
-- CTE 2: review_summary
-- 评价聚合到一单一行：平均评分。空评分不参与平均，也不进入评价分母。
-- ---------------------------------------------------------------------------
review_summary AS (
    SELECT
        order_id,
        COUNT(*)                AS review_count,
        AVG(review_score)       AS avg_review_score
    FROM order_reviews
    WHERE review_score IS NOT NULL
    GROUP BY order_id
),

-- ---------------------------------------------------------------------------
-- CTE 3: order_base
-- 过滤后的订单粒度明细：每行一笔订单，带线路、迟到标记、迟到天数、评价。
-- 连接顺序：orders -> customers -> item_summary -> sellers -> review_summary
-- ---------------------------------------------------------------------------
order_base AS (
    SELECT
        o.order_id,
        s.seller_state,
        c.customer_state,
        CASE
            WHEN o.order_delivered_customer_date > o.order_estimated_delivery_date
                THEN 1
            ELSE 0
        END AS is_late,
        -- 迟到天数仅对迟到订单有意义；未迟到订单记 NULL，不填 0
        CASE
            WHEN o.order_delivered_customer_date > o.order_estimated_delivery_date
                THEN julianday(o.order_delivered_customer_date)
                     - julianday(o.order_estimated_delivery_date)
            ELSE NULL
        END AS late_days,
        r.avg_review_score
    FROM orders AS o
    INNER JOIN customers AS c
        ON o.customer_id = c.customer_id
    INNER JOIN item_summary AS i
        ON o.order_id = i.order_id
       AND i.seller_count = 1          -- 仅单卖家订单
    INNER JOIN sellers AS s
        ON i.seller_id = s.seller_id
    LEFT JOIN review_summary AS r
        ON o.order_id = r.order_id
    WHERE o.order_status = 'delivered'
      AND o.order_delivered_customer_date IS NOT NULL
      AND o.order_estimated_delivery_date IS NOT NULL
),

-- ---------------------------------------------------------------------------
-- CTE 4: route_agg
-- 按线路聚合。COUNT(avg_review_score) 只统计有评价订单，作为低评分率分母。
-- ---------------------------------------------------------------------------
route_agg AS (
    SELECT
        seller_state,
        customer_state,
        COUNT(*)                                            AS order_count,
        SUM(is_late)                                        AS late_orders,
        ROUND(
            100.0 * SUM(is_late) / COUNT(*),
            2
        )                                                   AS late_rate_pct,
        ROUND(AVG(late_days), 2)                            AS avg_late_days,
        COUNT(avg_review_score)                             AS reviewed_order_count,
        SUM(
            CASE WHEN avg_review_score <= 2 THEN 1 ELSE 0 END
        )                                                   AS low_review_orders,
        ROUND(
            100.0 * SUM(CASE WHEN avg_review_score <= 2 THEN 1 ELSE 0 END)
            / COUNT(avg_review_score),
            2
        )                                                   AS low_review_rate_pct
    FROM order_base
    GROUP BY seller_state, customer_state
)

-- ---------------------------------------------------------------------------
-- 最终结果：一条线路一行，仅保留 order_count >= 100
-- ---------------------------------------------------------------------------
SELECT
    seller_state || ' → ' || customer_state AS route,
    seller_state,
    customer_state,
    order_count,
    late_orders,
    late_rate_pct,
    avg_late_days,
    reviewed_order_count,
    low_review_orders,
    low_review_rate_pct
FROM route_agg
WHERE order_count >= 100
ORDER BY
    late_orders DESC,
    late_rate_pct DESC,
    route;
