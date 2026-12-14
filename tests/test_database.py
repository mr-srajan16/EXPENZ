"""Database connectivity, schema constraints, and Power BI views tests."""

from __future__ import annotations

import sqlite3

import config
from database.connection import (
    fetch_all,
    get_configured_backend,
    get_sqlite_path,
    test_connection as check_db_connection,
)
from modules.authentication import register_user
from modules.categories import get_categories
from modules.transactions import add_transaction
from powerbi.export_datasets import export_powerbi_csvs, fetch_powerbi_datasets


def test_oracle_remains_primary_configured_backend():
    """Verify Oracle SQL is never silently replaced in default configuration."""
    assert config.DB_BACKEND == "oracle"
    assert get_configured_backend() == "oracle"


def test_sqlite_dev_adapter_connectivity():
    ok, msg = check_db_connection("sqlite")
    assert ok is True
    assert "SQLite" in msg


def test_schema_tables_and_views_exist():
    tables = fetch_all(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    )
    table_names = {r["name"] for r in tables}
    assert {
        "USERS",
        "CATEGORIES",
        "TRANSACTIONS",
        "BUDGETS",
        "SAVINGS_GOALS",
        "RECURRING_TRANSACTIONS",
    }.issubset(table_names)

    views = fetch_all("SELECT name FROM sqlite_master WHERE type='view' ORDER BY name")
    view_names = {r["name"] for r in views}
    assert {
        "VW_TRANSACTIONS_DETAIL",
        "VW_MONTHLY_SUMMARY",
        "VW_CATEGORY_EXPENSES",
        "VW_BUDGET_UTILIZATION",
        "VW_SAVINGS_GOALS_PROGRESS",
    }.issubset(view_names)


def test_foreign_key_and_check_constraints():
    conn = sqlite3.connect(str(get_sqlite_path()))
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        try:
            conn.execute(
                """
                INSERT INTO TRANSACTIONS (USER_ID, CATEGORY_ID, AMOUNT, TX_TYPE, TX_DATE, PAYMENT_METHOD, DESCRIPTION)
                VALUES (9999, 9999, 100.0, 'Expense', '2026-12-01', 'UPI', 'Invalid FK')
                """
            )
            assert False, "Expected ForeignKey IntegrityError"
        except sqlite3.IntegrityError:
            pass
    finally:
        conn.close()


def test_powerbi_views_return_real_user_data(tmp_path):
    ok, _, user = register_user(
        "pbi_user", "PowerBI Tester", "pbi@example.com", "StrongPass@123"
    )
    assert ok and user
    uid = int(user["user_id"])
    cats = get_categories(uid, "Expense")
    add_transaction(
        uid, int(cats[0]["category_id"]), 1250.0, "Expense", "2026-12-05", "UPI", "Lunch"
    )

    datasets = fetch_powerbi_datasets(uid)
    assert len(datasets["transactions_dataset"]) == 1
    assert len(datasets["monthly_income_expense_dataset"]) == 1
    assert len(datasets["category_expense_dataset"]) == 1

    written = export_powerbi_csvs(uid, output_dir=tmp_path / "pbi_out")
    assert len(written) == 5
    for p in written.values():
        assert p.exists()
