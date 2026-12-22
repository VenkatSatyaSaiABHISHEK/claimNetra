import io
import pandas as pd
from sqlalchemy.orm import Session
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from app.models.models import Claim, Employee

def generate_claims_csv(db: Session, report_type: str = "monthly") -> bytes:
    claims = db.query(Claim).all()
    emp_map = {e.id: e for e in db.query(Employee).all()}
    rows = []
    for c in claims:
        emp = emp_map.get(c.employee_id)
        rows.append({
            "Claim Number": c.claim_number,
            "Employee ID": c.employee_id,
            "Employee Name": emp.name if emp else c.employee_id,
            "Department": emp.department if emp else "",
            "Submission Date": str(c.submission_date),
            "Status": c.status,
            "Total Claimed (INR)": c.total_claimed,
            "Total Allowed (INR)": c.total_allowed,
            "Business Purpose": c.business_purpose or "",
        })
    df = pd.DataFrame(rows)
    if report_type == "department" and not df.empty:
        df = df.groupby("Department", as_index=False)[["Total Claimed (INR)", "Total Allowed (INR)"]].sum()
    elif report_type == "employee" and not df.empty:
        df = df.groupby(["Employee ID", "Employee Name", "Department"], as_index=False)[["Total Claimed (INR)", "Total Allowed (INR)"]].sum()

    buf = io.BytesIO()
    df.to_csv(buf, index=False)
    return buf.getvalue()

def generate_claims_pdf(db: Session, title: str = "ClaimNetra Monthly Expense Audit Report") -> bytes:
    claims = db.query(Claim).all()
    emp_map = {e.id: e for e in db.query(Employee).all()}

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    width, height = letter
    y = height - 50

    c.setFont("Helvetica-Bold", 14)
    c.drawString(40, y, title)
    y -= 18
    c.setFont("Helvetica", 10)
    c.drawString(40, y, "Meridian Services Pvt Ltd | GSTIN: 36AAAAA0000A1Z5 | Currency: INR")
    y -= 24

    total_claimed = sum(cl.total_claimed for cl in claims)
    total_allowed = sum(cl.total_allowed for cl in claims)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(40, y, f"Total Claims: {len(claims)}   |   Total Claimed: INR {total_claimed:,.2f}   |   Total Allowed: INR {total_allowed:,.2f}")
    y -= 22

    c.setFont("Helvetica-Bold", 9)
    c.drawString(40, y, "Claim #")
    c.drawString(130, y, "Employee")
    c.drawString(240, y, "Date")
    c.drawString(310, y, "Status")
    c.drawString(430, y, "Claimed")
    c.drawString(500, y, "Allowed")
    y -= 14
    c.setFont("Helvetica", 9)

    for cl in claims:
        if y < 60:
            c.showPage()
            y = height - 50
            c.setFont("Helvetica", 9)
        emp = emp_map.get(cl.employee_id)
        c.drawString(40, y, cl.claim_number)
        c.drawString(130, y, (emp.name if emp else cl.employee_id)[:18])
        c.drawString(240, y, str(cl.submission_date))
        c.drawString(310, y, cl.status[:20])
        c.drawString(430, y, f"{cl.total_claimed:,.2f}")
        c.drawString(500, y, f"{cl.total_allowed:,.2f}")
        y -= 14

    c.save()
    return buf.getvalue()
