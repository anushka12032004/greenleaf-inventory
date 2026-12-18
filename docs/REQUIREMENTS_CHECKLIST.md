# Requirement → where it is done

| Requirement | Where |
|---|---|
| SQLite DB, ≥ 5 tables, PK/FK/constraints | `app/schema.sql` |
| ER diagram + normalisation | `docs/ER_DIAGRAM.md` |
| 50+ products, 500+ sales, seed script | `seed_data.py` (60 products, 700 sales) |
| Flask + modules (models, routes, database, reports, utils) | `app/` |
| Password hashing | `app/models.py` (werkzeug) |
| Roles admin/cashier | `app/utils.py` decorators, `tests::test_cashier_blocked_from_admin_pages` |
| Product add/edit/delete/search | `app/routes.py`, `app/templates/products.html` |
| Billing, total, discount, auto stock deduction | `models.create_bill` |
| Low-stock + near-expiry alerts (15 days) | dashboard, products filters, reports |
| CSV import / export | `models.import_products_csv`, `/products/export.csv`, report exports |
| pandas: daily/monthly revenue, top 10, category share, slow-moving | `app/reports.py` |
| Validation + friendly errors | `app/utils.py`, error handlers |
| ≥ 10 tests, separate test DB | `tests/` (37 tests) |
| 5 reports | reports page |
| 5 KPIs | dashboard + reports page |
| Charts (plotly), date range, revenue/quantity toggle | reports page |
| Bill as PDF or CSV | `app/pdf.py` |
| README + screenshots | `README.md` (add screenshots) |
| Project report | `docs/PROJECT_REPORT.md` |
| Bonus: forecast, Docker | `reports.forecast_next_7_days`, `Dockerfile` |
