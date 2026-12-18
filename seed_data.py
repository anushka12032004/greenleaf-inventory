"""Generate demo data: 8 suppliers, 60 products, 700 sales over the last ~150 days.

Usage:  python seed_data.py            (creates instance/greenleaf.db)
Logins: admin / admin123  and  cashier / cashier123   (demo only - change for real use)
"""
import os
import random
import sqlite3
import sys
from datetime import date, datetime, timedelta

from werkzeug.security import generate_password_hash

CATALOG = {
    "Fruits & Vegetables": ["Banana", "Apple", "Tomato", "Potato", "Onion", "Carrot", "Spinach", "Mango", "Orange", "Cabbage"],
    "Dairy & Eggs": ["Milk 1L", "Curd 500g", "Paneer 200g", "Butter 100g", "Cheese Slices", "Eggs (12)", "Ghee 500ml", "Buttermilk"],
    "Bakery": ["White Bread", "Brown Bread", "Burger Buns", "Cake Rusk", "Cookies Pack", "Croissant"],
    "Staples": ["Basmati Rice 1kg", "Wheat Flour 5kg", "Toor Dal 1kg", "Sugar 1kg", "Salt 1kg", "Mustard Oil 1L", "Moong Dal 1kg", "Poha 500g"],
    "Beverages": ["Tea 250g", "Coffee 100g", "Orange Juice 1L", "Cola 750ml", "Mineral Water 1L", "Coconut Water"],
    "Snacks": ["Potato Chips", "Namkeen Mix", "Biscuits", "Instant Noodles", "Chocolate Bar", "Popcorn", "Peanuts 200g"],
    "Household": ["Detergent 1kg", "Dish Soap", "Toilet Cleaner", "Tissue Roll", "Garbage Bags", "Floor Cleaner"],
    "Personal Care": ["Soap Bar", "Shampoo 180ml", "Toothpaste", "Hand Wash", "Face Wash", "Body Lotion"],
}
SUPPLIERS = [("Fresh Farm Co", "9830011101"), ("Dairy Direct", "9830011102"), ("Daily Bake", "9830011103"),
             ("Grain Traders", "9830011104"), ("Sip & Co", "9830011105"), ("Snack Hub", "9830011106"),
             ("CleanCo", "9830011107"), ("CareWell", "9830011108")]
SHORT_LIFE = {"Fruits & Vegetables": (3, 12), "Dairy & Eggs": (4, 25), "Bakery": (2, 8)}


def seed(db_path, days=150, n_sales=700, rng_seed=42):
    random.seed(rng_seed)
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    db = sqlite3.connect(db_path)
    db.execute("PRAGMA foreign_keys = ON")
    with open(os.path.join(here, "app", "schema.sql"), encoding="utf-8") as f:
        db.executescript(f.read())
    db.executemany("INSERT INTO users (username, password_hash, role) VALUES (?,?,?)",
                   [("admin", generate_password_hash("admin123"), "admin"),
                    ("cashier", generate_password_hash("cashier123"), "cashier")])
    db.executemany("INSERT INTO suppliers (name, phone, email) VALUES (?,?,?)",
                   [(n, p, n.lower().replace(" ", "").replace("&", "") + "@example.com") for n, p in SUPPLIERS])
    today = date.today()
    products = []
    for ci, (cat, names) in enumerate(CATALOG.items()):
        for name in names:
            price = round(random.uniform(15, 450), 2) if cat != "Fruits & Vegetables" else round(random.uniform(20, 120), 2)
            lo, hi = SHORT_LIFE.get(cat, (40, 400))
            expiry = (today + timedelta(days=random.randint(lo, hi))).isoformat()
            products.append((name, cat, price, random.randint(5, 150), random.choice([10, 15, 20, 25]), expiry, ci + 1))
    db.executemany("INSERT INTO products (name, category, unit_price, stock_qty, reorder_level, expiry_date, supplier_id)"
                   " VALUES (?,?,?,?,?,?,?)", products)
    prices = {r[0]: r[1] for r in db.execute("SELECT product_id, unit_price FROM products")}
    pids = list(prices)
    weights = [random.random() ** 2 + 0.05 for _ in pids]          # a few best-sellers, a long tail
    never_sold = set(random.sample(pids, 6))                        # guarantees slow-moving examples
    weights = [0 if p in never_sold else w for p, w in zip(pids, weights)]
    for _ in range(n_sales):
        d = today - timedelta(days=random.randint(0, days))
        t = datetime(d.year, d.month, d.day, random.randint(8, 21), random.randint(0, 59), random.randint(0, 59))
        chosen = random.choices(pids, weights=weights, k=random.randint(1, 5))
        lines = {}
        for p in chosen:
            lines[p] = lines.get(p, 0) + random.randint(1, 4)
        disc = random.choice([0, 0, 0, 5, 10])
        total = round(sum(prices[p] * q for p, q in lines.items()) * (1 - disc / 100), 2)
        cur = db.execute("INSERT INTO sales (sale_date, sale_time, user_id, discount_pct, total_amount) VALUES (?,?,?,?,?)",
                         (d.isoformat(), t.strftime("%H:%M:%S"), random.choice([1, 2]), disc, total))
        db.executemany("INSERT INTO sale_items (sale_id, product_id, quantity, price) VALUES (?,?,?,?)",
                       [(cur.lastrowid, p, q, prices[p]) for p, q in lines.items()])
    # make sure alerts have something to show
    db.execute("UPDATE products SET stock_qty = 3 WHERE product_id IN (SELECT product_id FROM products ORDER BY RANDOM() LIMIT 6)")
    db.execute("UPDATE products SET expiry_date = date('now','+5 day') WHERE product_id IN (SELECT product_id FROM products ORDER BY RANDOM() LIMIT 4)")
    db.commit()
    db.close()


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "instance", "greenleaf.db")
    seed(path)
    print(f"Seeded {path}  (admin/admin123, cashier/cashier123)")
