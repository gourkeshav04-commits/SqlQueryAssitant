"""
setup_database.py
Initializes the Enterprise Company Sales Database.
Supports both SQLite (local file: company_sales.db) and MySQL.
"""

import sqlite3
import os
import random
from datetime import datetime, timedelta

DB_PATH = os.path.join(os.path.dirname(__file__), "company_sales.db")

# Realistic Seed Data
CITIES_STATES = [
    ("Mumbai", "Maharashtra", "West"),
    ("Bengaluru", "Karnataka", "South"),
    ("Delhi", "Delhi", "North"),
    ("Hyderabad", "Telangana", "South"),
    ("Pune", "Maharashtra", "West"),
    ("Chennai", "Tamil Nadu", "South"),
    ("Kolkata", "West Bengal", "East"),
    ("Ahmedabad", "Gujarat", "West"),
    ("Jaipur", "Rajasthan", "North"),
    ("Noida", "Uttar Pradesh", "North"),
    ("Gurugram", "Haryana", "North"),
    ("Kochi", "Kerala", "South"),
    ("Indore", "Madhya Pradesh", "Central"),
    ("Bhopal", "Madhya Pradesh", "Central"),
    ("Chandigarh", "Punjab", "North"),
]

FIRST_NAMES = [
    "Aarav", "Aditi", "Amit", "Ananya", "Arjun", "Deepak", "Divya", "Gaurav", 
    "Ishaan", "Kavya", "Manish", "Neha", "Nikhil", "Pooja", "Pranav", "Priya", 
    "Rahul", "Riya", "Rohan", "Sakshi", "Sameer", "Sneha", "Suresh", "Tanvi", 
    "Varun", "Vikas", "Vikram", "Yash", "Piyush", "Shweta"
]

LAST_NAMES = [
    "Sharma", "Verma", "Mishra", "Gupta", "Patel", "Singh", "Kumar", "Iyer", 
    "Reddy", "Nair", "Chopra", "Mehta", "Joshi", "Das", "Bose", "Rao", 
    "Deshmukh", "Pandey", "Kulkarni", "Malhotra"
]

PRODUCTS_CATALOG = [
    # Electronics
    ("MacBook Pro M3", "Electronics", 169999.0, 45),
    ("Dell XPS 15", "Electronics", 145000.0, 30),
    ("iPhone 15 Pro", "Electronics", 134900.0, 60),
    ("Samsung Galaxy S24 Ultra", "Electronics", 129999.0, 50),
    ("Sony WH-1000XM5 Headphones", "Electronics", 29990.0, 90),
    ("Apple AirPods Pro (2nd Gen)", "Electronics", 24900.0, 110),
    ("LG 27-inch 4K UltraWide Monitor", "Electronics", 32500.0, 40),
    ("Keychron K2 Mechanical Keyboard", "Electronics", 8999.0, 120),
    ("Logitech MX Master 3S Mouse", "Electronics", 9495.0, 150),
    ("Anker 65W Fast GaN Charger", "Electronics", 3499.0, 200),
    
    # Furniture
    ("Ergonomic Mesh Office Chair", "Furniture", 18500.0, 65),
    ("Motorized Electric Standing Desk", "Furniture", 28900.0, 35),
    ("Solid Wood Bookshelf 5-Tier", "Furniture", 12400.0, 25),
    ("Minimalist Wooden Coffee Table", "Furniture", 8500.0, 45),
    ("Adjustable Dual Monitor Arm", "Furniture", 4200.0, 130),
    ("Under-Desk Cable Management Tray", "Furniture", 1499.0, 180),
    
    # Office Supplies
    ("Premium Leather Desk Pad", "Office Supplies", 1899.0, 250),
    ("Whiteboard Magnetic 4x3 Feet", "Office Supplies", 3200.0, 75),
    ("Cross-Cut Heavy Duty Paper Shredder", "Office Supplies", 6800.0, 40),
    ("Multi-compartment Desk Organizer", "Office Supplies", 1250.0, 300),
    ("Gel Pen Business Executive Pack (12x)", "Office Supplies", 850.0, 450),
    
    # Apparel & Accessories
    ("Water-resistant Tech Travel Backpack", "Apparel", 4500.0, 110),
    ("RFID Blocking Slim Leather Wallet", "Apparel", 1999.0, 160),
    ("Blue Light Blocking Computer Glasses", "Apparel", 1699.0, 220),
    ("Merino Wool Winter Pullover", "Apparel", 3799.0, 80)
]

SEGMENTS = ["Consumer", "Corporate", "Small Business", "Enterprise"]
PAYMENT_STATUSES = ["Completed", "Completed", "Completed", "Completed", "Pending", "Failed", "Refunded"]


def create_sqlite_database(db_path: str = DB_PATH):
    """Builds and populates company_sales.db SQLite database."""
    print(f"[+] Initializing SQLite database at: {db_path}")
    
    if os.path.exists(db_path):
        try:
            os.remove(db_path)
            print("  - Removed existing database file.")
        except Exception:
            pass

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Drop existing tables if present to avoid locks/conflicts
    cursor.execute("DROP TABLE IF EXISTS order_items;")
    cursor.execute("DROP TABLE IF EXISTS orders;")
    cursor.execute("DROP TABLE IF EXISTS products;")
    cursor.execute("DROP TABLE IF EXISTS customers;")

    # Create Tables
    cursor.execute("""
    CREATE TABLE customers (
        customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
        full_name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        city TEXT NOT NULL,
        state TEXT NOT NULL,
        customer_segment TEXT NOT NULL,
        signup_date DATE NOT NULL
    );
    """)

    cursor.execute("""
    CREATE TABLE products (
        product_id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_name TEXT NOT NULL,
        category TEXT NOT NULL,
        unit_price REAL NOT NULL,
        stock_quantity INTEGER NOT NULL
    );
    """)

    cursor.execute("""
    CREATE TABLE orders (
        order_id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER NOT NULL,
        order_date DATE NOT NULL,
        total_amount REAL NOT NULL,
        payment_status TEXT NOT NULL,
        shipping_region TEXT NOT NULL,
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
    );
    """)

    cursor.execute("""
    CREATE TABLE order_items (
        item_id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL,
        item_price REAL NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders(order_id),
        FOREIGN KEY (product_id) REFERENCES products(product_id)
    );
    """)

    # Seed Customers (70 unique customers)
    random.seed(42)
    customers_data = []
    used_emails = set()
    base_date = datetime(2024, 1, 1)

    for i in range(70):
        first = random.choice(FIRST_NAMES)
        last = random.choice(LAST_NAMES)
        full_name = f"{first} {last}"
        
        email_base = f"{first.lower()}.{last.lower()}{random.randint(10, 999)}@example.com"
        while email_base in used_emails:
            email_base = f"{first.lower()}.{last.lower()}{random.randint(1000, 9999)}@example.com"
        used_emails.add(email_base)

        city, state, region = random.choice(CITIES_STATES)
        segment = random.choice(SEGMENTS)
        signup_days = random.randint(0, 600)
        signup = (base_date + timedelta(days=signup_days)).strftime("%Y-%m-%d")

        customers_data.append((full_name, email_base, city, state, segment, signup))

    cursor.executemany("""
    INSERT INTO customers (full_name, email, city, state, customer_segment, signup_date)
    VALUES (?, ?, ?, ?, ?, ?);
    """, customers_data)

    # Seed Products
    cursor.executemany("""
    INSERT INTO products (product_name, category, unit_price, stock_quantity)
    VALUES (?, ?, ?, ?);
    """, PRODUCTS_CATALOG)

    # Seed Orders and Order Items (280 orders)
    orders_data = []
    order_items_data = []

    # Map product_id to unit_price (1-indexed)
    product_prices = {idx + 1: prod[2] for idx, prod in enumerate(PRODUCTS_CATALOG)}

    order_base_date = datetime(2025, 1, 1)

    for o_id in range(1, 281):
        cust_id = random.randint(1, len(customers_data))
        days_offset = random.randint(0, 500)
        order_date = (order_base_date + timedelta(days=days_offset)).strftime("%Y-%m-%d")
        
        # Pick customer's default region
        city, state, region = random.choice(CITIES_STATES)
        pay_status = random.choice(PAYMENT_STATUSES)

        # 1 to 4 items per order
        num_items = random.choices([1, 2, 3, 4], weights=[0.45, 0.35, 0.15, 0.05])[0]
        selected_products = random.sample(list(product_prices.keys()), num_items)

        order_total = 0.0
        for p_id in selected_products:
            qty = random.choices([1, 2, 3], weights=[0.75, 0.20, 0.05])[0]
            unit_price = product_prices[p_id]
            order_total += (qty * unit_price)
            order_items_data.append((o_id, p_id, qty, unit_price))

        orders_data.append((o_id, cust_id, order_date, round(order_total, 2), pay_status, region))

    cursor.executemany("""
    INSERT INTO orders (order_id, customer_id, order_date, total_amount, payment_status, shipping_region)
    VALUES (?, ?, ?, ?, ?, ?);
    """, orders_data)

    cursor.executemany("""
    INSERT INTO order_items (order_id, product_id, quantity, item_price)
    VALUES (?, ?, ?, ?);
    """, order_items_data)

    conn.commit()
    conn.close()

    print("[+] Successfully populated SQLite database!")
    print(f"    - Customers: {len(customers_data)} rows")
    print(f"    - Products:  {len(PRODUCTS_CATALOG)} rows")
    print(f"    - Orders:    {len(orders_data)} rows")
    print(f"    - Items:     {len(order_items_data)} rows")


def setup_mysql_database(host="localhost", port=3306, user="root", password="", database="company_sales"):
    """Creates tables and populates data in a live MySQL database."""
    try:
        import pymysql
    except ImportError:
        print("[!] pymysql is not installed. Please run: pip install pymysql")
        return False, "pymysql not installed"

    try:
        # Connect to MySQL Server (without specifying DB first to create it if needed)
        conn = pymysql.connect(host=host, port=int(port), user=user, password=password)
        cursor = conn.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{database}`;")
        cursor.execute(f"USE `{database}`;")

        # Create Tables
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            customer_id INT AUTO_INCREMENT PRIMARY KEY,
            full_name VARCHAR(100) NOT NULL,
            email VARCHAR(150) NOT NULL UNIQUE,
            city VARCHAR(80) NOT NULL,
            state VARCHAR(80) NOT NULL,
            customer_segment VARCHAR(50) NOT NULL,
            signup_date DATE NOT NULL
        );
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            product_id INT AUTO_INCREMENT PRIMARY KEY,
            product_name VARCHAR(150) NOT NULL,
            category VARCHAR(80) NOT NULL,
            unit_price DECIMAL(10, 2) NOT NULL,
            stock_quantity INT NOT NULL
        );
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            order_id INT AUTO_INCREMENT PRIMARY KEY,
            customer_id INT NOT NULL,
            order_date DATE NOT NULL,
            total_amount DECIMAL(12, 2) NOT NULL,
            payment_status VARCHAR(40) NOT NULL,
            shipping_region VARCHAR(40) NOT NULL,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        );
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            item_id INT AUTO_INCREMENT PRIMARY KEY,
            order_id INT NOT NULL,
            product_id INT NOT NULL,
            quantity INT NOT NULL,
            item_price DECIMAL(10, 2) NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(order_id),
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        );
        """)

        # If already populated, skip
        cursor.execute("SELECT COUNT(*) FROM customers;")
        count = cursor.fetchone()[0]
        if count > 0:
            print(f"[i] MySQL database '{database}' already contains {count} customers. Skipping re-seed.")
            conn.close()
            return True, f"Database '{database}' ready (Already populated with {count} customers)"

        # Seed data from SQLite or scratch
        # Use existing SQLite DB data if available
        if os.path.exists(DB_PATH):
            s_conn = sqlite3.connect(DB_PATH)
            s_cursor = s_conn.cursor()

            s_cursor.execute("SELECT full_name, email, city, state, customer_segment, signup_date FROM customers")
            custs = s_cursor.fetchall()
            cursor.executemany("""
            INSERT INTO customers (full_name, email, city, state, customer_segment, signup_date)
            VALUES (%s, %s, %s, %s, %s, %s)
            """, custs)

            s_cursor.execute("SELECT product_name, category, unit_price, stock_quantity FROM products")
            prods = s_cursor.fetchall()
            cursor.executemany("""
            INSERT INTO products (product_name, category, unit_price, stock_quantity)
            VALUES (%s, %s, %s, %s)
            """, prods)

            s_cursor.execute("SELECT order_id, customer_id, order_date, total_amount, payment_status, shipping_region FROM orders")
            ords = s_cursor.fetchall()
            cursor.executemany("""
            INSERT INTO orders (order_id, customer_id, order_date, total_amount, payment_status, shipping_region)
            VALUES (%s, %s, %s, %s, %s, %s)
            """, ords)

            s_cursor.execute("SELECT order_id, product_id, quantity, item_price FROM order_items")
            items = s_cursor.fetchall()
            cursor.executemany("""
            INSERT INTO order_items (order_id, product_id, quantity, item_price)
            VALUES (%s, %s, %s, %s)
            """, items)

            s_conn.close()

        conn.commit()
        conn.close()
        print(f"[+] MySQL database '{database}' successfully set up and seeded!")
        return True, f"Successfully initialized and seeded MySQL database '{database}'"

    except Exception as e:
        print(f"[!] Error setting up MySQL database: {e}")
        return False, str(e)


if __name__ == "__main__":
    create_sqlite_database()
