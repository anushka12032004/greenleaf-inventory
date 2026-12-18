# Project Report: Inventory & Sales Management System for GreenLeaf Grocers
**Author:** Anushka Halder · **Stack:** Python, Flask, SQLite, pandas, Plotly, pytest

## 1. Problem
Paper registers cause stock-outs, expiry losses, billing errors and no quick view of top sellers. GreenLeaf needs one system for products, stock, billing and reports.

## 2. Design
- **Database:** 5 tables in 3NF (see ER_DIAGRAM.md) with PK/FK/CHECK/UNIQUE constraints and indexes.
- **Backend:** Flask app factory; code split into `database`, `models`, `routes`, `reports`, `utils`, `pdf`.
- **Security:** hashed passwords, role checks on every admin route, CSRF tokens, upload size limit, parameterised SQL only.
- **Billing logic:** one transaction per bill; validates stock and expiry; merges duplicate lines; stores the price at sale time.
- **Analytics:** pandas computes revenue, top products, category share, slow movers, turnover; Plotly draws charts. Definitions are written in README so every number can be checked.

## 3. Challenges and how I solved them
1. **Overselling and half-saved bills.** Fixed by wrapping billing in one transaction (`BEGIN IMMEDIATE`) so a failure rolls everything back. Test: `test_cannot_sell_more_than_stock_and_nothing_changes`.
2. **Deleting products with sales history** would break old bills, so deletion is blocked with a clear message.
3. **Revenue vs product figures differ** because discount is on the whole bill. I documented which metric uses which basis instead of hiding it.
4. **Bad user input** (negative numbers, wrong dates, bad CSV rows). Central validators in `utils.py` give friendly messages; CSV import reports each bad line and still saves the good ones.
5. **Realistic test data.** The seed script uses weighted random choices (few best-sellers, long tail) and guarantees alert examples; fixed seed makes results reproducible.

## 4. Results
- All required features and all 5 required reports; bonus: 7-day forecast, Docker.
- 37 automated tests pass. Demo data: 60 products, 700 sales, ~150 days.

## 5. Limitations
Single-shop SQLite; random demo data; simple weekday-average forecast; no GST or user-management page (see README).

## 6. Learnings
Writing the validation and transaction logic first made the web layer small. Tests caught real mistakes early. Writing metric definitions down forced me to decide exactly what each number means.

## 7. Future work
PostgreSQL, GST invoices, barcode scanning, low-stock email alerts, proper forecasting (seasonal models with backtesting).
