"""Analytics, insights, CSV/Excel import with duplicate check, and PDF/Excel export tests."""

from __future__ import annotations

from datetime import date
from io import BytesIO

import openpyxl
import pandas as pd

from modules.analytics import (
    compute_advanced_metrics,
    compute_dashboard_kpis,
    compute_monthly_summary,
    compute_weekday_vs_weekend,
)
from modules.authentication import register_user
from modules.categories import get_categories
from modules.demo import ensure_demo_user
from modules.insights import generate_financial_insights
from modules.reports import (
    export_category_report_csv,
    export_transactions_csv,
    export_transactions_excel,
    generate_monthly_pdf_report,
    generate_yearly_pdf_report,
    import_transactions_from_df,
)
from modules.transactions import add_transaction, get_transactions


def test_analytics_insights_and_exports_on_demo_dataset():
    user = ensure_demo_user()
    uid = int(user["user_id"])
    today = date.today()

    kpis = compute_dashboard_kpis(uid, today.month, today.year)
    assert kpis["total_income"] > 0
    assert kpis["total_expenses"] > 0
    assert kpis["monthly_budget"] == 45000.0
    assert kpis["total_balance"] == kpis["total_income"] - kpis["total_expenses"]

    monthly = compute_monthly_summary(uid)
    assert len(monthly) >= 4

    ww = compute_weekday_vs_weekend(uid)
    assert set(ww["period_type"]) == {"Weekday", "Weekend"}

    adv = compute_advanced_metrics(uid)
    assert 0 <= adv["financial_health_score"] <= 100

    insights = generate_financial_insights(uid, today.month, today.year)
    assert len(insights) >= 2

    csv_bytes = export_transactions_csv(uid)
    assert b"Transaction ID" in csv_bytes

    cat_csv_bytes = export_category_report_csv(uid)
    assert b"Category" in cat_csv_bytes

    xlsx_bytes = export_transactions_excel(uid)
    wb = openpyxl.load_workbook(BytesIO(xlsx_bytes))
    assert "Transactions" in wb.sheetnames
    assert "Category Spending" in wb.sheetnames

    m_pdf = generate_monthly_pdf_report(user, today.month, today.year)
    assert m_pdf.startswith(b"%PDF")

    y_pdf = generate_yearly_pdf_report(user, today.year)
    assert y_pdf.startswith(b"%PDF")


def test_import_csv_excel_validation_and_duplicate_check():
    _, _, user = register_user("imp_user", "Import User", "imp@example.com", "Pass@1234")
    uid = int(user["user_id"])
    cats = get_categories(uid, "Expense")

    add_transaction(
        uid, int(cats[0]["category_id"]), 500.0, "Expense", "2026-12-01", "UPI", "Existing Coffee"
    )

    df = pd.DataFrame(
        [
            {
                "date": "2026-12-01",
                "type": "Expense",
                "category": cats[0]["category_name"],
                "amount": 500.0,
                "payment_method": "UPI",
                "description": "Existing Coffee",  # duplicate of DB
            },
            {
                "date": "2026-12-02",
                "type": "Expense",
                "category": "Groceries",
                "amount": 1200.0,
                "payment_method": "UPI",
                "description": "DMart Basket",
            },
            {
                "date": "2026-12-02",
                "type": "Expense",
                "category": "Groceries",
                "amount": 1200.0,
                "payment_method": "UPI",
                "description": "DMart Basket",  # duplicate inside same file
            },
            {
                "date": "invalid-date",
                "type": "Expense",
                "category": "Groceries",
                "amount": -50.0,
                "payment_method": "Cash",
                "description": "Bad Row",
            },
        ]
    )

    res = import_transactions_from_df(uid, df)
    assert res["imported"] == 1
    assert res["skipped_duplicates"] == 2
    assert len(res["errors"]) == 1
    assert len(get_transactions(uid)) == 2
