-- Retail Sales Analysis: business questions answered in SQL (SQLite dialect)
-- Each block starts with "-- name: <query_name>" so scripts/03_analyze.py can run and export it.

-- name: kpi_summary
-- Q: What are the headline numbers?
SELECT ROUND(SUM(net_sales), 2)                         AS total_net_sales,
       COUNT(DISTINCT order_id)                         AS total_orders,
       COUNT(DISTINCT customer_id)                      AS total_customers,
       ROUND(SUM(net_sales) / COUNT(DISTINCT order_id), 2) AS avg_order_value,
       ROUND(100.0 * SUM(discount_amount) / SUM(gross_sales), 2) AS discount_pct_of_gross
FROM sales;

-- name: monthly_sales_trend
-- Q: How do sales trend month to month, and what is month-over-month growth?
WITH monthly AS (
    SELECT year_month, ROUND(SUM(net_sales), 2) AS net_sales
    FROM sales GROUP BY year_month
)
SELECT year_month,
       net_sales,
       LAG(net_sales) OVER (ORDER BY year_month) AS prev_month,
       ROUND(100.0 * (net_sales - LAG(net_sales) OVER (ORDER BY year_month))
             / LAG(net_sales) OVER (ORDER BY year_month), 1) AS mom_growth_pct
FROM monthly
ORDER BY year_month;

-- name: yoy_by_category
-- Q: Which categories grew or shrank from 2024 to 2025?
SELECT category,
       ROUND(SUM(CASE WHEN year = 2024 THEN net_sales END), 2) AS sales_2024,
       ROUND(SUM(CASE WHEN year = 2025 THEN net_sales END), 2) AS sales_2025,
       ROUND(100.0 * (SUM(CASE WHEN year = 2025 THEN net_sales END)
                    - SUM(CASE WHEN year = 2024 THEN net_sales END))
             / SUM(CASE WHEN year = 2024 THEN net_sales END), 1) AS yoy_growth_pct
FROM sales
GROUP BY category
ORDER BY yoy_growth_pct DESC;

-- name: top_products
-- Q: Which 10 products drive the most revenue, and what share of total is that?
SELECT product, category,
       SUM(quantity)                 AS units_sold,
       ROUND(SUM(net_sales), 2)      AS net_sales,
       ROUND(100.0 * SUM(net_sales) / (SELECT SUM(net_sales) FROM sales), 1) AS pct_of_total
FROM sales
GROUP BY product, category
ORDER BY net_sales DESC
LIMIT 10;

-- name: region_performance
-- Q: How do regions compare on sales, orders and basket size?
SELECT region,
       ROUND(SUM(net_sales), 2)                  AS net_sales,
       COUNT(DISTINCT order_id)                  AS orders,
       ROUND(SUM(net_sales) / COUNT(DISTINCT order_id), 2) AS avg_order_value,
       RANK() OVER (ORDER BY SUM(net_sales) DESC) AS sales_rank
FROM sales
GROUP BY region
ORDER BY sales_rank;

-- name: discount_impact
-- Q: Do deeper discounts actually lift quantity per order?
SELECT CAST(ROUND(discount * 100) AS INT) || '%' AS discount_band,
       COUNT(*)                         AS order_lines,
       ROUND(AVG(quantity), 2)          AS avg_quantity,
       ROUND(SUM(net_sales), 2)         AS net_sales
FROM sales
GROUP BY discount
ORDER BY discount;

-- name: payment_mix
-- Q: How do customers pay?
SELECT payment_method,
       COUNT(*) AS order_lines,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_orders
FROM sales
GROUP BY payment_method
ORDER BY order_lines DESC;

-- name: customer_segments_rfm
-- Q: Who are the best customers? Simple RFM scoring using NTILE (5 = best).
WITH cust AS (
    SELECT customer_id,
           CAST(julianday('2025-12-31') - julianday(MAX(order_date)) AS INT) AS recency_days,
           COUNT(DISTINCT order_id)  AS frequency,
           ROUND(SUM(net_sales), 2)  AS monetary
    FROM sales GROUP BY customer_id
),
scored AS (
    SELECT *,
           NTILE(5) OVER (ORDER BY recency_days DESC) AS r_score,
           NTILE(5) OVER (ORDER BY frequency)         AS f_score,
           NTILE(5) OVER (ORDER BY monetary)          AS m_score
    FROM cust
)
SELECT customer_id, recency_days, frequency, monetary, r_score, f_score, m_score,
       CASE WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'Champion'
            WHEN r_score <= 2 AND f_score >= 4                  THEN 'At Risk (was loyal)'
            WHEN r_score >= 4 AND f_score <= 2                  THEN 'New / Promising'
            ELSE 'Regular' END AS segment
FROM scored
ORDER BY monetary DESC;

-- name: top_city_per_region
-- Q: Which city leads in each region? (window function + CTE)
WITH city_sales AS (
    SELECT region, city, ROUND(SUM(net_sales), 2) AS net_sales,
           ROW_NUMBER() OVER (PARTITION BY region ORDER BY SUM(net_sales) DESC) AS rn
    FROM sales GROUP BY region, city
)
SELECT region, city, net_sales FROM city_sales WHERE rn = 1 ORDER BY net_sales DESC;
