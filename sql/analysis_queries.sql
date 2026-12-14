-- Analytical SQL queries for Olist Last-Mile Delivery Analysis

-- name: overall_summary
SELECT
    COUNT(*) AS total_delivered_orders,
    SUM(CASE WHEN datetime(order_delivered_customer_date) > datetime(order_estimated_delivery_date) THEN 1 ELSE 0 END) AS late_orders,
    ROUND(100.0 * SUM(CASE WHEN datetime(order_delivered_customer_date) > datetime(order_estimated_delivery_date) THEN 1 ELSE 0 END) / COUNT(*), 2) AS late_rate_pct,
    ROUND(AVG(julianday(order_delivered_customer_date) - julianday(order_purchase_timestamp)), 2) AS avg_actual_days,
    ROUND(AVG(julianday(order_estimated_delivery_date) - julianday(order_purchase_timestamp)), 2) AS avg_estimated_days
FROM orders
WHERE order_status = 'delivered'
  AND order_delivered_customer_date IS NOT NULL
  AND order_estimated_delivery_date IS NOT NULL;

-- name: late_rate_by_state
SELECT
    c.customer_state AS state,
    COUNT(*) AS total_orders,
    SUM(CASE WHEN datetime(o.order_delivered_customer_date) > datetime(o.order_estimated_delivery_date) THEN 1 ELSE 0 END) AS late_orders,
    ROUND(100.0 * SUM(CASE WHEN datetime(o.order_delivered_customer_date) > datetime(o.order_estimated_delivery_date) THEN 1 ELSE 0 END) / COUNT(*), 2) AS late_rate_pct,
    ROUND(AVG(julianday(o.order_delivered_customer_date) - julianday(o.order_estimated_delivery_date)), 2) AS avg_days_vs_estimate
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
  AND o.order_estimated_delivery_date IS NOT NULL
GROUP BY c.customer_state
ORDER BY late_rate_pct DESC, total_orders DESC;

-- name: late_rate_by_seller
WITH order_seller AS (
    SELECT DISTINCT order_id, seller_id
    FROM order_items
)
SELECT
    s.seller_id,
    s.seller_state,
    s.seller_city,
    COUNT(*) AS total_orders,
    SUM(CASE WHEN datetime(o.order_delivered_customer_date) > datetime(o.order_estimated_delivery_date) THEN 1 ELSE 0 END) AS late_orders,
    ROUND(100.0 * SUM(CASE WHEN datetime(o.order_delivered_customer_date) > datetime(o.order_estimated_delivery_date) THEN 1 ELSE 0 END) / COUNT(*), 2) AS late_rate_pct
FROM orders o
JOIN order_seller os ON o.order_id = os.order_id
JOIN sellers s ON os.seller_id = s.seller_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
  AND o.order_estimated_delivery_date IS NOT NULL
GROUP BY s.seller_id, s.seller_state, s.seller_city
HAVING COUNT(*) >= 30
ORDER BY late_rate_pct DESC, total_orders DESC;

-- name: late_rate_by_month
SELECT
    strftime('%Y-%m', o.order_purchase_timestamp) AS purchase_month,
    COUNT(*) AS total_orders,
    SUM(CASE WHEN datetime(o.order_delivered_customer_date) > datetime(o.order_estimated_delivery_date) THEN 1 ELSE 0 END) AS late_orders,
    ROUND(100.0 * SUM(CASE WHEN datetime(o.order_delivered_customer_date) > datetime(o.order_estimated_delivery_date) THEN 1 ELSE 0 END) / COUNT(*), 2) AS late_rate_pct
FROM orders o
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
  AND o.order_estimated_delivery_date IS NOT NULL
GROUP BY strftime('%Y-%m', o.order_purchase_timestamp)
HAVING COUNT(*) >= 20
ORDER BY purchase_month;

-- name: review_score_vs_delay
WITH order_review_dedup AS (
    SELECT order_id, AVG(review_score) AS avg_review_score, MIN(review_score) AS min_review_score
    FROM order_reviews
    GROUP BY order_id
),
order_delay AS (
    SELECT
        o.order_id,
        CASE
            WHEN datetime(o.order_delivered_customer_date) <= datetime(o.order_estimated_delivery_date) THEN 'On Time / Early'
            WHEN julianday(o.order_delivered_customer_date) - julianday(o.order_estimated_delivery_date) <= 3 THEN '1-3 Days Late'
            WHEN julianday(o.order_delivered_customer_date) - julianday(o.order_estimated_delivery_date) <= 7 THEN '4-7 Days Late'
            ELSE '>7 Days Late'
        END AS delay_bucket,
        CASE WHEN datetime(o.order_delivered_customer_date) > datetime(o.order_estimated_delivery_date) THEN 1 ELSE 0 END AS is_late,
        r.avg_review_score
    FROM orders o
    JOIN order_review_dedup r ON o.order_id = r.order_id
    WHERE o.order_status = 'delivered'
      AND o.order_delivered_customer_date IS NOT NULL
      AND o.order_estimated_delivery_date IS NOT NULL
)
SELECT
    delay_bucket,
    is_late,
    COUNT(*) AS order_count,
    ROUND(AVG(avg_review_score), 3) AS mean_review_score,
    ROUND(100.0 * SUM(CASE WHEN avg_review_score <= 2.0 THEN 1 ELSE 0 END) / COUNT(*), 2) AS low_review_pct,
    ROUND(100.0 * SUM(CASE WHEN avg_review_score >= 4.5 THEN 1 ELSE 0 END) / COUNT(*), 2) AS high_review_pct
FROM order_delay
GROUP BY delay_bucket, is_late
ORDER BY is_late, mean_review_score DESC;
