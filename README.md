# 🌿 GreenLeaf Grocers: Inventory \& Sales Management System

A Flask + SQLite web app to manage products, stock, billing and sales analytics for a small grocery store.
Replaces paper registers with one system: automatic stock deduction, low-stock / near-expiry alerts, sales reports and charts.

**Live demo:** *add your link here*  |  **Demo logins:** `admin / admin123` · `cashier / cashier123` (demo data only)

## Screenshots

*!\[Login](docs/screenshots/login.png)*

*!\[Dashboard](docs/screenshots/dashboard.png)*

*!\[Products](docs/screenshots/products.png)*

*!\[Bill](docs/screenshots/bill.png)*

*!\[Reports](docs/screenshots/reports.png)*

## Features

|Area|What it does|
|-|-|
|Login \& roles|Admin: products + reports + billing. Cashier: billing only. Passwords hashed (werkzeug), CSRF protection on every form|
|Products|Add / edit / delete / search / filter (low stock, expiring), CSV import + export|
|Billing|Multi-item bill, discount %, **atomic** stock deduction, PDF + CSV bill download|
|Alerts|Low stock (at or below reorder level), expiring within 15 days|
|Reports|Daily, monthly, top 10 products, category share, low stock, expiry, slow-moving; date range; revenue ⇄ quantity chart toggle; CSV export of every table|
|Bonus|7-day revenue forecast, Dockerfile|

## Quick start

```bash
python -m venv .venv \&\& source .venv/bin/activate      # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
python seed\_data.py            # creates instance/greenleaf.db with 60 products, 700 sales, 2 users
flask --app run run            # open http://127.0.0.1:5000
pytest                         # 37 tests, uses a separate temporary database
```

Set `SECRET\_KEY` in the environment for any real deployment.

## Project structure

```
app/
  \_\_init\_\_.py   app factory, CSRF, error pages      models.py   products, users, billing logic
  database.py   connection + transaction helper     reports.py  pandas analytics + Plotly charts
  routes.py     web routes                          utils.py    validation + login decorators
  pdf.py        PDF/CSV bill                        schema.sql  tables, constraints, indexes
  templates/ static/
seed\_data.py    demo data generator (random, fixed seed = reproducible)
tests/          pytest suite
docs/           ER diagram, methodology, project report
```

## Database design

See [docs/ER\_DIAGRAM.md](docs/ER_DIAGRAM.md). Tables: `users`, `suppliers`, `products`, `sales`, `sale\_items` (3NF).
Constraints: primary + foreign keys, `CHECK` (price ≥ 0, stock ≥ 0, quantity > 0, discount 0-100, valid role), `UNIQUE` (username, product name), indexes on sale date and foreign keys.
Extra columns beyond the brief: `products.supplier\_id`, `sales.discount\_pct` (needed to bill with discount).

## Methodology: exact definitions used

|Metric|Definition|
|-|-|
|Total revenue|Sum of `sales.total\_amount` (**after** bill discount) in the date range|
|Average bill value|Total revenue ÷ number of bills|
|Stock turnover|Units sold ÷ average inventory units; average inventory = current stock + units sold ÷ 2 (stock at period start ≈ current + sold)|
|Low-stock items|Products with `stock\_qty <= reorder\_level`|
|Top category share %|Top category's line-total revenue ÷ all line-total revenue × 100|
|Top products / category share|Based on `quantity × price` at sale time (**before** bill-level discount)|
|Slow-moving|In stock and 0 units sold in the last 30 days|
|Expiry report|Not yet expired and expiring within 15 days|
|7-day forecast|Mean revenue of the same weekday over the last 8 weeks. A planning **estimate**, not a guaranteed result|

## Validation \& error handling

* Rejected with a friendly message (never a crash): negative/zero/decimal/text quantities, negative prices or stock, invalid dates, discount outside 0-100, overselling, selling **expired** products, duplicate product names, bad CSV rows (reported by line number; good rows still import), bad report dates (falls back to last 30 days).
* Billing runs in one database transaction: if any line fails, **nothing** is saved and stock is unchanged.
* A product that already has sales cannot be deleted (keeps history correct); set stock to 0 instead.

## Testing

`pytest`: 37 tests (login, roles, product validation, billing maths, atomic rollback, expiry rule, CSV import, delete rules, every report, CSRF).
Each test uses its own temporary database, so your real data is never touched. See [docs/TEST\_REPORT.md](docs/TEST_REPORT.md).

## Limitations (honest list)

* SQLite suits one shop; many shops / heavy traffic would need PostgreSQL.
* Demo data is randomly generated, so charts show realistic *shape*, not real business facts.
* The forecast is a simple weekday average, not a statistical model; it ignores holidays and trends.
* No password reset or user-management page; create users with `models.create\_user`.
* Currency is shown as ₹ and taxes (GST) are not modelled.

## Deploy

* **Docker:** `docker build -t greenleaf . \&\& docker run -p 8000:8000 greenleaf` (auto-seeds demo data on first start).
* **Render (free):** New Web Service → build `pip install -r requirements.txt` → start `gunicorn run:app` → env `AUTO\_SEED=1`, `SECRET\_KEY=<random>`. Free tier disk is temporary, so demo data re-seeds after restarts.

Version: 1.0.0 (see CHANGELOG.md)

