import os
import sqlite3
import json
import pandas as pd
import numpy as np
from scipy import stats

def run_deep_analysis(db_path="data/processed/ecommerce.db", output_json="dashboard/src/data.json"):
    print("--- Starting Python Deep-Dive Analysis ---")
    
    if not os.path.exists(db_path):
        raise FileNotFoundError(f"Database not found at {db_path}. Run clean_data.py first.")
        
    conn = sqlite3.connect(db_path)
    
    # Let's check if the view_item_profitability is already created (it was in the SQL script, but we can also ensure it here)
    # We will execute the SQL schema definitions from the sql_analysis.sql file first to ensure the view is active.
    sql_script_path = "scripts/sql_analysis.sql"
    if os.path.exists(sql_script_path):
        print("Executing sql_analysis.sql schema to build SQL views...")
        with open(sql_script_path, "r", encoding="utf-8") as f:
            sql_commands = f.read()
        # SQLite's executescript can execute multiple commands separated by semicolons
        # Note: we need to filter out comments or make sure SQLite handles them. executescript handles SQL comments fine.
        conn.executescript(sql_commands)
        conn.commit()

    # Load master items data into Pandas
    query_items = "SELECT * FROM view_item_profitability;"
    df = pd.read_sql_query(query_items, conn)
    
    # 1. Executive KPIs
    kpis = {
        "gross_revenue": round(df["gross_revenue"].sum(), 2),
        "discounts": round(df["discount_amount"].sum(), 2),
        "net_sales": round(df["final_revenue"].sum(), 2),
        "cogs": round(df["total_cogs"].sum(), 2),
        "shipping": round(df["allocated_shipping_cost"].sum(), 2),
        "net_profit": round(df["net_profit"].sum(), 2),
        "net_margin_pct": round((df["net_profit"].sum() / df["final_revenue"].sum()) * 100, 2) if df["final_revenue"].sum() > 0 else 0,
        "return_rate_pct": round((df["return_status"].sum() / len(df)) * 100, 2),
        "order_count": int(df["order_id"].nunique()),
        "customer_count": int(df["customer_id"].nunique()),
        "aov": round(df["final_revenue"].sum() / df["order_id"].nunique(), 2) if df["order_id"].nunique() > 0 else 0
    }
    
    print("\n--- Executive KPIs ---")
    for k, v in kpis.items():
        print(f"{k.upper()}: {v}")

    # 2. Month-over-Month Growth Trends
    # Group by month and calculate
    df["order_month"] = pd.to_datetime(df["order_date"]).dt.strftime("%Y-%m")
    monthly = df.groupby("order_month").agg(
        sales=("final_revenue", "sum"),
        profit=("net_profit", "sum")
    ).reset_index().sort_values("order_month")
    
    monthly["sales_growth_pct"] = monthly["sales"].pct_change().fillna(0) * 100
    monthly["profit_growth_pct"] = monthly["profit"].pct_change().fillna(0) * 100
    
    mom_trends = []
    for _, row in monthly.iterrows():
        mom_trends.append({
            "month": row["order_month"],
            "sales": round(row["sales"], 2),
            "profit": round(row["profit"], 2),
            "sales_growth_pct": round(row["sales_growth_pct"], 2),
            "profit_growth_pct": round(row["profit_growth_pct"], 2)
        })

    # 3. Regional Profitability and Rank
    # We query from sqlite directly to showcase our SQL query
    query_regional = """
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
    """
    regional_df = pd.read_sql_query(query_regional, conn)
    regional_performance = regional_df.to_dict(orient="records")

    # 4. Statistical Discount Elasticity & Margin Correlation
    # Compute Pearson correlation coefficient between discount rate and net margin
    # Filter out returned orders for this analysis, to strictly see the margin degradation from discounts
    non_returned = df[df["return_status"] == 0].copy()
    non_returned["margin_pct"] = (non_returned["net_profit"] / non_returned["net_revenue"]) * 100
    
    # Handle possible division by zero or NaN values
    non_returned = non_returned.dropna(subset=["discount_percent", "margin_pct"])
    non_returned = non_returned[np.isfinite(non_returned["margin_pct"])]

    corr_coef, p_val = stats.pearsonr(non_returned["discount_percent"], non_returned["margin_pct"])
    print(f"\nPearson correlation between discount percentage and margin: {corr_coef:.4f} (p-value: {p_val:.4g})")
    
    # Calculate discount tipping point: group by discount percentage tier
    discount_grp = df.groupby("discount_percent").agg(
        item_count=("item_id", "count"),
        gross_sales=("gross_revenue", "sum"),
        net_sales=("final_revenue", "sum"),
        net_profit=("net_profit", "sum"),
        return_rate=("return_status", "mean")
    ).reset_index()
    
    discount_grp["net_margin_pct"] = (discount_grp["net_profit"] / discount_grp["net_sales"]) * 100
    discount_grp["return_rate_pct"] = discount_grp["return_rate"] * 100
    
    discount_impact = []
    tipping_point = 0.25 # default fallback
    for _, row in discount_grp.sort_values("discount_percent").iterrows():
        pct = row["discount_percent"]
        margin = row["net_margin_pct"]
        discount_impact.append({
            "discount_percent": round(pct, 2),
            "item_count": int(row["item_count"]),
            "gross_sales": round(row["gross_sales"], 2),
            "net_sales": round(row["net_sales"], 2),
            "net_profit": round(row["net_profit"], 2),
            "net_margin_pct": round(margin, 2),
            "return_rate_pct": round(row["return_rate_pct"], 2)
        })
        # Identify first discount rate where net margin goes negative
        if margin < 0 and pct < tipping_point:
            tipping_point = pct

    print(f"Profit leakage tipping point detected at: {tipping_point * 100:.1f}% discount rate.")

    # 5. Customer Concentration Deciles
    query_deciles = """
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
    """
    deciles_df = pd.read_sql_query(query_deciles, conn)
    customer_concentration = deciles_df.to_dict(orient="records")

    # 6. Profit Leakage Vectors by Category
    query_leakage = """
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
    """
    leakage_df = pd.read_sql_query(query_leakage, conn)
    profit_leakage = leakage_df.to_dict(orient="records")

    # 7. Subcategory analysis (Top profit makers vs Top loss makers)
    subcat_summary = df.groupby(["category", "subcategory"]).agg(
        sales=("final_revenue", "sum"),
        profit=("net_profit", "sum")
    ).reset_index()
    subcat_summary["margin_pct"] = (subcat_summary["profit"] / subcat_summary["sales"]) * 100
    
    top_winners = subcat_summary.sort_values("profit", ascending=False).head(5).to_dict(orient="records")
    top_drainers = subcat_summary.sort_values("profit", ascending=True).head(5).to_dict(orient="records")

    # Save to JSON structure
    dashboard_data = {
        "kpis": kpis,
        "mom_trends": mom_trends,
        "regional_performance": regional_performance,
        "discount_impact": discount_impact,
        "customer_concentration": customer_concentration,
        "profit_leakage": profit_leakage,
        "top_winners": [{**w, "sales": round(w["sales"], 2), "profit": round(w["profit"], 2), "margin_pct": round(w["margin_pct"], 2)} for w in top_winners],
        "top_drainers": [{**d, "sales": round(d["sales"], 2), "profit": round(d["profit"], 2), "margin_pct": round(d["margin_pct"], 2)} for d in top_drainers],
        "statistical_insight": {
            "discount_margin_correlation": round(corr_coef, 4),
            "discount_tipping_point_pct": round(tipping_point * 100, 2),
            "p_value": p_val
        }
    }

    # Ensure output directory exists
    os.makedirs(os.path.dirname(output_json), exist_ok=True)
    with open(output_json, "w", encoding="utf-8") as f:
        json.dump(dashboard_data, f, indent=2)
        
    print(f"Deep-dive analysis metrics exported to {output_json} successfully!")
    conn.close()

if __name__ == "__main__":
    run_deep_analysis()
