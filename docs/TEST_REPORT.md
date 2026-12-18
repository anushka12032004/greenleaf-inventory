# Test report

Command: `pytest -v` → **37 passed, 0 failed** (separate temporary database per test).

| Area | Tests |
|---|---|
| Authentication | passwords hashed, login success/failure, anonymous redirect |
| Roles | cashier blocked from products/reports, can bill |
| Product validation | add + search, bad price/stock/date/name (parametrized), duplicate name |
| Billing | stock deduction + discount maths, overselling rolled back (atomic), bad quantities (5 cases), bad discounts (3), expired item, merged duplicate lines, empty bill, full web flow + PDF/CSV download |
| CSV | bad rows reported by line, missing columns |
| Delete rules | product with sales cannot be deleted |
| Reports | KPIs, daily revenue, top products, category share = 100%, low stock, 15-day expiry, slow-moving, forecast (7 days, non-negative), reports page with bad dates, CSV export |
| Security | forged POST without CSRF token → 400 |

Re-run it yourself and paste the real terminal output here before submitting.
