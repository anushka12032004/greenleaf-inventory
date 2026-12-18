import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app          # noqa: E402
from app.database import get_db, init_db   # noqa: E402
from app import models              # noqa: E402


@pytest.fixture()
def app(tmp_path):
    """A fresh, separate test database for every test."""
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.db"), "CSRF_ENABLED": False})
    with app.app_context():
        init_db()
        db = get_db()
        models.create_user(db, "admin", "admin123", "admin")
        models.create_user(db, "cashier", "cashier123", "cashier")
        db.execute("INSERT INTO suppliers (name, phone) VALUES ('Test Supplier', '123')")
        rows = [("Milk", "Dairy", 50.0, 20, 5, "2099-01-01"), ("Bread", "Bakery", 30.0, 10, 5, "2099-01-01"),
                ("Rice", "Staples", 100.0, 3, 5, None), ("OldYogurt", "Dairy", 40.0, 5, 2, "2000-01-01")]
        for r in rows:
            db.execute("INSERT INTO products (name, category, unit_price, stock_qty, reorder_level, expiry_date) VALUES (?,?,?,?,?,?)", r)
    return app


@pytest.fixture()
def client(app):
    return app.test_client()


def login(client, user="admin", pw="admin123"):
    return client.post("/login", data={"username": user, "password": pw}, follow_redirects=True)
