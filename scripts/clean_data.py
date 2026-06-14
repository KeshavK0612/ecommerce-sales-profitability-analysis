import os
import sqlite3
import pandas as pd
import numpy as np

def clean_and_ingest(raw_dir="data/raw", processed_dir="data/processed"):
    os.makedirs(processed_dir, exist_ok=True)
    db_path = os.path.join(processed_dir, "ecommerce.db")
    
    print("--- Starting Data Cleaning & Ingestion Pipeline ---")
    
    # Load raw data
    cust_df = pd.read_csv(os.path.join(raw_dir, "customers.csv"))
    prod_df = pd.read_csv(os.path.join(raw_dir, "products.csv"))
    orders_df = pd.read_csv(os.path.join(raw_dir, "orders.csv"))
    items_df = pd.read_csv(os.path.join(raw_dir, "order_items.csv"))
    
    dq_log = []

    # 1. Clean Customers
    initial_cust = len(cust_df)
    # Check duplicates
    cust_df = cust_df.drop_duplicates(subset=["customer_id"])
    dup_cust = initial_cust - len(cust_df)
    if dup_cust > 0:
        dq_log.append(f"Dropped {dup_cust} duplicate customers.")

    # Address missing regions
    missing_reg_mask = cust_df["region"].isna() | (cust_df["region"] == "")
    num_missing_reg = missing_reg_mask.sum()
    if num_missing_reg > 0:
        cust_df.loc[missing_reg_mask, "region"] = "Central"  # Impute to dominant/default region
        dq_log.append(f"Imputed {num_missing_reg} missing customer regions to 'Central'.")

    # 2. Clean Products
    initial_prod = len(prod_df)
    prod_df = prod_df.drop_duplicates(subset=["product_id"])
    dup_prod = initial_prod - len(prod_df)
    if dup_prod > 0:
        dq_log.append(f"Dropped {dup_prod} duplicate products.")

    # 3. Clean Orders
    initial_orders = len(orders_df)
    
    # Parse dates
    orders_df["order_date"] = pd.to_datetime(orders_df["order_date"])
    orders_df["ship_date"] = pd.to_datetime(orders_df["ship_date"])
    
    # Fix date inconsistencies (ship_date < order_date)
    date_anomaly_mask = orders_df["ship_date"] < orders_df["order_date"]
    num_date_anomalies = date_anomaly_mask.sum()
    if num_date_anomalies > 0:
        # Instead of dropping, let's fix it by setting ship_date = order_date + 3 days (simulating realistic correction)
        orders_df.loc[date_anomaly_mask, "ship_date"] = orders_df.loc[date_anomaly_mask, "order_date"] + pd.Timedelta(days=3)
        dq_log.append(f"Corrected {num_date_anomalies} ship dates that were earlier than order dates (offset by +3 days).")

    # Clean shipping cost
    # First, handle blank/empty strings
    orders_df["shipping_cost"] = pd.to_numeric(orders_df["shipping_cost"], errors='coerce')
    missing_ship = orders_df["shipping_cost"].isna().sum()
    
    if missing_ship > 0:
        # Merge with customer region to calculate median shipping cost by mode and region
        temp_df = orders_df.merge(cust_df[["customer_id", "region"]], on="customer_id", how="left")
        
        # Calculate medians
        shipping_medians = temp_df.groupby(["ship_mode", "region"])["shipping_cost"].transform("median")
        
        # Fill missing values
        orders_df["shipping_cost"] = orders_df["shipping_cost"].fillna(shipping_medians)
        
        # If any are still NaN (e.g. no match), fill with overall ship mode median
        overall_medians = orders_df.groupby("ship_mode")["shipping_cost"].transform("median")
        orders_df["shipping_cost"] = orders_df["shipping_cost"].fillna(overall_medians)
        
        dq_log.append(f"Imputed {missing_ship} missing shipping costs using ship_mode + region median.")

    # Convert dates back to string format for SQLite
    orders_df["order_date"] = orders_df["order_date"].dt.strftime("%Y-%m-%d")
    orders_df["ship_date"] = orders_df["ship_date"].dt.strftime("%Y-%m-%d")

    # 4. Clean Order Items
    initial_items = len(items_df)
    
    # Drop exact duplicates
    items_df = items_df.drop_duplicates()
    dup_items = initial_items - len(items_df)
    if dup_items > 0:
        dq_log.append(f"Dropped {dup_items} duplicate order item records.")

    # Fix quantity (filter out quantity <= 0)
    qty_anomaly_mask = items_df["quantity"] <= 0
    num_qty_anomalies = qty_anomaly_mask.sum()
    if num_qty_anomalies > 0:
        items_df = items_df[~qty_anomaly_mask]
        dq_log.append(f"Dropped {num_qty_anomalies} items with invalid (negative/zero) quantity.")

    # Verify Referrals (Referential Integrity Check)
    # Filter items that point to valid orders and products
    valid_orders = items_df["order_id"].isin(orders_df["order_id"])
    valid_prods = items_df["product_id"].isin(prod_df["product_id"])
    
    orphans = (~valid_orders) | (~valid_prods)
    num_orphans = orphans.sum()
    if num_orphans > 0:
        items_df = items_df[~orphans]
        dq_log.append(f"Dropped {num_orphans} orphaned order items pointing to non-existent orders/products.")

    # Save cleaned files to processed directory
    cust_df.to_csv(os.path.join(processed_dir, "customers_clean.csv"), index=False)
    prod_df.to_csv(os.path.join(processed_dir, "products_clean.csv"), index=False)
    orders_df.to_csv(os.path.join(processed_dir, "orders_clean.csv"), index=False)
    items_df.to_csv(os.path.join(processed_dir, "order_items_clean.csv"), index=False)

    print("\n--- Data Quality Audit Report ---")
    for log_item in dq_log:
        print(f" - [DQ CHECK] {log_item}")
    print(f"Final Counts -> Customers: {len(cust_df)}, Products: {len(prod_df)}, Orders: {len(orders_df)}, Order Items: {len(items_df)}")
    print("---------------------------------\n")

    # SQLite Ingestion
    print(f"Ingesting cleaned data into SQLite database: {db_path}")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Enable foreign keys
    cursor.execute("PRAGMA foreign_keys = ON;")
    
    # Drop existing tables if they exist
    cursor.execute("DROP TABLE IF EXISTS order_items;")
    cursor.execute("DROP TABLE IF EXISTS orders;")
    cursor.execute("DROP TABLE IF EXISTS products;")
    cursor.execute("DROP TABLE IF EXISTS customers;")
    
    # Create tables with constraints
    cursor.execute("""
    CREATE TABLE customers (
        customer_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        segment TEXT,
        region TEXT,
        signup_date TEXT
    );
    """)
    
    cursor.execute("""
    CREATE TABLE products (
        product_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        category TEXT,
        subcategory TEXT,
        cost_of_goods_sold REAL NOT NULL,
        list_price REAL NOT NULL
    );
    """)
    
    cursor.execute("""
    CREATE TABLE orders (
        order_id TEXT PRIMARY KEY,
        customer_id TEXT,
        order_date TEXT NOT NULL,
        ship_date TEXT,
        ship_mode TEXT,
        shipping_cost REAL,
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
    );
    """)
    
    cursor.execute("""
    CREATE TABLE order_items (
        item_id TEXT PRIMARY KEY,
        order_id TEXT NOT NULL,
        product_id TEXT NOT NULL,
        quantity INTEGER NOT NULL,
        unit_price REAL NOT NULL,
        discount_percent REAL DEFAULT 0.0,
        return_status INTEGER DEFAULT 0,
        FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE,
        FOREIGN KEY (product_id) REFERENCES products(product_id)
    );
    """)
    
    conn.commit()
    
    # Load DataFrames into SQLite using 'append'
    cust_df.to_sql("customers", conn, if_exists="append", index=False)
    prod_df.to_sql("products", conn, if_exists="append", index=False)
    orders_df.to_sql("orders", conn, if_exists="append", index=False)
    items_df.to_sql("order_items", conn, if_exists="append", index=False)
    
    # Create indexes for optimization
    cursor.execute("CREATE INDEX idx_orders_customer ON orders(customer_id);")
    cursor.execute("CREATE INDEX idx_items_order ON order_items(order_id);")
    cursor.execute("CREATE INDEX idx_items_product ON order_items(product_id);")
    conn.commit()
    
    # Quick verification query
    cursor.execute("SELECT COUNT(*) FROM order_items;")
    count = cursor.fetchone()[0]
    print(f"SQLite ingestion complete. Loaded {count} rows into 'order_items' table.")
    
    conn.close()

if __name__ == "__main__":
    clean_and_ingest()
