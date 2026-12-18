"""Data-access and business logic: users, products, billing."""
import csv
import io
import sqlite3
from datetime import date, datetime

from werkzeug.security import check_password_hash, generate_password_hash

from .database import transaction
from .utils import (ValidationError, clean_text, parse_date, parse_float,
                    parse_int)

CSV_COLUMNS = ["name", "category", "unit_price", "stock_qty", "reorder_level", "expiry_date"]


# ---------- users ----------
def create_user(db, username, password, role):
    if role not in ("admin", "cashier"):
        raise ValidationError("Role must be admin or cashier.")
    if len(password) < 6:
        raise ValidationError("Password must be at least 6 characters.")
    with transaction(db):
        db.execute("INSERT INTO users (username, password_hash, role) VALUES (?,?,?)",
                   (username, generate_password_hash(password), role))


def authenticate(db, username, password):
    row = db.execute("SELECT * FROM users WHERE username = ?", ((username or "").strip(),)).fetchone()
    if row and check_password_hash(row["password_hash"], password or ""):
        return row
    return None


# ---------- products ----------
def validate_product(form):
    return {
        "name": clean_text(form.get("name"), "Name"),
        "category": clean_text(form.get("category"), "Category", 40),
        "unit_price": round(parse_float(form.get("unit_price"), "Unit price", 0), 2),
        "stock_qty": parse_int(form.get("stock_qty"), "Stock quantity", 0),
        "reorder_level": parse_int(form.get("reorder_level", 10), "Reorder level", 0),
        "expiry_date": parse_date(form.get("expiry_date"), "Expiry date"),
        "supplier_id": (parse_int(form.get("supplier_id"), "Supplier", 1)
                        if (form.get("supplier_id") or "").strip() else None),
    }


def list_products(db, q="", category="", status=""):
    sql = "SELECT p.*, s.name AS supplier FROM products p LEFT JOIN suppliers s USING (supplier_id) WHERE 1=1"
    params = []
    if q:
        sql += " AND (p.name LIKE ? OR p.category LIKE ?)"
        params += [f"%{q}%", f"%{q}%"]
    if category:
        sql += " AND p.category = ?"
        params.append(category)
    if status == "low":
        sql += " AND p.stock_qty <= p.reorder_level"
    elif status == "expiring":
        sql += " AND p.expiry_date IS NOT NULL AND p.expiry_date <= date('now','+15 day')"
    return db.execute(sql + " ORDER BY p.name", params).fetchall()


def get_product(db, pid):
    return db.execute("SELECT * FROM products WHERE product_id = ?", (pid,)).fetchone()


def categories(db):
    return [r[0] for r in db.execute("SELECT DISTINCT category FROM products ORDER BY category")]


def suppliers(db):
    return db.execute("SELECT * FROM suppliers ORDER BY name").fetchall()


def add_product(db, data):
    try:
        with transaction(db):
            cur = db.execute(
                "INSERT INTO products (name, category, unit_price, stock_qty, reorder_level, expiry_date, supplier_id)"
                " VALUES (:name,:category,:unit_price,:stock_qty,:reorder_level,:expiry_date,:supplier_id)", data)
        return cur.lastrowid
    except sqlite3.IntegrityError:
        raise ValidationError("A product with this name already exists (or the supplier is invalid).")


def update_product(db, pid, data):
    try:
        with transaction(db):
            cur = db.execute(
                "UPDATE products SET name=:name, category=:category, unit_price=:unit_price, stock_qty=:stock_qty,"
                " reorder_level=:reorder_level, expiry_date=:expiry_date, supplier_id=:supplier_id"
                " WHERE product_id=:pid", {**data, "pid": pid})
    except sqlite3.IntegrityError:
        raise ValidationError("A product with this name already exists (or the supplier is invalid).")
    if cur.rowcount == 0:
        raise ValidationError("Product not found.")


def delete_product(db, pid):
    try:
        with transaction(db):
            cur = db.execute("DELETE FROM products WHERE product_id = ?", (pid,))
    except sqlite3.IntegrityError:
        raise ValidationError("This product has sales history and cannot be deleted. Set its stock to 0 instead.")
    if cur.rowcount == 0:
        raise ValidationError("Product not found.")


def import_products_csv(db, text):
    """Upsert products by name. Valid rows are saved; bad rows are reported with their line number."""
    reader = csv.DictReader(io.StringIO(text))
    missing = [c for c in CSV_COLUMNS if c not in (reader.fieldnames or [])]
    if missing:
        raise ValidationError("CSV is missing columns: " + ", ".join(missing))
    good, errors = [], []
    for line_no, row in enumerate(reader, start=2):
        try:
            good.append(validate_product(row))
        except ValidationError as e:
            errors.append(f"Line {line_no}: {e}")
    added = updated = 0
    with transaction(db):
        for d in good:
            exists = db.execute("SELECT product_id FROM products WHERE name = ?", (d["name"],)).fetchone()
            if exists:
                db.execute("UPDATE products SET category=:category, unit_price=:unit_price, stock_qty=:stock_qty,"
                           " reorder_level=:reorder_level, expiry_date=:expiry_date WHERE name=:name", d)
                updated += 1
            else:
                db.execute("INSERT INTO products (name, category, unit_price, stock_qty, reorder_level, expiry_date)"
                           " VALUES (:name,:category,:unit_price,:stock_qty,:reorder_level,:expiry_date)", d)
                added += 1
    return added, updated, errors


# ---------- billing ----------
def create_bill(db, user_id, items, discount_pct=0, now=None):
    """items: list of (product_id, quantity). Atomic: either the whole bill is saved and stock reduced, or nothing."""
    if not items:
        raise ValidationError("Add at least one item to the bill.")
    discount = parse_float(discount_pct if str(discount_pct).strip() != "" else 0, "Discount", 0, 100)
    merged = {}
    for pid, qty in items:
        pid = parse_int(pid, "Product", 1)
        merged[pid] = merged.get(pid, 0) + parse_int(qty, "Quantity", 1)
    now = now or datetime.now()
    today = now.date().isoformat()
    with transaction(db):
        lines, subtotal = [], 0.0
        for pid, qty in merged.items():
            p = get_product(db, pid)
            if p is None:
                raise ValidationError("One of the selected products does not exist.")
            if p["expiry_date"] and p["expiry_date"] < today:
                raise ValidationError(f"{p['name']} expired on {p['expiry_date']} and cannot be sold.")
            if qty > p["stock_qty"]:
                raise ValidationError(f"Only {p['stock_qty']} of {p['name']} in stock (requested {qty}).")
            lines.append((pid, qty, p["unit_price"]))
            subtotal += qty * p["unit_price"]
        total = round(subtotal * (1 - discount / 100), 2)
        cur = db.execute("INSERT INTO sales (sale_date, sale_time, user_id, discount_pct, total_amount) VALUES (?,?,?,?,?)",
                         (today, now.strftime("%H:%M:%S"), user_id, discount, total))
        sale_id = cur.lastrowid
        for pid, qty, price in lines:
            db.execute("INSERT INTO sale_items (sale_id, product_id, quantity, price) VALUES (?,?,?,?)",
                       (sale_id, pid, qty, price))
            db.execute("UPDATE products SET stock_qty = stock_qty - ? WHERE product_id = ?", (qty, pid))
    return sale_id


def get_bill(db, sale_id):
    sale = db.execute("SELECT s.*, u.username FROM sales s JOIN users u USING (user_id) WHERE sale_id = ?",
                      (sale_id,)).fetchone()
    if sale is None:
        return None, []
    items = db.execute("SELECT si.*, p.name, si.quantity*si.price AS line_total FROM sale_items si "
                       "JOIN products p USING (product_id) WHERE sale_id = ?", (sale_id,)).fetchall()
    return sale, items


def recent_bills(db, user_id=None, limit=10):
    sql = "SELECT s.*, u.username FROM sales s JOIN users u USING (user_id)"
    params = []
    if user_id:
        sql += " WHERE s.user_id = ?"
        params.append(user_id)
    return db.execute(sql + " ORDER BY s.sale_date DESC, s.sale_time DESC, s.sale_id DESC LIMIT ?", params + [limit]).fetchall()
