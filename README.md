# 🌿 GreenLeaf Grocers: Inventory & Sales Management System

A Flask + SQLite web app to manage products, stock, billing and sales analytics for a small grocery store.
Replaces paper registers with one system: automatic stock deduction, low-stock / near-expiry alerts, sales reports and charts.

**Live demo:** https://greenleaf-inventory-pk7q.onrender.com | **Demo logins:** `admin / admin123` · `cashier / cashier123` (demo data only)

## Screenshots

![Login](docs/screenshots/login.png)

![Dashboard](docs/screenshots/dashboard.png)

![Products](docs/screenshots/products.png)

![Bill](docs/screenshots/bill.png)

![Reports](docs/screenshots/reports.png)

## Features

| Area | What it does |
|---|---|
| Login & roles | Admin: products + reports + billing. Cashier: billing only. Passwords hashed (werkzeug), CSRF protection on every form |
| Products | Add / edit / delete / search / filter (low stock, expiring), CSV import + export |
| Billing | Multi-item bill, discount %, **atomic** stock deduction, PDF + CSV bill download |
| Alerts | Low stock (at or below reorder level), expiring within 15 days |
| Reports | Daily, monthly, top 10 products, category share, low stock, expiry, slow-moving; date range; revenue / quantity chart toggle; CSV export of every table |
| Bonus | 7-day revenue forecast, Dockerfile |

## Quick start (Windows)

```
pip install -r requirements.txt
python seed_data.py
python -m flask --app run run
```

Then open http://127.0.0.1:5000 and log in with `admin / admin123`.

Run the tests (they use a separate temporary database):

```
python -m pytest
```

On Mac/Linux, use `python3` and `source .venv/bin/activate` if you use a virtual environment. Set `SECRET_KEY` in the environment for any real deployment.

## Project structure

```
app/
  __init__.py   app factory, CSRF, error pages      models.py   products, users, billing logic
  database.py   connection + transaction helper     reports.py  pandas analytics + Plotly charts
  routes.py     web routes                          utils.py    validation + login decorators
  pdf.py        PDF/CSV bill                        schema.sql  tables, constraints, indexes
  templates/ static/
seed_data.py    demo data generator (random, fixed seed = reproducible)
tests/          pytest suite (37 tests)
docs/           ER diagram, project report, test report, checklist
```

## Database design

See [docs/ER_DIAGRAM.md](docs/ER_DIAGRAM.md). Tables: `users`, `suppliers`, `products`, `sales`, `sale_items` (3NF).
Constraints: primary + foreign keys, `CHECK` (price >= 0, stock >= 0, quantity > 0, discount 0-100, valid role), `UNIQUE` (username, product name), indexes on sale date and foreign keys.
Extra columns beyond the brief: `products.supplier_id`, `sales.discount_pct` (needed to bill with discount).

## Methodology: exact definitions used

| Metric | Definition |
|---|---|
| Total revenue | Sum of `sales.total_amount` (**after** bill discount) in the date range |
| Average bill value | Total revenue / number of bills |
| Stock turnover | Units sold / average inventory units; average inventory = current stock + units sold / 2 |
| Low-stock items | Products with `stock_qty <= reorder_level` |
| Top category share % | Top category's line-total revenue / all line-total revenue x 100 |
| Top products / category share | Based on `quantity x price` at sale time (**before** bill-level discount) |
| Slow-moving | In stock and 0 units sold in the last 30 days |
| Expiry report | Not yet expired and expiring within 15 days |
| 7-day forecast | Mean revenue of the same weekday over the last 8 weeks. A planning **estimate**, not a guaranteed result |

## Validation and error handling

- Rejected with a friendly message (never a crash): negative, zero, decimal or text quantities, negative prices or stock, invalid dates, discount outside 0-100, overselling, selling **expired** products, duplicate product names, bad CSV rows (reported by line number; good rows still import), bad report dates (falls back to the last 30 days).
- Billing runs in one database transaction: if any line fails, **nothing** is saved and stock is unchanged.
- A product that already has sales cannot be deleted (keeps history correct); set its stock to 0 instead.

## Testing

`python -m pytest`: 37 tests (login, roles, product validation, billing maths, atomic rollback, expiry rule, CSV import, delete rules, every report, CSRF).
Each test uses its own temporary database, so real data is never touched. See [docs/TEST_REPORT.md](docs/TEST_REPORT.md).

## Limitations

- SQLite suits one shop; many shops or heavy traffic would need PostgreSQL.
- Demo data is randomly generated, so charts show a realistic shape, not real business facts.
- The forecast is a simple weekday average, not a statistical model; it ignores holidays and trends.
- No password reset or user-management page.
- Currency is shown as ₹ and taxes (GST) are not modelled.

## Deploy

- **Docker:** `docker build -t greenleaf .` then `docker run -p 8000:8000 greenleaf` (auto-seeds demo data on first start).
- **Render (free):** New Web Service, build command `pip install -r requirements.txt`, start command `gunicorn run:app`, environment variables `AUTO_SEED=1` and `SECRET_KEY=<random text>`. The free tier disk is temporary, so demo data is re-created after restarts.

Version: 1.0.0 (see CHANGELOG.md)