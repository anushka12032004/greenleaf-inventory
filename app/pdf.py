"""Bill rendering: PDF (reportlab) and CSV."""
import csv
import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A5
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def bill_pdf(sale, items):
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A5, title=f"Bill #{sale['sale_id']}")
    st = getSampleStyleSheet()
    rows = [["Item", "Qty", "Price", "Total"]] + [
        [i["name"], i["quantity"], f"{i['price']:.2f}", f"{i['line_total']:.2f}"] for i in items]
    subtotal = sum(i["line_total"] for i in items)
    rows.append(["", "", "Subtotal", f"{subtotal:.2f}"])
    rows.append(["", "", f"Discount {sale['discount_pct']:g}%", f"-{subtotal - sale['total_amount']:.2f}"])
    rows.append(["", "", "TOTAL", f"{sale['total_amount']:.2f}"])
    t = Table(rows, repeatRows=1, colWidths=[170, 35, 70, 70])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2e7d32")),
                           ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                           ("GRID", (0, 0), (-1, -4), 0.25, colors.grey),
                           ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                           ("ALIGN", (1, 0), (-1, -1), "RIGHT")]))
    doc.build([Paragraph("GreenLeaf Grocers", st["Title"]),
               Paragraph(f"Bill #{sale['sale_id']} | {sale['sale_date']} {sale['sale_time']} | Cashier: {sale['username']}", st["Normal"]),
               Spacer(1, 12), t, Spacer(1, 12), Paragraph("Thank you for shopping with us!", st["Italic"])])
    return buf.getvalue()


def bill_csv(sale, items):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["bill_id", "date", "time", "cashier", "item", "quantity", "price", "line_total"])
    for i in items:
        w.writerow([sale["sale_id"], sale["sale_date"], sale["sale_time"], sale["username"],
                    i["name"], i["quantity"], i["price"], round(i["line_total"], 2)])
    w.writerow([]); w.writerow(["discount_pct", sale["discount_pct"]]); w.writerow(["total", sale["total_amount"]])
    return out.getvalue()
