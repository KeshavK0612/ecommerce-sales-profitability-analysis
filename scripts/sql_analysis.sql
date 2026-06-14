-- ==============================================================================
-- E-COMMERCE SALES & PROFITABILITY SQL ANALYSIS
-- Database: SQLite
-- Purpose: Extract core KPIs, monthly growth trends, regional performance, 
--          customer cohorts, and diagnose profit leakage.
-- ==============================================================================

-- ------------------------------------------------------------------------------
-- VIEW 1: Master Order Item Profitability (CTE-based base query)
-- Calculates net revenue, allocates shipping costs proportionally, and models return losses.
-- If returned (return_status = 1), revenue is fully refunded ($0), while COGS 
-- and shipping costs are written off as pure loss.
-- ------------------------------------------------------------------------------
DROP VIEW IF EXISTS view_item_profitability;

CREATE VIEW view_item_profitability AS
WITH item_revenue AS (
    SELECT 
        oi.item_id,
        oi.order_id,
        oi.product_id,
        oi.quantity,
        oi.unit_price,
        oi.discount_percent,
        oi.return_status,
        (oi.quantity * oi.unit_price) AS gross_revenue,
        (oi.quantity * oi.unit_price * oi.discount_percent) AS discount_amount,
        (oi.quantity * oi.unit_price * (1.0 - oi.discount_percent)) AS net_revenue,
        (oi.quantity * p.cost_of_goods_sold) AS total_cogs,
        p.name AS product_name,
        p.category,
        p.subcategory
    FROM order_items oi
    JOIN products p ON oi.product_id = p.product_id
),
order_totals AS (
    SELECT 
        order_id,
        SUM(net_revenue) AS order_net_revenue
    FROM item_revenue
    GROUP BY order_id
),
allocated_shipping AS (
    SELECT 
        ir.*,
        o.order_date,
        o.customer_id,
        o.ship_mode,
        o.shipping_cost,
        CASE 
            WHEN ot.order_net_revenue = 0 THEN 0.0
            ELSE ROUND((ir.net_revenue / ot.order_net_revenue) * COALESCE(o.shipping_cost, 0.0), 2)
        END AS allocated_shipping_cost
    FROM item_revenue ir
    JOIN orders o ON ir.order_id = o.order_id
    JOIN order_totals ot ON ir.order_id = ot.order_id
)
SELECT 
    a.item_id,
    a.order_id,
    a.customer_id,
    a.product_id,
    a.product_name,
    a.category,
    a.subcategory,
    a.quantity,
    a.unit_price,
    a.discount_percent,
    a.return_status,
    a.order_date,
    a.ship_mode,
    ROUND(a.gross_revenue, 2) AS gross_revenue,
    ROUND(a.discount_amount, 2) AS discount_amount,
    ROUND(a.net_revenue, 2) AS net_revenue,
    ROUND(a.total_cogs, 2) AS total_cogs,
    ROUND(a.allocated_shipping_cost, 2) AS allocated_shipping_cost,
    -- Financial treatment of returns:
    CASE 
        WHEN a.return_status = 1 THEN 0.0
        ELSE ROUND(a.net_revenue, 2)
    END AS final_revenue,
    CASE 
        WHEN a.return_status = 1 THEN ROUND(-a.total_cogs - a.allocated_shipping_cost, 2)
        ELSE ROUND(a.net_revenue - a.total_cogs - a.allocated_shipping_cost, 2)
    END AS net_profit
FROM allocated_shipping a;


-- ------------------------------------------------------------------------------
-- QUERY 1: Executive KPI Summary
-- Overall health metrics for the entire historical data.
-- ------------------------------------------------------------------------------
-- SELECT 
--     ROUND(SUM(gross_revenue), 2) AS total_gross_revenue,
--     ROUND(SUM(discount_amount), 2) AS total_discounts,
--     ROUND(SUM(final_revenue), 2) AS total_net_sales,
--     ROUND(SUM(total_cogs), 2) AS total_cogs,
--     ROUND(SUM(allocated_shipping_cost), 2) AS total_shipping_cost,
--     ROUND(SUM(net_profit), 2) AS total_net_profit,
--     ROUND((SUM(net_profit) / SUM(final_revenue)) * 100, 2) AS net_profit_margin_pct,
--     ROUND((SUM(CASE WHEN return_status = 1 THEN 1.0 ELSE 0.0 END) / COUNT(*)) * 100, 2) AS return_rate_pct,
--     ROUND(SUM(final_revenue) / COUNT(DISTINCT order_id), 2) AS average_order_value
-- FROM view_item_profitability;


-- ------------------------------------------------------------------------------
-- QUERY 2: Month-over-Month (MoM) Growth Trends
-- Demonstrates window functions (LAG) to calculate growth rates of sales and profits.
-- ------------------------------------------------------------------------------
WITH monthly_metrics AS (
    SELECT 
        STRFTIME('%Y-%m', order_date) AS order_month,
        SUM(final_revenue) AS monthly_sales,
        SUM(net_profit) AS monthly_profit
    FROM view_item_profitability
    GROUP BY 1
)
SELECT 
    order_month,
    ROUND(monthly_sales, 2) AS sales,
    ROUND(LAG(monthly_sales) OVER (ORDER BY order_month), 2) AS prev_month_sales,
    ROUND(((monthly_sales - LAG(monthly_sales) OVER (ORDER BY order_month)) / LAG(monthly_sales) OVER (ORDER BY order_month)) * 100, 2) AS sales_mom_growth_pct,
    ROUND(monthly_profit, 2) AS profit,
    ROUND(LAG(monthly_profit) OVER (ORDER BY order_month), 2) AS prev_month_profit,
    ROUND(((monthly_profit - LAG(monthly_profit) OVER (ORDER BY order_month)) / LAG(monthly_profit) OVER (ORDER BY order_month)) * 100, 2) AS profit_mom_growth_pct
FROM monthly_metrics
ORDER BY order_month;


-- ------------------------------------------------------------------------------
-- QUERY 3: Product Subcategory Profitability Ranking by Region
-- Demonstrates Window Functions (DENSE_RANK) to rank margins within regional groups.
-- ------------------------------------------------------------------------------
WITH regional_subcat AS (
    SELECT 
        c.region,
        v.category,
        v.subcategory,
        SUM(v.final_revenue) AS total_sales,
        SUM(v.net_profit) AS total_profit,
        (SUM(v.net_profit) / SUM(v.final_revenue)) * 100 AS profit_margin_pct
    FROM view_item_profitability v
    JOIN customers c ON v.customer_id = c.customer_id
    GROUP BY 1, 2, 3
)
SELECT 
    region,
    category,
    subcategory,
    ROUND(total_sales, 2) AS sales,
    ROUND(total_profit, 2) AS net_profit,
    ROUND(profit_margin_pct, 2) AS margin_pct,
    DENSE_RANK() OVER (PARTITION BY region ORDER BY profit_margin_pct DESC) AS margin_rank_in_region
FROM regional_subcat
ORDER BY region, margin_rank_in_region;


-- ------------------------------------------------------------------------------
-- QUERY 4: Discount Tipping Point Analysis
-- Group transactions by discount tiers to show where margins collapse.
-- ------------------------------------------------------------------------------
SELECT 
    ROUND(discount_percent * 100, 0) AS discount_tier_pct,
    COUNT(*) AS total_items_sold,
    ROUND(SUM(gross_revenue), 2) AS gross_sales,
    ROUND(SUM(final_revenue), 2) AS net_sales,
    ROUND(SUM(net_profit), 2) AS net_profit,
    ROUND((SUM(net_profit) / SUM(final_revenue)) * 100, 2) AS net_margin_pct,
    ROUND(AVG(return_status) * 100, 2) AS return_rate_pct
FROM view_item_profitability
GROUP BY 1
ORDER BY discount_tier_pct;


-- ------------------------------------------------------------------------------
-- QUERY 5: Customer Concentration & Decile Analysis (Pareto Principle)
-- Uses NTILE to bin customers into deciles by total spending to measure customer concentration.
-- ------------------------------------------------------------------------------
WITH customer_spend AS (
    SELECT 
        customer_id,
        SUM(final_revenue) AS total_spend,
        SUM(net_profit) AS total_profit_generated
    FROM view_item_profitability
    GROUP BY customer_id
),
customer_deciles AS (
    SELECT 
        customer_id,
        total_spend,
        total_profit_generated,
        NTILE(10) OVER (ORDER BY total_spend DESC) AS spend_decile
    FROM customer_spend
)
SELECT 
    spend_decile,
    COUNT(*) AS customer_count,
    ROUND(SUM(total_spend), 2) AS decile_total_spend,
    ROUND(SUM(total_profit_generated), 2) AS decile_total_profit,
    ROUND((SUM(total_spend) / (SELECT SUM(final_revenue) FROM view_item_profitability)) * 100, 2) AS spend_pct_of_total
FROM customer_deciles
GROUP BY spend_decile
ORDER BY spend_decile;


-- ------------------------------------------------------------------------------
-- QUERY 6: Profit Leakage Vectors (Return vs Discount vs Shipping Leakage)
-- Quantify exact revenue lost in each leak category.
-- ------------------------------------------------------------------------------
SELECT
    category,
    ROUND(SUM(gross_revenue), 2) AS gross_revenue,
    ROUND(SUM(discount_amount), 2) AS revenue_lost_to_discounts,
    ROUND(SUM(CASE WHEN return_status = 1 THEN net_revenue ELSE 0 END), 2) AS revenue_lost_to_returns,
    ROUND(SUM(allocated_shipping_cost), 2) AS total_shipping_costs,
    ROUND(SUM(net_profit), 2) AS actual_net_profit,
    ROUND((SUM(net_profit) / SUM(gross_revenue)) * 100, 2) AS gross_to_net_yield_pct
FROM view_item_profitability
GROUP BY 1;
