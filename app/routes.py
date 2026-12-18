"""All web routes (one blueprint, grouped by feature)."""
import io
from datetime import date, timedelta

from flask import (Blueprint, Response, flash, redirect, render_template,
                   request, session, url_for)

from . import models, reports
from .database import get_db
from .pdf import bill_csv, bill_pdf
from .utils import ValidationError, admin_required, login_required, parse_date

bp = Blueprint("main", __name__)


# ---------- auth ----------
@bp.route("/")
def index():
    return redirect(url_for("main.dashboard" if "user_id" in session else "main.login"))


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = models.authenticate(get_db(), request.form.get("username"), request.form.get("password"))
        if user is None:
            flash("Wrong username or password.", "error")
        else:
            session.clear()
            session.update(user_id=user["user_id"], username=user["username"], role=user["role"])
            return redirect(url_for("main.dashboard"))
    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Logged out.", "ok")
    return redirect(url_for("main.login"))


# ---------- dashboard ----------
@bp.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    if session["role"] == "admin":
        end = date.today(); start = end - timedelta(days=29)
        return render_template("dashboard.html", kpi=reports.kpis(db, start, end), start=start, end=end,
                               low=reports.low_stock(db).head(5), exp=reports.expiring(db).head(5),
                               bills=models.recent_bills(db, limit=5))
    return render_template("dashboard.html", kpi=None, bills=models.recent_bills(db, session["user_id"], 8))


# ---------- products (admin) ----------
@bp.route("/products")
@admin_required
def products():
    db = get_db()
    q, cat, status = (request.args.get(k, "").strip() for k in ("q", "category", "status"))
    return render_template("products.html", items=models.list_products(db, q, cat, status),
                           cats=models.categories(db), q=q, cat=cat, status=status)


def _product_form(pid=None):
    db = get_db()
    existing = models.get_product(db, pid) if pid else None
    if pid and existing is None:
        flash("Product not found.", "error")
        return redirect(url_for("main.products"))
    data = dict(existing) if existing else {"reorder_level": 10}
    if request.method == "POST":
        data = request.form.to_dict()
        try:
            clean = models.validate_product(request.form)
            if pid:
                models.update_product(db, pid, clean)
                flash("Product updated.", "ok")
            else:
                models.add_product(db, clean)
                flash("Product added.", "ok")
            return redirect(url_for("main.products"))
        except ValidationError as e:
            flash(str(e), "error")
    return render_template("product_form.html", p=data, pid=pid, suppliers=models.suppliers(db))


@bp.route("/products/new", methods=["GET", "POST"])
@admin_required
def product_new():
    return _product_form()


@bp.route("/products/<int:pid>/edit", methods=["GET", "POST"])
@admin_required
def product_edit(pid):
    return _product_form(pid)


@bp.route("/products/<int:pid>/delete", methods=["POST"])
@admin_required
def product_delete(pid):
    try:
        models.delete_product(get_db(), pid)
        flash("Product deleted.", "ok")
    except ValidationError as e:
        flash(str(e), "error")
    return redirect(url_for("main.products"))


@bp.route("/products/import", methods=["POST"])
@admin_required
def product_import():
    f = request.files.get("file")
    if not f or not f.filename.lower().endswith(".csv"):
        flash("Please choose a .csv file.", "error")
        return redirect(url_for("main.products"))
    try:
        text = f.read().decode("utf-8-sig")
        added, updated, errors = models.import_products_csv(get_db(), text)
        flash(f"Import finished: {added} added, {updated} updated, {len(errors)} rows skipped.", "ok")
        for e in errors[:10]:
            flash(e, "error")
    except UnicodeDecodeError:
        flash("File must be UTF-8 text.", "error")
    except ValidationError as e:
        flash(str(e), "error")
    return redirect(url_for("main.products"))


@bp.route("/products/export.csv")
@admin_required
def product_export():
    rows = models.list_products(get_db())
    import csv
    out = io.StringIO(); w = csv.writer(out); w.writerow(models.CSV_COLUMNS)
    for r in rows:
        w.writerow([r[c] if r[c] is not None else "" for c in models.CSV_COLUMNS])
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=products.csv"})


# ---------- billing (admin + cashier) ----------
@bp.route("/billing", methods=["GET", "POST"])
@login_required
def billing():
    db = get_db()
    if request.method == "POST":
        try:
            items = list(zip(request.form.getlist("product_id"), request.form.getlist("quantity")))
            items = [(p, q) for p, q in items if p]          # ignore empty rows
            sale_id = models.create_bill(db, session["user_id"], items, request.form.get("discount", "0"))
            flash("Bill created and stock updated.", "ok")
            return redirect(url_for("main.bill_view", sale_id=sale_id))
        except ValidationError as e:
            flash(str(e), "error")
    prods = [p for p in models.list_products(db) if p["stock_qty"] > 0]
    return render_template("billing.html", products=prods)


@bp.route("/bills/<int:sale_id>")
@login_required
def bill_view(sale_id):
    sale, items = models.get_bill(get_db(), sale_id)
    if sale is None or (session["role"] != "admin" and sale["user_id"] != session["user_id"]):
        flash("Bill not found.", "error")
        return redirect(url_for("main.dashboard"))
    return render_template("bill.html", sale=sale, items=items)


@bp.route("/bills/<int:sale_id>.<fmt>")
@login_required
def bill_download(sale_id, fmt):
    sale, items = models.get_bill(get_db(), sale_id)
    if sale is None or fmt not in ("pdf", "csv") or (session["role"] != "admin" and sale["user_id"] != session["user_id"]):
        flash("Bill not found.", "error")
        return redirect(url_for("main.dashboard"))
    if fmt == "pdf":
        return Response(bill_pdf(sale, items), mimetype="application/pdf",
                        headers={"Content-Disposition": f"attachment; filename=bill_{sale_id}.pdf"})
    return Response(bill_csv(sale, items), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=bill_{sale_id}.csv"})


# ---------- reports (admin) ----------
def _range():
    end, start = date.today(), date.today() - timedelta(days=29)
    try:
        s = parse_date(request.args.get("start"), "Start date")
        e = parse_date(request.args.get("end"), "End date")
        start, end = (date.fromisoformat(s) if s else start), (date.fromisoformat(e) if e else end)
        if start > end:
            raise ValidationError("Start date must be before end date.")
    except ValidationError as err:
        flash(f"{err} Showing the last 30 days instead.", "error")
        end, start = date.today(), date.today() - timedelta(days=29)
    return start, end


@bp.route("/reports")
@admin_required
def reports_page():
    db = get_db()
    start, end = _range()
    metric = "quantity" if request.args.get("metric") == "quantity" else "revenue"
    return render_template(
        "reports.html", start=start, end=end, metric=metric, kpi=reports.kpis(db, start, end),
        charts=reports.charts(db, start, end, metric), daily=reports.daily_revenue(db, start, end),
        monthly=reports.monthly_revenue(db, start, end), top=reports.top_products(db, start, end, 10, metric),
        cats=reports.category_share(db, start, end), low=reports.low_stock(db), exp=reports.expiring(db),
        slow=reports.slow_moving(db), forecast=reports.forecast_next_7_days(db))


@bp.route("/reports/export/<name>.csv")
@admin_required
def report_export(name):
    db = get_db()
    start, end = _range()
    makers = {"daily": lambda: reports.daily_revenue(db, start, end),
              "monthly": lambda: reports.monthly_revenue(db, start, end),
              "top_products": lambda: reports.top_products(db, start, end),
              "category_share": lambda: reports.category_share(db, start, end),
              "low_stock": lambda: reports.low_stock(db),
              "expiry": lambda: reports.expiring(db),
              "slow_moving": lambda: reports.slow_moving(db),
              "forecast": lambda: reports.forecast_next_7_days(db)}
    if name not in makers:
        flash("Unknown report.", "error")
        return redirect(url_for("main.reports_page"))
    return Response(makers[name]().to_csv(index=False), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={name}.csv"})
