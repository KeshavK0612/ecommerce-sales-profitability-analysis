import os
import random
import csv
from datetime import datetime, timedelta

def create_raw_data(output_dir="data/raw"):
    os.makedirs(output_dir, exist_ok=True)
    random.seed(42)

    # 1. Customers
    # Schema: customer_id, name, segment, region, signup_date
    segments = ["Consumer", "Corporate", "Home Office"]
    regions = ["East", "West", "Central", "South"]
    first_names = ["James", "Mary", "John", "Patricia", "Robert", "Jennifer", "Michael", "Elizabeth", "William", "Linda", "David", "Barbara", "Richard", "Susan", "Joseph", "Jessica", "Thomas", "Sarah", "Charles", "Karen"]
    last_names = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin"]

    num_customers = 800
    customers = []
    for i in range(1, num_customers + 1):
        cid = f"CUST-{i:05d}"
        name = f"{random.choice(first_names)} {random.choice(last_names)}"
        seg = random.choice(segments)
        
        # Introduce a few missing/blank regions to clean later (1.5% chance)
        reg = "" if random.random() < 0.015 else random.choice(regions)
        
        signup_dt = datetime(2023, 1, 1) + timedelta(days=random.randint(0, 500))
        customers.append({
            "customer_id": cid,
            "name": name,
            "segment": seg,
            "region": reg,
            "signup_date": signup_dt.strftime("%Y-%m-%d")
        })

    # Write Customers CSV
    customers_file = os.path.join(output_dir, "customers.csv")
    with open(customers_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["customer_id", "name", "segment", "region", "signup_date"])
        writer.writeheader()
        writer.writerows(customers)

    # 2. Products
    # Schema: product_id, name, category, subcategory, cost_of_goods_sold, list_price
    categories_info = {
        "Electronics": {
            "subcategories": ["Phones", "Laptops", "Accessories", "Printers"],
            "margin_pct_range": (0.35, 0.55),
            "price_range": (15.0, 1200.0)
        },
        "Furniture": {
            "subcategories": ["Chairs", "Tables", "Bookcases", "Furnishings"],
            "margin_pct_range": (0.15, 0.30),
            "price_range": (50.0, 800.0)
        },
        "Office Supplies": {
            "subcategories": ["Paper", "Binders", "Art", "Fasteners", "Appliances"],
            "margin_pct_range": (0.50, 0.80),
            "price_range": (2.0, 150.0)
        }
    }

    products = []
    pid_counter = 1
    for cat, info in categories_info.items():
        for subcat in info["subcategories"]:
            # Generate 10 products per subcategory
            for k in range(1, 11):
                pid = f"PROD-{cat[:3].upper()}-{pid_counter:04d}"
                pname = f"{subcat[:-1] if subcat.endswith('s') else subcat} Model {chr(65 + k)}{k}"
                price = round(random.uniform(info["price_range"][0], info["price_range"][1]), 2)
                margin = random.uniform(info["margin_pct_range"][0], info["margin_pct_range"][1])
                cogs = round(price * (1.0 - margin), 2)
                
                products.append({
                    "product_id": pid,
                    "name": pname,
                    "category": cat,
                    "subcategory": subcat,
                    "cost_of_goods_sold": cogs,
                    "list_price": price
                })
                pid_counter += 1

    # Write Products CSV
    products_file = os.path.join(output_dir, "products.csv")
    with open(products_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["product_id", "name", "category", "subcategory", "cost_of_goods_sold", "list_price"])
        writer.writeheader()
        writer.writerows(products)

    # 3. Orders and Order Items
    # Generate ~5000 orders spanning 2024-01-01 to 2026-06-01
    start_date = datetime(2024, 1, 1)
    end_date = datetime(2026, 6, 1)
    date_range_days = (end_date - start_date).days

    orders = []
    order_items = []
    item_id_counter = 1

    ship_modes = ["Standard Class", "Second Class", "First Class", "Same Day"]
    ship_mode_probs = [0.60, 0.20, 0.15, 0.05]

    for o_idx in range(1, 5001):
        order_id = f"ORD-{o_idx:06d}"
        cust = random.choice(customers)
        cust_id = cust["customer_id"]
        
        # Order date distribution
        order_dt = start_date + timedelta(days=random.randint(0, date_range_days))
        
        # Ship date: typically 1-7 days after order date
        ship_delay = random.choice([1, 2, 3, 4, 5, 6, 7])
        ship_dt = order_dt + timedelta(days=ship_delay)
        
        # Introduce deliberate Date Inconsistencies (15 records where ship_date < order_date)
        if random.random() < 0.003:
            ship_dt = order_dt - timedelta(days=random.randint(1, 5))
            
        ship_mode = random.choices(ship_modes, weights=ship_mode_probs)[0]
        
        # Base shipping cost, affected by ship mode and distance (region)
        base_ship_cost = {"Standard Class": 5.0, "Second Class": 10.0, "First Class": 18.0, "Same Day": 35.0}[ship_mode]
        # Add regional factor and random variability
        reg_factor = {"East": 1.0, "West": 1.2, "Central": 1.1, "South": 1.3, "": 1.1}[cust["region"]]
        shipping_cost = round(base_ship_cost * reg_factor + random.uniform(-2, 8), 2)
        
        # Introduce deliberate Missing Values (None shipping_cost for 1.2% of records)
        if random.random() < 0.012:
            shipping_cost = ""

        orders.append({
            "order_id": order_id,
            "customer_id": cust_id,
            "order_date": order_dt.strftime("%Y-%m-%d"),
            "ship_date": ship_dt.strftime("%Y-%m-%d"),
            "ship_mode": ship_mode,
            "shipping_cost": shipping_cost
        })

        # Generate order items for this order (1 to 4 items)
        num_items = random.choices([1, 2, 3, 4], weights=[0.5, 0.3, 0.15, 0.05])[0]
        selected_prods = random.sample(products, num_items)
        
        for prod in selected_prods:
            qty = random.choices([1, 2, 3, 4, 5], weights=[0.5, 0.3, 0.12, 0.06, 0.02])[0]
            
            # Introduce deliberate Quantity Issues (Negative quantity, 5 records total)
            if random.random() < 0.0008:
                qty = -qty
                
            unit_price = prod["list_price"]
            
            # Discounts: 0% to 50%
            # High discount chance on Furniture and Office Supplies
            discount = 0.0
            if random.random() < 0.4:  # 40% chance of discount
                if prod["category"] == "Furniture":
                    discount = random.choice([0.10, 0.15, 0.20, 0.30, 0.50, 0.60])
                elif prod["category"] == "Office Supplies":
                    discount = random.choice([0.05, 0.10, 0.20, 0.40, 0.70])
                else:
                    discount = random.choice([0.05, 0.10, 0.15, 0.20, 0.25])

            # Introduce Return status: 0 (not returned) or 1 (returned)
            # Electronics/Furniture discounted high are returned more frequently
            return_prob = 0.05
            if discount >= 0.30:
                return_prob += 0.15
            if prod["category"] == "Furniture":
                return_prob += 0.08
            elif prod["category"] == "Electronics" and discount > 0:
                return_prob += 0.07

            is_returned = 1 if random.random() < return_prob else 0

            item_rec = {
                "item_id": f"ITEM-{item_id_counter:07d}",
                "order_id": order_id,
                "product_id": prod["product_id"],
                "quantity": qty,
                "unit_price": unit_price,
                "discount_percent": discount,
                "return_status": is_returned
            }
            order_items.append(item_rec)
            item_id_counter += 1

            # Introduce deliberate Duplicates: add the same item record again (about 40 records)
            if random.random() < 0.005:
                # Add duplicate with a slight modification or exact duplicate
                dup_rec = item_rec.copy()
                # We will write exact duplicate
                order_items.append(dup_rec)

    # Write Orders CSV
    orders_file = os.path.join(output_dir, "orders.csv")
    with open(orders_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["order_id", "customer_id", "order_date", "ship_date", "ship_mode", "shipping_cost"])
        writer.writeheader()
        writer.writerows(orders)

    # Write Order Items CSV
    order_items_file = os.path.join(output_dir, "order_items.csv")
    with open(order_items_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["item_id", "order_id", "product_id", "quantity", "unit_price", "discount_percent", "return_status"])
        writer.writeheader()
        writer.writerows(order_items)

    print("Data generation complete!")
    print(f"Generated: {len(customers)} customers, {len(products)} products, {len(orders)} orders, and {len(order_items)} order item records.")

if __name__ == "__main__":
    create_raw_data()
