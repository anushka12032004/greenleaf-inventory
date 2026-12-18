"""Analytics with pandas + Plotly charts.

Definitions (also in README):
- Revenue (daily/monthly/KPIs)  = sales.total_amount, i.e. AFTER bill discount.
- Product / category figures    = quantity * price at sale time, i.e. BEFORE bill discount.
- Low stock                     = stock_qty <= reorder_level.
- Slow moving                   = in stock, and <= `max_units` units sold in the last `days` days.
- Stock turnover                = units sold in period / average inventory units,
                                  where average inventory = current stock + units sold / 2.
"""
from datetime import date, timedelta

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio


def _d(x):
    return x if isinstance(x, date) else date.fromisoformat(x)


def sales_lines(db, start=None, end=None):
    sql = ("SELECT s.sale_id, s.sale_date, p.product_id, p.name, p.category, si.quantity, si.price, "
           "si.quantity * si.price AS line_total FROM sale_items si "
           "JOIN sales s ON s.sale_id = si.sale_id JOIN products p ON p.product_id = si.product_id WHERE 1=1")
    params = []
    if start:
        sql += " AND s.sale_date >= ?"; params.append(str(start))
    if end:
        sql += " AND s.sale_date <= ?"; params.append(str(end))
    return pd.read_sql_query(sql, db, params=params)


def sales_headers(db, start=None, end=None):
    sql = "SELECT sale_id, sale_date, total_amount, discount_pct FROM sales WHERE 1=1"
    params = []
    if start:
        sql += " AND sale_date >= ?"; params.append(str(start))
    if end:
        sql += " AND sale_date <= ?"; params.append(str(end))
    return pd.read_sql_query(sql, db, params=params)


def daily_revenue(db, start=None, end=None):
    h = sales_headers(db, start, end)
    if h.empty:
        return pd.DataFrame(columns=["sale_date", "revenue", "bills"])
    out = h.groupby("sale_date").agg(revenue=("total_amount", "sum"), bills=("sale_id", "count")).reset_index()
    out["revenue"] = out["revenue"].round(2)
    return out


def monthly_revenue(db, start=None, end=None):
    h = sales_headers(db, start, end)
    if h.empty:
        return pd.DataFrame(columns=["month", "revenue", "bills"])
    h["month"] = h["sale_date"].str[:7]
    out = h.groupby("month").agg(revenue=("total_amount", "sum"), bills=("sale_id", "count")).reset_index()
    out["revenue"] = out["revenue"].round(2)
    return out


def daily_series(db, start, end, metric="revenue"):
    if metric == "quantity":
        l = sales_lines(db, start, end)
        if l.empty:
            return pd.DataFrame(columns=["sale_date", "value"])
        return l.groupby("sale_date")["quantity"].sum().reset_index(name="value")
    d = daily_revenue(db, start, end)
    return d.rename(columns={"revenue": "value"})[["sale_date", "value"]] if not d.empty else pd.DataFrame(columns=["sale_date", "value"])


def top_products(db, start=None, end=None, n=10, metric="revenue"):
    l = sales_lines(db, start, end)
    if l.empty:
        return pd.DataFrame(columns=["name", "category", "quantity", "revenue"])
    g = l.groupby(["name", "category"]).agg(quantity=("quantity", "sum"), revenue=("line_total", "sum")).reset_index()
    g["revenue"] = g["revenue"].round(2)
    col = "quantity" if metric == "quantity" else "revenue"
    return g.sort_values(col, ascending=False).head(n).reset_index(drop=True)


def category_share(db, start=None, end=None):
    l = sales_lines(db, start, end)
    if l.empty:
        return pd.DataFrame(columns=["category", "quantity", "revenue", "share_pct"])
    g = l.groupby("category").agg(quantity=("quantity", "sum"), revenue=("line_total", "sum")).reset_index()
    g["share_pct"] = (g["revenue"] / g["revenue"].sum() * 100).round(2)
    g["revenue"] = g["revenue"].round(2)
    return g.sort_values("revenue", ascending=False).reset_index(drop=True)


def slow_moving(db, as_of=None, days=30, max_units=0):
    as_of = _d(as_of or date.today())
    since = as_of - timedelta(days=days)
    prods = pd.read_sql_query("SELECT product_id, name, category, stock_qty FROM products WHERE stock_qty > 0", db)
    if prods.empty:
        return prods.assign(units_sold=[])
    l = sales_lines(db, since, as_of)
    sold = l.groupby("product_id")["quantity"].sum() if not l.empty else pd.Series(dtype=int)
    prods["units_sold"] = prods["product_id"].map(sold).fillna(0).astype(int)
    return (prods[prods["units_sold"] <= max_units]
            .sort_values(["units_sold", "stock_qty"], ascending=[True, False]).reset_index(drop=True))


def low_stock(db):
    return pd.read_sql_query(
        "SELECT p.product_id, p.name, p.category, p.stock_qty, p.reorder_level, s.name AS supplier, s.phone "
        "FROM products p LEFT JOIN suppliers s USING (supplier_id) WHERE p.stock_qty <= p.reorder_level "
        "ORDER BY (p.stock_qty - p.reorder_level), p.name", db)


def expiring(db, days=15, as_of=None):
    as_of = _d(as_of or date.today())
    return pd.read_sql_query(
        "SELECT product_id, name, category, stock_qty, expiry_date FROM products "
        "WHERE expiry_date IS NOT NULL AND expiry_date >= ? AND expiry_date <= ? ORDER BY expiry_date",
        db, params=[as_of.isoformat(), (as_of + timedelta(days=days)).isoformat()])


def kpis(db, start=None, end=None):
    h = sales_headers(db, start, end)
    l = sales_lines(db, start, end)
    revenue = float(h["total_amount"].sum()) if not h.empty else 0.0
    bills = int(len(h))
    units = int(l["quantity"].sum()) if not l.empty else 0
    stock_units = int(pd.read_sql_query("SELECT COALESCE(SUM(stock_qty),0) AS s FROM products", db)["s"][0])
    avg_inventory = stock_units + units / 2
    cats = category_share(db, start, end)
    return {
        "total_revenue": round(revenue, 2),
        "bills": bills,
        "avg_bill": round(revenue / bills, 2) if bills else 0.0,
        "units_sold": units,
        "stock_turnover": round(units / avg_inventory, 3) if avg_inventory else 0.0,
        "low_stock_count": int(len(low_stock(db))),
        "top_category": cats.iloc[0]["category"] if not cats.empty else "-",
        "top_category_share": float(cats.iloc[0]["share_pct"]) if not cats.empty else 0.0,
    }


def forecast_next_7_days(db, as_of=None, weeks=8):
    """Weekday-average forecast: mean revenue of the same weekday over the last `weeks` weeks.
    A simple estimate for planning, NOT a guaranteed outcome."""
    as_of = _d(as_of or date.today())
    start = as_of - timedelta(days=weeks * 7 - 1)
    d = daily_revenue(db, start, as_of)
    idx = pd.date_range(start, as_of)
    s = pd.Series(0.0, index=idx)
    for _, r in d.iterrows():
        s[pd.Timestamp(r["sale_date"])] = r["revenue"]
    by_wd = s.groupby(s.index.dayofweek).mean()
    rows = []
    for i in range(1, 8):
        day = as_of + timedelta(days=i)
        rows.append({"date": day.isoformat(), "weekday": day.strftime("%a"),
                     "forecast_revenue": round(float(by_wd.get(day.weekday(), 0.0)), 2)})
    return pd.DataFrame(rows)


# ---------- charts ----------
def _html(fig):
    fig.update_layout(margin=dict(l=40, r=20, t=50, b=40), height=340, template="plotly_white")
    return pio.to_html(fig, full_html=False, include_plotlyjs=False)


def charts(db, start, end, metric="revenue"):
    label = "Units sold" if metric == "quantity" else "Revenue"
    out = {}
    d = daily_series(db, start, end, metric)
    out["daily"] = _html(go.Figure(go.Scatter(x=d["sale_date"], y=d["value"], mode="lines+markers"))
                         .update_layout(title=f"Daily {label.lower()}", yaxis_title=label))
    m = monthly_revenue(db, start, end)
    if metric == "quantity":
        l = sales_lines(db, start, end)
        if not l.empty:
            l["month"] = l["sale_date"].str[:7]
            m = l.groupby("month")["quantity"].sum().reset_index(name="revenue")
    out["monthly"] = _html(go.Figure(go.Bar(x=m["month"], y=m["revenue"]))
                           .update_layout(title=f"Monthly {label.lower()}", yaxis_title=label))
    t = top_products(db, start, end, 10, metric)
    ycol = "quantity" if metric == "quantity" else "revenue"
    out["top"] = _html(go.Figure(go.Bar(x=t[ycol], y=t["name"], orientation="h"))
                       .update_layout(title=f"Top 10 products by {label.lower()}", yaxis=dict(autorange="reversed")))
    c = category_share(db, start, end)
    out["category"] = _html(go.Figure(go.Pie(labels=c["category"], values=c["quantity" if metric == "quantity" else "revenue"], hole=0.4))
                            .update_layout(title=f"Category share ({label.lower()})"))
    return out
