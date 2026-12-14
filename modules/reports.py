"""Import (CSV/Excel) and Export (CSV, Excel, Monthly/Yearly PDF, Category Report) for EXPENZ."""

from __future__ import annotations

import calendar
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
import streamlit as st

import config
from database.connection import fetch_one, format_date_param
from modules.analytics import (
    compute_category_breakdown,
    compute_dashboard_kpis,
    compute_monthly_summary,
)
from modules.budgets import get_budget_status
from modules.categories import get_or_create_category
from modules.savings import get_savings_goals
from modules.transactions import add_transaction, format_inr, get_transactions


def _pdf_money(val: float) -> str:
    """Format INR cleanly for PDF Helvetica font (uses 'INR ' to avoid glyph issues)."""
    formatted = format_inr(val).replace(config.CURRENCY_SYMBOL, "")
    return f"INR {formatted}"


def generate_import_template_csv() -> bytes:
    """Generate a sample CSV template for transaction import."""
    sample = pd.DataFrame(
        [
            {
                "date": date.today().isoformat(),
                "type": "Expense",
                "category": "Food & Dining",
                "amount": 450.00,
                "payment_method": "UPI",
                "description": "Lunch at Campus Cafe",
                "notes": "Paid via GPay",
            },
            {
                "date": date.today().isoformat(),
                "type": "Income",
                "category": "Salary",
                "amount": 25000.00,
                "payment_method": "Net Banking",
                "description": "Monthly Internship Stipend",
                "notes": "",
            },
        ]
    )
    return sample.to_csv(index=False).encode("utf-8")


def import_transactions_from_df(
    user_id: int, df: pd.DataFrame
) -> dict[str, Any]:
    """Validate and import transactions from a Pandas DataFrame with duplicate checks."""
    if df is None or df.empty:
        return {
            "imported": 0,
            "skipped_duplicates": 0,
            "errors": ["Uploaded file is empty."],
        }

    # Normalize column names
    col_map = {str(c).strip().lower().replace(" ", "_"): c for c in df.columns}
    aliases = {
        "date": ["date", "tx_date", "transaction_date"],
        "type": ["type", "tx_type", "transaction_type"],
        "category": ["category", "category_name"],
        "amount": ["amount", "amt", "value"],
        "payment_method": ["payment_method", "payment", "method", "mode"],
        "description": ["description", "desc", "title", "narration"],
        "notes": ["notes", "note", "remarks"],
    }

    resolved: dict[str, str] = {}
    for key, opts in aliases.items():
        for opt in opts:
            if opt in col_map:
                resolved[key] = col_map[opt]
                break

    required_keys = ["date", "type", "category", "amount", "description"]
    missing = [k for k in required_keys if k not in resolved]
    if missing:
        return {
            "imported": 0,
            "skipped_duplicates": 0,
            "errors": [f"Missing required column(s): {', '.join(missing)}"],
        }

    method_lookup = {m.lower(): m for m in config.PAYMENT_METHODS}
    type_lookup = {t.lower(): t for t in config.TRANSACTION_TYPES}

    imported = 0
    skipped = 0
    errors: list[str] = []
    seen_in_file: set[tuple[str, str, float, str]] = set()

    for idx, row in df.iterrows():
        row_num = int(idx) + 2  # Excel/CSV 1-based + header
        try:
            raw_date = row[resolved["date"]]
            parsed_date = pd.to_datetime(raw_date).date()
        except Exception:
            errors.append(f"Row {row_num}: Invalid date '{row.get(resolved['date'])}'.")
            continue

        raw_type = str(row[resolved["type"]]).strip().lower()
        tx_type = type_lookup.get(raw_type)
        if not tx_type:
            errors.append(
                f"Row {row_num}: Transaction type must be Expense or Income (got '{row[resolved['type']]}')."
            )
            continue

        try:
            amount = round(float(row[resolved["amount"]]), 2)
            if pd.isna(amount) or amount <= 0:
                raise ValueError("non-positive")
        except Exception:
            errors.append(f"Row {row_num}: Amount must be a positive number.")
            continue

        cat_name = str(row[resolved["category"]]).strip()
        if not cat_name or cat_name.lower() == "nan":
            errors.append(f"Row {row_num}: Category cannot be empty.")
            continue

        desc = str(row[resolved["description"]]).strip()
        if not desc or desc.lower() == "nan":
            errors.append(f"Row {row_num}: Description cannot be empty.")
            continue

        raw_pm = (
            str(row[resolved["payment_method"]]).strip().lower()
            if "payment_method" in resolved
            else "other"
        )
        payment_method = method_lookup.get(raw_pm, "Other")

        notes = ""
        if "notes" in resolved:
            raw_n = row[resolved["notes"]]
            if pd.notna(raw_n):
                notes = str(raw_n).strip()

        # Duplicate check inside file
        sig = (parsed_date.isoformat(), tx_type, amount, desc.lower())
        if sig in seen_in_file:
            skipped += 1
            continue

        # Duplicate check in database for this user
        existing = fetch_one(
            """
            SELECT TRANSACTION_ID FROM TRANSACTIONS
            WHERE USER_ID = :user_id
              AND TX_DATE = :tx_date
              AND TX_TYPE = :tx_type
              AND AMOUNT = :amount
              AND LOWER(DESCRIPTION) = LOWER(:description)
            """,
            {
                "user_id": int(user_id),
                "tx_date": format_date_param(parsed_date),
                "tx_type": tx_type,
                "amount": amount,
                "description": desc,
            },
        )
        if existing:
            skipped += 1
            seen_in_file.add(sig)
            continue

        cat = get_or_create_category(user_id, cat_name, tx_type)
        ok, msg, _ = add_transaction(
            user_id=user_id,
            category_id=int(cat["category_id"]),
            amount=amount,
            tx_type=tx_type,
            tx_date=parsed_date,
            payment_method=payment_method,
            description=desc,
            notes=notes,
        )
        if ok:
            imported += 1
            seen_in_file.add(sig)
        else:
            errors.append(f"Row {row_num}: {msg}")

    return {
        "imported": imported,
        "skipped_duplicates": skipped,
        "errors": errors,
    }


def export_transactions_csv(
    user_id: int, start_date: date | None = None, end_date: date | None = None
) -> bytes:
    """Export user transactions as UTF-8 CSV bytes."""
    rows = get_transactions(user_id, start_date=start_date, end_date=end_date)
    df = pd.DataFrame(
        [
            {
                "Transaction ID": r["transaction_id"],
                "Date": str(r["tx_date"])[:10],
                "Type": r["tx_type"],
                "Category": r["category_name"],
                "Amount (INR)": float(r["amount"]),
                "Payment Method": r["payment_method"],
                "Description": r["description"],
                "Notes": r["notes"] or "",
            }
            for r in rows
        ]
    )
    return df.to_csv(index=False).encode("utf-8")


def export_transactions_excel(
    user_id: int,
    start_date: date | None = None,
    end_date: date | None = None,
    save_path: Path | None = None,
) -> bytes:
    """Export styled Excel workbook with Transactions and Category Summary sheets."""
    rows = get_transactions(user_id, start_date=start_date, end_date=end_date)
    cat_df = compute_category_breakdown(user_id, start_date=start_date, end_date=end_date)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Transactions"

    headers = [
        "Transaction ID",
        "Date",
        "Type",
        "Category",
        "Amount (INR)",
        "Payment Method",
        "Description",
        "Notes",
    ]
    ws.append(headers)

    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for r in rows:
        ws.append(
            [
                int(r["transaction_id"]),
                str(r["tx_date"])[:10],
                r["tx_type"],
                r["category_name"],
                float(r["amount"]),
                r["payment_method"],
                r["description"],
                r["notes"] or "",
            ]
        )

    for row_cells in ws.iter_rows(min_row=2, min_col=5, max_col=5):
        for cell in row_cells:
            cell.number_format = "₹#,##0.00"

    for col in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 42)

    # Category Summary Sheet
    ws_cat = wb.create_sheet("Category Spending")
    ws_cat.append(["Category", "Transactions", "Total Spent (INR)", "Share (%)"])
    for cell in ws_cat[1]:
        cell.fill = PatternFill(start_color="7C3AED", end_color="7C3AED", fill_type="solid")
        cell.font = header_font

    for _, crow in cat_df.iterrows():
        ws_cat.append(
            [
                crow["category_name"],
                int(crow["tx_count"]),
                float(crow["total_spent"]),
                float(crow["share_pct"]),
            ]
        )
    for row_cells in ws_cat.iter_rows(min_row=2, min_col=3, max_col=3):
        for cell in row_cells:
            cell.number_format = "₹#,##0.00"

    buf = BytesIO()
    wb.save(buf)
    data = buf.getvalue()
    if save_path is not None:
        save_path.write_bytes(data)
    return data


def export_category_report_csv(
    user_id: int, start_date: date | None = None, end_date: date | None = None
) -> bytes:
    """Export category-wise expense breakdown as CSV bytes."""
    cat_df = compute_category_breakdown(user_id, start_date=start_date, end_date=end_date)
    out = cat_df[["category_name", "tx_count", "total_spent", "share_pct"]].rename(
        columns={
            "category_name": "Category",
            "tx_count": "Transaction Count",
            "total_spent": "Total Spent (INR)",
            "share_pct": "Share (%)",
        }
    )
    return out.to_csv(index=False).encode("utf-8")


def _build_pdf_table(data: list[list[Any]], header_bg: str = "#1E3A8A") -> Table:
    tbl = Table(data, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_bg)),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 9),
                ("FONTSIZE", (0, 1), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return tbl


def generate_monthly_pdf_report(
    user: dict[str, Any], month: int, year: int
) -> bytes:
    """Generate a professional Monthly Financial Report PDF using ReportLab."""
    user_id = int(user["user_id"])
    start_d = date(year, month, 1)
    end_d = date(year, month, calendar.monthrange(year, month)[1])

    kpis = compute_dashboard_kpis(user_id, month, year)
    cat_df = compute_category_breakdown(user_id, start_d, end_d)
    budgets = get_budget_status(user_id, month, year)
    txs = get_transactions(user_id, start_date=start_d, end_date=end_d)

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ExpenzTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#1E3A8A"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "ExpenzSub",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#475569"),
        spaceAfter=12,
    )
    sec_style = ParagraphStyle(
        "ExpenzSec",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#7C3AED"),
        spaceBefore=10,
        spaceAfter=6,
    )

    elements: list[Any] = [
        Paragraph(
            f"EXPENZ — Monthly Financial Report ({calendar.month_name[month]} {year})",
            title_style,
        ),
        Paragraph(
            f"Account: {user['full_name']} (@{user['username']}) | Generated on {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            sub_style,
        ),
    ]

    # KPI Summary
    elements.append(Paragraph("1. Monthly Financial Summary", sec_style))
    kpi_rows = [
        ["Metric", "Value", "Metric", "Value"],
        [
            "Month Income",
            _pdf_money(kpis["month_income"]),
            "Month Expenses",
            _pdf_money(kpis["month_expenses"]),
        ],
        [
            "Net Monthly Savings",
            _pdf_money(kpis["month_income"] - kpis["month_expenses"]),
            "Savings Rate",
            f"{kpis['savings_rate']:.1f}%",
        ],
        [
            "Monthly Budget",
            _pdf_money(kpis["monthly_budget"]),
            "Remaining Budget",
            _pdf_money(kpis["remaining_budget"]),
        ],
    ]
    elements.append(_build_pdf_table(kpi_rows))

    # Category Breakdown
    elements.append(Paragraph("2. Category-Wise Expense Breakdown", sec_style))
    if cat_df.empty:
        elements.append(Paragraph("No expenses recorded in this month.", styles["Normal"]))
    else:
        cat_rows = [["Category", "Transactions", "Amount", "Share (%)"]]
        for _, r in cat_df.iterrows():
            cat_rows.append(
                [
                    r["category_name"],
                    str(int(r["tx_count"])),
                    _pdf_money(float(r["total_spent"])),
                    f"{float(r['share_pct']):.1f}%",
                ]
            )
        elements.append(_build_pdf_table(cat_rows, "#7C3AED"))

    # Budgets
    elements.append(Paragraph("3. Budget Utilization", sec_style))
    if not budgets:
        elements.append(Paragraph("No budgets configured for this month.", styles["Normal"]))
    else:
        b_rows = [["Scope", "Budget Limit", "Actual Spent", "Utilization"]]
        for b in budgets:
            b_rows.append(
                [
                    b["category_name"],
                    _pdf_money(b["budget_amount"]),
                    _pdf_money(b["actual_spent"]),
                    f"{b['utilization_pct']:.1f}%",
                ]
            )
        elements.append(_build_pdf_table(b_rows, "#0F172A"))

    # Transactions
    elements.append(Paragraph(f"4. Transactions ({len(txs)} records)", sec_style))
    if not txs:
        elements.append(Paragraph("No transactions found.", styles["Normal"]))
    else:
        tx_rows = [["Date", "Type", "Category", "Method", "Description", "Amount"]]
        for t in txs[:45]:
            tx_rows.append(
                [
                    str(t["tx_date"])[:10],
                    t["tx_type"],
                    t["category_name"],
                    t["payment_method"],
                    str(t["description"])[:32],
                    _pdf_money(float(t["amount"])),
                ]
            )
        elements.append(_build_pdf_table(tx_rows))

    doc.build(elements)
    return buf.getvalue()


def generate_yearly_pdf_report(user: dict[str, Any], year: int) -> bytes:
    """Generate a professional Yearly Financial Report PDF using ReportLab."""
    user_id = int(user["user_id"])
    start_d = date(year, 1, 1)
    end_d = date(year, 12, 31)

    monthly_df = compute_monthly_summary(user_id, start_d, end_d)
    cat_df = compute_category_breakdown(user_id, start_d, end_d)
    goals = get_savings_goals(user_id)

    total_inc = float(monthly_df["income"].sum()) if not monthly_df.empty else 0.0
    total_exp = float(monthly_df["expense"].sum()) if not monthly_df.empty else 0.0
    net_sav = total_inc - total_exp
    sr = (net_sav / total_inc) * 100.0 if total_inc > 0 else 0.0

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ExpenzYTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#1E3A8A"),
        spaceAfter=4,
    )
    sec_style = ParagraphStyle(
        "ExpenzYSec",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#7C3AED"),
        spaceBefore=10,
        spaceAfter=6,
    )

    elements: list[Any] = [
        Paragraph(f"EXPENZ — Annual Financial Report ({year})", title_style),
        Paragraph(
            f"Account: {user['full_name']} (@{user['username']}) | Generated on {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            styles["Normal"],
        ),
        Spacer(1, 8),
        Paragraph("1. Annual Financial Overview", sec_style),
        _build_pdf_table(
            [
                ["Annual Metric", "Value"],
                ["Total Annual Income", _pdf_money(total_inc)],
                ["Total Annual Expenses", _pdf_money(total_exp)],
                ["Net Annual Savings", _pdf_money(net_sav)],
                ["Annual Savings Rate", f"{sr:.1f}%"],
            ]
        ),
        Paragraph("2. Month-by-Month Breakdown", sec_style),
    ]

    if monthly_df.empty:
        elements.append(Paragraph("No transactions recorded for this year.", styles["Normal"]))
    else:
        m_rows = [["Month", "Income", "Expense", "Net Savings", "Savings Rate"]]
        for _, r in monthly_df.iterrows():
            m_rows.append(
                [
                    r["year_month"],
                    _pdf_money(float(r["income"])),
                    _pdf_money(float(r["expense"])),
                    _pdf_money(float(r["savings"])),
                    f"{float(r['savings_rate']):.1f}%",
                ]
            )
        elements.append(_build_pdf_table(m_rows, "#7C3AED"))

    elements.append(Paragraph("3. Top Expense Categories", sec_style))
    if cat_df.empty:
        elements.append(Paragraph("No expense categories recorded.", styles["Normal"]))
    else:
        c_rows = [["Category", "Transactions", "Total Spent", "Share (%)"]]
        for _, r in cat_df.iterrows():
            c_rows.append(
                [
                    r["category_name"],
                    str(int(r["tx_count"])),
                    _pdf_money(float(r["total_spent"])),
                    f"{float(r['share_pct']):.1f}%",
                ]
            )
        elements.append(_build_pdf_table(c_rows, "#0F172A"))

    elements.append(Paragraph("4. Savings Goals Snapshot", sec_style))
    if not goals:
        elements.append(Paragraph("No savings goals configured.", styles["Normal"]))
    else:
        g_rows = [["Goal", "Target", "Saved", "Completion", "Status"]]
        for g in goals:
            g_rows.append(
                [
                    g["goal_name"],
                    _pdf_money(g["target_amount"]),
                    _pdf_money(g["saved_amount"]),
                    f"{g['completion_pct']:.1f}%",
                    g["status"],
                ]
            )
        elements.append(_build_pdf_table(g_rows, "#10B981"))

    doc.build(elements)
    return buf.getvalue()


def render_reports_page(user: dict[str, Any]) -> None:
    """Render Import & Export Hub in Streamlit."""
    user_id = int(user["user_id"])
    st.markdown("## 📤 Import & Export Center")
    st.caption(
        "Bulk import CSV/Excel statements with duplicate detection, or download formatted Excel, CSV, and PDF financial reports."
    )

    tab_export, tab_import = st.tabs(
        ["📥 Export Reports (CSV / Excel / PDF)", "📤 Import Statements (CSV / Excel)"]
    )

    with tab_export:
        pdf1_file = config.EXPORTS_DIR / "Srajan_Gupta_EXPENZ_Dataset_Proof_and_Metadata_Report.pdf"
        pdf2_file = config.EXPORTS_DIR / "Srajan_Gupta_EXPENZ_Academic_Project_Report.pdf"
        if pdf1_file.exists() or pdf2_file.exists():
            st.markdown("### 🎓 Academic Submission PDFs (Srajan Gupta)")
            s1, s2 = st.columns(2)
            if pdf1_file.exists():
                s1.download_button(
                    "⬇️ Download Dataset Proof PDF (2 Pages)",
                    data=pdf1_file.read_bytes(),
                    file_name=pdf1_file.name,
                    mime="application/pdf",
                    type="primary",
                    use_container_width=True,
                )
            if pdf2_file.exists():
                s2.download_button(
                    "⬇️ Download Academic Project Report PDF (7 Pages)",
                    data=pdf2_file.read_bytes(),
                    file_name=pdf2_file.name,
                    mime="application/pdf",
                    type="primary",
                    use_container_width=True,
                )
            st.divider()

        today = date.today()
        c1, c2 = st.columns(2)
        exp_start = c1.date_input(
            "Export From Date", value=date(today.year, 1, 1), key="exp_start"
        )
        exp_end = c2.date_input("Export To Date", value=today, key="exp_end")

        st.markdown("### 📑 Transaction & Category Datasets")
        d1, d2, d3 = st.columns(3)
        d1.download_button(
            "⬇️ Download Transactions CSV",
            data=export_transactions_csv(user_id, exp_start, exp_end),
            file_name=f"expenz_transactions_{today.isoformat()}.csv",
            mime="text/csv",
            use_container_width=True,
        )
        d2.download_button(
            "⬇️ Download Styled Excel (.xlsx)",
            data=export_transactions_excel(user_id, exp_start, exp_end),
            file_name=f"expenz_report_{today.isoformat()}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
        d3.download_button(
            "⬇️ Category Spending CSV",
            data=export_category_report_csv(user_id, exp_start, exp_end),
            file_name=f"expenz_category_spending_{today.isoformat()}.csv",
            mime="text/csv",
            use_container_width=True,
        )

        st.divider()
        st.markdown("### 📄 Formal PDF Financial Reports")
        p1, p2 = st.columns(2)
        with p1:
            st.markdown("#### Monthly PDF Report")
            pm = st.selectbox(
                "Report Month",
                list(range(1, 13)),
                index=today.month - 1,
                format_func=lambda m: calendar.month_name[m],
                key="pdf_month",
            )
            py = st.number_input(
                "Report Year", min_value=2020, max_value=2050, value=today.year, key="pdf_m_year"
            )
            st.download_button(
                "📄 Download Monthly Report PDF",
                data=generate_monthly_pdf_report(user, pm, py),
                file_name=f"expenz_monthly_{py}_{pm:02d}.pdf",
                mime="application/pdf",
                type="primary",
                use_container_width=True,
            )

        with p2:
            st.markdown("#### Yearly PDF Report")
            yy = st.number_input(
                "Annual Report Year",
                min_value=2020,
                max_value=2050,
                value=today.year,
                key="pdf_y_year",
            )
            st.download_button(
                "📘 Download Yearly Report PDF",
                data=generate_yearly_pdf_report(user, yy),
                file_name=f"expenz_yearly_{yy}.pdf",
                mime="application/pdf",
                type="primary",
                use_container_width=True,
            )

    with tab_import:
        st.markdown("#### Step 1: Download Sample Template (Optional)")
        st.download_button(
            "⬇️ Download CSV Import Template",
            data=generate_import_template_csv(),
            file_name="expenz_import_template.csv",
            mime="text/csv",
        )
        st.markdown("#### Step 2: Upload CSV or Excel File")
        st.caption(
            "Required columns: `date`, `type` (Expense/Income), `category`, `amount`, `description`. Optional: `payment_method`, `notes`."
        )
        uploaded = st.file_uploader(
            "Choose CSV or XLSX file", type=["csv", "xlsx", "xls"]
        )
        if uploaded is not None:
            try:
                if uploaded.name.lower().endswith(".csv"):
                    up_df = pd.read_csv(uploaded)
                else:
                    up_df = pd.read_excel(uploaded)
                st.dataframe(up_df.head(10), use_container_width=True)
                if st.button("🚀 Validate & Import Transactions", type="primary"):
                    res = import_transactions_from_df(user_id, up_df)
                    st.success(
                        f"Imported: {res['imported']} | Skipped Duplicates: {res['skipped_duplicates']}"
                    )
                    if res["errors"]:
                        with st.expander(
                            f"⚠️ Validation Warnings ({len(res['errors'])})", expanded=True
                        ):
                            for err in res["errors"]:
                                st.warning(err)
            except Exception as exc:
                st.error(f"Could not parse uploaded file: {exc}")
