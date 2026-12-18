from datetime import date, timedelta

import pytest

from app import models, reports
from app.database import get_db
from app.utils import ValidationError
from conftest import login


def pid(db, name):
    return db.execute("SELECT product_id FROM products WHERE name=?", (name,)).fetchone()[0]


def stock(db, name):
    return db.execute("SELECT stock_qty FROM products WHERE name=?", (name,)).fetchone()[0]


# ---------- login & roles ----------
def test_passwords_are_hashed(app):
    with app.app_context():
        h = get_db().execute("SELECT password_hash FROM users WHERE username='admin'").fetchone()[0]
        assert h != "admin123" and h.startswith(("scrypt:", "pbkdf2:"))


def test_login_success_and_failure(client):
    assert b"Wrong username or password" in login(client, "admin", "bad").data
    assert b"Welcome, admin" in login(client).data


def test_cashier_blocked_from_admin_pages(client):
    login(client, "cashier", "cashier123")
    for url in ("/products", "/reports", "/products/new"):
        r = client.get(url, follow_redirects=False)
        assert r.status_code == 302 and "/dashboard" in r.headers["Location"]
    assert client.get("/billing").status_code == 200


def test_anonymous_redirected_to_login(client):
    assert "/login" in client.get("/dashboard").headers["Location"]


# ---------- product validation ----------
def test_admin_can_add_and_search_product(client):
    login(client)
    r = client.post("/products/new", data={"name": "Tea", "category": "Beverages", "unit_price": "120",
                                           "stock_qty": "10", "reorder_level": "3"}, follow_redirects=True)
    assert b"Product added" in r.data
    assert b"Tea" in client.get("/products?q=tea").data
    assert b"Tea" not in client.get("/products?q=zzz").data


@pytest.mark.parametrize("field,value", [("unit_price", "-5"), ("stock_qty", "-1"), ("stock_qty", "abc"),
                                         ("expiry_date", "2026-13-45"), ("name", "")])
def test_product_validation_rejects_bad_input(client, field, value):
    login(client)
    data = {"name": "X", "category": "C", "unit_price": "10", "stock_qty": "1", "reorder_level": "1"}
    data[field] = value
    r = client.post("/products/new", data=data)
    assert r.status_code == 200 and b"flash error" in r.data      # re-shows form with a friendly message


def test_duplicate_product_name_rejected(app):
    with app.app_context():
        with pytest.raises(ValidationError):
            models.add_product(get_db(), models.validate_product(
                {"name": "Milk", "category": "Dairy", "unit_price": "1", "stock_qty": "1", "reorder_level": "1"}))


# ---------- billing ----------
def test_bill_deducts_stock_and_totals_with_discount(app):
    with app.app_context():
        db = get_db()
        sid = models.create_bill(db, 1, [(pid(db, "Milk"), 4), (pid(db, "Bread"), 2)], discount_pct=10)
        sale, items = models.get_bill(db, sid)
        assert sale["total_amount"] == round((4 * 50 + 2 * 30) * 0.9, 2) == 234.0
        assert len(items) == 2 and stock(db, "Milk") == 16 and stock(db, "Bread") == 8


def test_cannot_sell_more_than_stock_and_nothing_changes(app):
    with app.app_context():
        db = get_db()
        with pytest.raises(ValidationError, match="Only 3 of Rice"):
            models.create_bill(db, 1, [(pid(db, "Milk"), 1), (pid(db, "Rice"), 4)])
        assert stock(db, "Milk") == 20                                   # rolled back: all-or-nothing
        assert db.execute("SELECT COUNT(*) FROM sales").fetchone()[0] == 0


@pytest.mark.parametrize("qty", ["0", "-2", "1.5", "abc", ""])
def test_bad_quantities_rejected(app, qty):
    with app.app_context():
        db = get_db()
        with pytest.raises(ValidationError):
            models.create_bill(db, 1, [(pid(db, "Milk"), qty)])


@pytest.mark.parametrize("disc", ["-1", "101", "x"])
def test_bad_discount_rejected(app, disc):
    with app.app_context():
        db = get_db()
        with pytest.raises(ValidationError):
            models.create_bill(db, 1, [(pid(db, "Milk"), 1)], discount_pct=disc)


def test_expired_product_cannot_be_sold(app):
    with app.app_context():
        db = get_db()
        with pytest.raises(ValidationError, match="expired"):
            models.create_bill(db, 1, [(pid(db, "OldYogurt"), 1)])


def test_duplicate_lines_are_merged(app):
    with app.app_context():
        db = get_db()
        sid = models.create_bill(db, 1, [(pid(db, "Milk"), 2), (pid(db, "Milk"), 3)])
        assert len(models.get_bill(db, sid)[1]) == 1 and stock(db, "Milk") == 15


def test_empty_bill_rejected(app):
    with app.app_context():
        with pytest.raises(ValidationError):
            models.create_bill(get_db(), 1, [])


def test_billing_page_end_to_end_and_downloads(client, app):
    login(client, "cashier", "cashier123")
    with app.app_context():
        p = pid(get_db(), "Milk")
    r = client.post("/billing", data={"product_id": [str(p)], "quantity": ["2"], "discount": "0"}, follow_redirects=True)
    assert b"Bill created" in r.data
    assert client.get("/bills/1.pdf").data.startswith(b"%PDF")
    assert b"Milk" in client.get("/bills/1.csv").data


def test_oversell_via_web_shows_friendly_error(client, app):
    login(client, "cashier", "cashier123")
    with app.app_context():
        p = pid(get_db(), "Rice")
    r = client.post("/billing", data={"product_id": [str(p)], "quantity": ["99"], "discount": "0"})
    assert r.status_code == 200 and b"Only 3 of Rice" in r.data


# ---------- CSV import ----------
def test_csv_import_reports_bad_rows(app):
    csv_text = ("name,category,unit_price,stock_qty,reorder_level,expiry_date\n"
                "Jam,Staples,80,10,2,2099-05-05\n"
                "Bad,Staples,-3,10,2,\n"
                "Milk,Dairy,55,30,5,2099-01-01\n")
    with app.app_context():
        added, updated, errors = models.import_products_csv(get_db(), csv_text)
        assert (added, updated) == (1, 1) and len(errors) == 1 and "Line 3" in errors[0]


def test_csv_import_missing_columns(app):
    with app.app_context():
        with pytest.raises(ValidationError, match="missing columns"):
            models.import_products_csv(get_db(), "name,price\nA,1\n")


def test_delete_product_with_sales_is_blocked(app):
    with app.app_context():
        db = get_db()
        models.create_bill(db, 1, [(pid(db, "Milk"), 1)])
        with pytest.raises(ValidationError, match="sales history"):
            models.delete_product(db, pid(db, "Milk"))
        models.delete_product(db, pid(db, "Bread"))                 # never sold -> deletable


# ---------- reports ----------
def _two_days_of_sales(db):
    today = date.today()
    for d, total in [(today - timedelta(days=1), 100.0), (today, 50.0)]:
        cur = db.execute("INSERT INTO sales (sale_date, sale_time, user_id, discount_pct, total_amount) VALUES (?,?,?,?,?)",
                         (d.isoformat(), "10:00:00", 1, 0, total))
        db.execute("INSERT INTO sale_items (sale_id, product_id, quantity, price) VALUES (?,?,?,?)",
                   (cur.lastrowid, pid(db, "Milk"), int(total // 50), 50.0))


def test_kpis_and_daily_revenue(app):
    with app.app_context():
        db = get_db(); _two_days_of_sales(db)
        k = reports.kpis(db)
        assert k["total_revenue"] == 150.0 and k["bills"] == 2 and k["avg_bill"] == 75.0
        assert k["top_category"] == "Dairy" and k["top_category_share"] == 100.0
        assert list(reports.daily_revenue(db)["revenue"]) == [100.0, 50.0]


def test_top_products_and_category_share(app):
    with app.app_context():
        db = get_db(); _two_days_of_sales(db)
        assert reports.top_products(db).iloc[0]["name"] == "Milk"
        assert reports.category_share(db)["share_pct"].sum() == pytest.approx(100.0)


def test_low_stock_report(app):
    with app.app_context():
        assert list(reports.low_stock(get_db())["name"]) == ["Rice"]


def test_expiry_report_15_days(app):
    with app.app_context():
        db = get_db()
        soon = (date.today() + timedelta(days=10)).isoformat()
        db.execute("UPDATE products SET expiry_date=? WHERE name='Bread'", (soon,))
        assert list(reports.expiring(db)["name"]) == ["Bread"]


def test_slow_moving_detects_unsold(app):
    with app.app_context():
        db = get_db(); _two_days_of_sales(db)
        names = set(reports.slow_moving(db)["name"])
        assert "Milk" not in names and {"Bread", "Rice"} <= names


def test_forecast_has_7_nonnegative_days(app):
    with app.app_context():
        db = get_db(); _two_days_of_sales(db)
        f = reports.forecast_next_7_days(db)
        assert len(f) == 7 and (f["forecast_revenue"] >= 0).all()


def test_reports_page_renders_and_bad_dates_dont_crash(client):
    login(client)
    assert client.get("/reports").status_code == 200
    r = client.get("/reports?start=garbage&end=2020-99-99&metric=quantity")
    assert r.status_code == 200 and b"valid date" in r.data
    assert client.get("/reports/export/low_stock.csv").mimetype == "text/csv"


def test_csrf_blocks_forged_post(tmp_path):
    from app import create_app
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "c.db")})
    assert app.test_client().post("/login", data={"username": "a", "password": "b"}).status_code == 400
