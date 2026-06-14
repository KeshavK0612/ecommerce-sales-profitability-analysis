# E-Commerce Sales & Profitability Audit (CFO Dashboard)

[![Data Pipeline](https://img.shields.io/badge/ETL-Python%20%7C%20Pandas-blue.svg)](#data-pipeline--quality-checks)
[![Database](https://img.shields.io/badge/Database-SQLite-green.svg)](#advanced-sql-analysis)
[![Dashboard](https://img.shields.io/badge/Frontend-Vite%20%7C%20Vanilla%20JS%20%7C%20Chart.js-orange.svg)](#interactive-executive-dashboard)

An end-to-end data analytics and decision-support project designed for **CFOs, VPs of Sales, and E-Commerce Directors**. The project ingests synthetic messy transactional logs, executes data-cleansing pipelines, runs relational SQL queries, performs statistical modeling in Python, and renders an interactive margin optimization dashboard.

---

## 📌 Executive Summary & Business Case

*   **Primary Business Question**: *Where is our net profit leaking, and how can we recover margin via discount caps, logistics optimizations, and return prevention?*
*   **Key Finding**: Promotion discounting has a strong negative correlation (**r = -0.56**) with net margin. Discount rates exceeding **25%** serve as the "tipping point" where order profitability collapses into net-negative territory.
*   **Impact Estimate**: Capping promotions at 25%, curbing returns by 15% through QA, and reducing shipping variance by 10% recovers **$150k+** in annual net profit, lifting net margins from **24.2%** to **~28%**.

---

## 🛠️ System Architecture

The pipeline consists of four major layers:

```mermaid
graph TD
    A[Messy Transaction Logs] -->|scripts/generate_data.py| B[Raw CSV Data]
    B -->|scripts/clean_data.py| C[Data Auditing & Imputation]
    C -->|Ingestion & Indexing| D[(SQLite Database: ecommerce.db)]
    D -->|scripts/sql_analysis.sql| E[SQL Analytical Views]
    E -->|scripts/python_analysis.py| F[Python Deep-Dive & Stats]
    F -->|Export JSON Stats| G[dashboard/src/data.json]
    G -->|Interactive Rendering| H[Executive Dashboard & Simulator]
```

---

## 📊 Data Pipeline & Quality Checks

Raw transactional records (approx. 20,000 items) are generated with built-in anomalies to simulate dirty production databases:
1.  **Duplicate Item Scans**: Purged exact duplicate transactions (detected and removed **46** duplicate lines).
2.  **Date Order Violations**: Corrected orders where ship date preceded order date by setting a default 3-day delivery delay offset (corrected **16** records).
3.  **Missing Shipping Costs**: Multi-variable imputation using the grouped median cost by `ship_mode` and customer `region` (imputed **50** values).
4.  **Negative Quantities**: Purged items with invalid quantity measurements.
5.  **Referential Integrity**: Audited all order items to ensure they map to active orders and products (zero orphan items found).

All clean tables are loaded into `data/processed/ecommerce.db` with proper index keys:
```sql
CREATE INDEX idx_orders_customer ON orders(customer_id);
CREATE INDEX idx_items_order ON order_items(order_id);
CREATE INDEX idx_items_product ON order_items(product_id);
```

---

## 💻 Advanced SQL Analysis

The SQL scripts in `scripts/sql_analysis.sql` employ advanced operations like **Window Functions, CTEs, and Joins**.

### Highlight: Proportional Shipping Cost Allocation CTE
Because shipping costs are recorded at the order level, calculating true item-level profitability requires allocating shipping expenses proportionally to each item's net revenue contribution. The SQL model does this using window partitions:

```sql
WITH item_revenue AS (
    SELECT 
        oi.item_id, oi.order_id, oi.product_id, oi.quantity, oi.unit_price, oi.discount_percent,
        (oi.quantity * oi.unit_price * (1.0 - oi.discount_percent)) AS net_revenue,
        (oi.quantity * p.cost_of_goods_sold) AS total_cogs
    FROM order_items oi
    JOIN products p ON oi.product_id = p.product_id
),
order_totals AS (
    SELECT order_id, SUM(net_revenue) AS order_net_revenue
    FROM item_revenue GROUP BY order_id
)
SELECT 
    ir.*,
    CASE 
        WHEN ot.order_net_revenue = 0 THEN 0.0
        ELSE ROUND((ir.net_revenue / ot.order_net_revenue) * COALESCE(o.shipping_cost, 0.0), 2)
    END AS allocated_shipping_cost
FROM item_revenue ir
JOIN orders o ON ir.order_id = o.order_id
JOIN order_totals ot ON ir.order_id = ot.order_id;
```

---

## 🐍 Python Statistical Insights

Using `pandas`, `numpy`, and `scipy.stats` (located in `scripts/python_analysis.py`), we executed:
*   **Discount Margin Correlation**: A Pearson correlation coefficient of **-0.5611** indicates that discount policies are strongly eroding corporate profits rather than driving healthy top-line expansion.
*   **Tipping Point Calculation**: Binning discount levels shows that discounts above **25%** are structurally unprofitable.
*   **Pareto Concentration Analysis**: The top **10%** of customers (Decile 1) accounts for **~16.7%** of overall e-commerce sales, highlighting heavy reliance on core buyers.

---

## 🖥️ Interactive Executive Dashboard

We built a custom dashboard in `dashboard/` with high-fidelity dark slate aesthetics (using Vanilla CSS and Chart.js).

### Features:
1.  **Tabbed Viewports**: Switch between Executive Summary, Profit Leakage waterfall, Regional Matrix margins, Customer Spend deciles, and the simulator.
2.  **Margin Optimization Simulator**: An interactive panel where stakeholders can adjust sliders (capping discounts, reducing returns, optimizing shipping rates) and instantly view simulated net profit delta, new margins, and automated text business case recommendations.

---

## 🚀 How to Reproduce

### 1. Prerequisites & Environment
Ensure you have Python 3.8+ and Node.js v18+ installed.

### 2. Set Up the Python Database Pipeline
Install requirements and run the data generator & cleaning scripts:
```bash
# Install dependencies
pip install -r requirements.txt

# Generate raw messy data
python scripts/generate_data.py

# Clean data and load into SQLite
python scripts/clean_data.py

# Run SQL views and Python deep statistical analysis (exports data.json)
python scripts/python_analysis.py
```

### 3. Run the Dashboard locally
Navigate to the dashboard directory, install Vite, and spin up the dev server:
```bash
cd dashboard
npm install
npm run dev
```
Open the local URL displayed in the terminal (typically `http://localhost:5173`) to interact with the executive tool.
