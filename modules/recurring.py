"""Recurring transactions management and idempotent generation for EXPENZ."""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from typing import Any

import pandas as pd
import streamlit as st

import config
from database.connection import (
    execute_insert,
    execute_query,
    fetch_all,
    fetch_one,
    format_date_param,
)
from database.queries import (
    SQL_DELETE_RECURRING,
    SQL_GET_RECURRING_RULES,
    SQL_INSERT_RECURRING,
    SQL_UPDATE_RECURRING,
)
from modules.categories import get_categories, get_category_by_id
from modules.transactions import add_transaction, format_inr


def advance_due_date(current_due: date, frequency: str) -> date:
    """Compute the next due date cleanly for Daily, Weekly, Monthly, or Yearly."""
    if frequency == "Daily":
        return current_due + timedelta(days=1)
    if frequency == "Weekly":
        return current_due + timedelta(weeks=1)
    if frequency == "Monthly":
        month = current_due.month + 1
        year = current_due.year
        if month > 12:
            month = 1
            year += 1
        day = min(current_due.day, calendar.monthrange(year, month)[1])
        return date(year, month, day)
    if frequency == "Yearly":
        year = current_due.year + 1
        day = min(current_due.day, calendar.monthrange(year, current_due.month)[1])
        return date(year, current_due.month, day)
    raise ValueError(f"Unsupported recurring frequency: {frequency}")


def get_recurring_rules(user_id: int) -> list[dict[str, Any]]:
    """Fetch all recurring rules belonging to the user."""
    return fetch_all(SQL_GET_RECURRING_RULES, {"user_id": int(user_id)})


def add_recurring_rule(
    user_id: int,
    category_id: int,
    title: str,
    amount: float,
    tx_type: str,
    payment_method: str,
    frequency: str,
    start_date: date | str,
    notes: str = "",
) -> tuple[bool, str, int | None]:
    """Create a recurring transaction rule."""
    if not title or len(title.strip()) < 2:
        return False, "Title must be at least 2 characters.", None
    if float(amount) <= 0:
        return False, "Amount must be greater than zero.", None
    if tx_type not in config.TRANSACTION_TYPES:
        return False, "Invalid transaction type.", None
    if payment_method not in config.PAYMENT_METHODS:
        return False, "Invalid payment method.", None
    if frequency not in config.RECURRING_FREQUENCIES:
        return False, "Frequency must be Daily, Weekly, Monthly, or Yearly.", None

    cat = get_category_by_id(user_id, category_id)
    if not cat or cat["category_type"] != tx_type:
        return False, "Category does not match transaction type.", None

    start_dt = (
        start_date
        if isinstance(start_date, date)
        else date.fromisoformat(str(start_date)[:10])
    )
    rec_id = execute_insert(
        SQL_INSERT_RECURRING,
        {
            "user_id": int(user_id),
            "category_id": int(category_id),
            "title": title.strip(),
            "amount": round(float(amount), 2),
            "tx_type": tx_type,
            "payment_method": payment_method,
            "frequency": frequency,
            "start_date": format_date_param(start_dt),
            "next_due_date": format_date_param(start_dt),
            "last_generated_date": None,
            "is_active": 1,
            "notes": (notes or "").strip() or None,
        },
        id_column="RECURRING_ID",
    )
    return True, f"Recurring rule '{title.strip()}' created.", rec_id


def update_recurring_rule(
    user_id: int,
    recurring_id: int,
    category_id: int,
    title: str,
    amount: float,
    tx_type: str,
    payment_method: str,
    frequency: str,
    next_due_date: date | str,
    is_active: int,
    notes: str = "",
) -> tuple[bool, str]:
    """Update an existing recurring rule."""
    if not title or len(title.strip()) < 2:
        return False, "Title must be at least 2 characters."
    if float(amount) <= 0:
        return False, "Amount must be greater than zero."
    cat = get_category_by_id(user_id, category_id)
    if not cat or cat["category_type"] != tx_type:
        return False, "Category does not match transaction type."

    affected = execute_query(
        SQL_UPDATE_RECURRING,
        {
            "recurring_id": int(recurring_id),
            "user_id": int(user_id),
            "category_id": int(category_id),
            "title": title.strip(),
            "amount": round(float(amount), 2),
            "tx_type": tx_type,
            "payment_method": payment_method,
            "frequency": frequency,
            "next_due_date": format_date_param(next_due_date),
            "is_active": 1 if is_active else 0,
            "notes": (notes or "").strip() or None,
        },
    )
    if affected == 0:
        return False, "Recurring rule not found."
    return True, "Recurring rule updated."


def delete_recurring_rule(user_id: int, recurring_id: int) -> tuple[bool, str]:
    """Delete a recurring rule belonging to the user."""
    affected = execute_query(
        SQL_DELETE_RECURRING,
        {"recurring_id": int(recurring_id), "user_id": int(user_id)},
    )
    if affected == 0:
        return False, "Recurring rule not found."
    return True, "Recurring rule deleted."


def process_due_recurring_transactions(
    user_id: int, as_of_date: date | None = None
) -> dict[str, int]:
    """Generate due recurring transactions idempotently without creating duplicates."""
    target_date = as_of_date or date.today()
    rules = get_recurring_rules(user_id)
    generated_count = 0
    skipped_duplicates = 0

    for rule in rules:
        if int(rule["is_active"]) != 1:
            continue

        due_dt = date.fromisoformat(str(rule["next_due_date"])[:10])
        last_gen = (
            date.fromisoformat(str(rule["last_generated_date"])[:10])
            if rule["last_generated_date"]
            else None
        )

        # Safety cap of 60 catch-up cycles per rule invocation
        cycles = 0
        while due_dt <= target_date and cycles < 60:
            cycles += 1
            exists = fetch_one(
                """
                SELECT TRANSACTION_ID
                FROM TRANSACTIONS
                WHERE USER_ID = :user_id
                  AND RECURRING_ID = :recurring_id
                  AND TX_DATE = :tx_date
                """,
                {
                    "user_id": int(user_id),
                    "recurring_id": int(rule["recurring_id"]),
                    "tx_date": format_date_param(due_dt),
                },
            )
            if exists:
                skipped_duplicates += 1
            else:
                ok, _, _ = add_transaction(
                    user_id=int(user_id),
                    category_id=int(rule["category_id"]),
                    amount=float(rule["amount"]),
                    tx_type=rule["tx_type"],
                    tx_date=due_dt,
                    payment_method=rule["payment_method"],
                    description=f"[Auto] {rule['title']}",
                    notes=rule["notes"] or f"Generated from {rule['frequency']} rule",
                    recurring_id=int(rule["recurring_id"]),
                )
                if ok:
                    generated_count += 1
                    last_gen = due_dt

            due_dt = advance_due_date(due_dt, rule["frequency"])

        if cycles > 0:
            execute_query(
                """
                UPDATE RECURRING_TRANSACTIONS
                SET NEXT_DUE_DATE = :next_due_date,
                    LAST_GENERATED_DATE = :last_generated_date
                WHERE RECURRING_ID = :recurring_id AND USER_ID = :user_id
                """,
                {
                    "next_due_date": format_date_param(due_dt),
                    "last_generated_date": format_date_param(last_gen),
                    "recurring_id": int(rule["recurring_id"]),
                    "user_id": int(user_id),
                },
            )

    return {"generated": generated_count, "skipped_duplicates": skipped_duplicates}


def render_recurring_page(user: dict[str, Any]) -> None:
    """Render Recurring Transactions page in Streamlit."""
    user_id = int(user["user_id"])
    st.markdown("## 🔁 Recurring Transactions")
    st.caption(
        "Automate rent, salaries, internet bills, and subscriptions with built-in duplicate prevention."
    )

    col_btn, col_info = st.columns([1, 3])
    if col_btn.button("⚡ Process Due Rules Now", type="primary"):
        res = process_due_recurring_transactions(user_id)
        st.success(
            f"Processed due rules: {res['generated']} transaction(s) generated, {res['skipped_duplicates']} duplicate(s) prevented."
        )
        st.rerun()
    col_info.info(
        "Due rules are checked automatically on login and prevented from duplicating via unique rule+date keys."
    )

    all_cats = get_categories(user_id)
    rules = get_recurring_rules(user_id)

    tab_list, tab_add, tab_manage = st.tabs(
        ["📋 Scheduled Rules", "➕ Add Recurring Rule", "✏️ Edit / Delete"]
    )

    with tab_list:
        if not rules:
            st.info("No recurring transactions configured yet.")
        else:
            df = pd.DataFrame(
                [
                    {
                        "ID": r["recurring_id"],
                        "Title": r["title"],
                        "Type": r["tx_type"],
                        "Category": f"{r['category_icon']} {r['category_name']}",
                        "Amount (₹)": format_inr(r["amount"]),
                        "Frequency": r["frequency"],
                        "Payment": r["payment_method"],
                        "Next Due": str(r["next_due_date"])[:10],
                        "Last Run": str(r["last_generated_date"])[:10]
                        if r["last_generated_date"]
                        else "Never",
                        "Status": "Active" if int(r["is_active"]) == 1 else "Paused",
                    }
                    for r in rules
                ]
            )
            st.dataframe(df, use_container_width=True, hide_index=True)

    with tab_add:
        r_type = st.radio(
            "Type", config.TRANSACTION_TYPES, horizontal=True, key="rec_add_type"
        )
        type_cats = [c for c in all_cats if c["category_type"] == r_type]
        cat_map = {
            f"{c['icon']} {c['category_name']}": int(c["category_id"])
            for c in type_cats
        }
        with st.form("add_recurring_form", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            title = c1.text_input("Title", placeholder="e.g., Monthly Rent / Salary")
            amount = c2.number_input(
                f"Amount ({config.CURRENCY_SYMBOL})",
                min_value=1.0,
                step=100.0,
                format="%.2f",
            )
            cat_label = c3.selectbox("Category", list(cat_map.keys()))

            c4, c5, c6 = st.columns(3)
            freq = c4.selectbox("Frequency", config.RECURRING_FREQUENCIES, index=2)
            method = c5.selectbox("Payment Method", config.PAYMENT_METHODS)
            start_d = c6.date_input("Start / First Due Date", value=date.today())

            notes = st.text_input("Notes (Optional)")
            if st.form_submit_button("Create Recurring Rule", type="primary"):
                ok, msg, _ = add_recurring_rule(
                    user_id=user_id,
                    category_id=cat_map[cat_label],
                    title=title,
                    amount=amount,
                    tx_type=r_type,
                    payment_method=method,
                    frequency=freq,
                    start_date=start_d,
                    notes=notes,
                )
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

    with tab_manage:
        if not rules:
            st.info("No recurring rules to edit.")
            return
        rule_map = {
            f"#{r['recurring_id']} {r['title']} ({r['frequency']} · {format_inr(r['amount'])})": r
            for r in rules
        }
        chosen = st.selectbox("Select Rule", list(rule_map.keys()))
        sel = rule_map[chosen]
        edit_cats = [c for c in all_cats if c["category_type"] == sel["tx_type"]]
        edit_cat_map = {
            f"{c['icon']} {c['category_name']}": int(c["category_id"])
            for c in edit_cats
        }
        cat_keys = list(edit_cat_map.keys())
        default_idx = next(
            (i for i, cid in enumerate(edit_cat_map.values()) if cid == int(sel["category_id"])),
            0,
        )

        with st.form(f"edit_rec_{sel['recurring_id']}"):
            c1, c2, c3 = st.columns(3)
            e_title = c1.text_input("Title", value=sel["title"])
            e_amt = c2.number_input(
                f"Amount ({config.CURRENCY_SYMBOL})",
                min_value=1.0,
                value=float(sel["amount"]),
                format="%.2f",
            )
            e_cat = c3.selectbox("Category", cat_keys, index=default_idx)

            c4, c5, c6 = st.columns(3)
            e_freq = c4.selectbox(
                "Frequency",
                config.RECURRING_FREQUENCIES,
                index=config.RECURRING_FREQUENCIES.index(sel["frequency"]),
            )
            e_method = c5.selectbox(
                "Payment Method",
                config.PAYMENT_METHODS,
                index=config.PAYMENT_METHODS.index(sel["payment_method"]),
            )
            e_due = c6.date_input(
                "Next Due Date",
                value=date.fromisoformat(str(sel["next_due_date"])[:10]),
            )
            e_active = st.checkbox("Rule Active", value=int(sel["is_active"]) == 1)
            e_notes = st.text_input("Notes", value=sel["notes"] or "")
            if st.form_submit_button("Update Rule", type="primary"):
                ok, msg = update_recurring_rule(
                    user_id=user_id,
                    recurring_id=int(sel["recurring_id"]),
                    category_id=edit_cat_map[e_cat],
                    title=e_title,
                    amount=e_amt,
                    tx_type=sel["tx_type"],
                    payment_method=e_method,
                    frequency=e_freq,
                    next_due_date=e_due,
                    is_active=1 if e_active else 0,
                    notes=e_notes,
                )
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

        st.divider()
        confirm_r = st.checkbox(
            f"Confirm deleting recurring rule '{sel['title']}'",
            key=f"confirm_del_rec_{sel['recurring_id']}",
        )
        if st.button("Delete Recurring Rule", disabled=not confirm_r):
            ok, msg = delete_recurring_rule(user_id, int(sel["recurring_id"]))
            if ok:
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)
