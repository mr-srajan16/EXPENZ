"""Transaction management module (CRUD, filtering, search, INR formatting) for EXPENZ."""

from __future__ import annotations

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
    SQL_DELETE_TRANSACTION,
    SQL_INSERT_TRANSACTION,
    SQL_UPDATE_TRANSACTION,
    sql_now,
)
from modules.categories import get_categories, get_category_by_id


def format_inr(amount: float | int | None, decimals: int = 2) -> str:
    """Format a numeric amount in Indian Rupees (e.g., ₹1,24,500.00)."""
    if amount is None:
        amount = 0.0
    value = float(amount)
    sign = "-" if value < 0 else ""
    abs_val = abs(value)
    formatted = f"{abs_val:.{decimals}f}"
    if "." in formatted:
        int_part, dec_part = formatted.split(".")
        dec_str = f".{dec_part}"
    else:
        int_part, dec_str = formatted, ""

    if len(int_part) <= 3:
        grouped = int_part
    else:
        last3 = int_part[-3:]
        rest = int_part[:-3]
        parts = []
        while len(rest) > 2:
            parts.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            parts.append(rest)
        grouped = ",".join(reversed(parts)) + "," + last3

    return f"{sign}{config.CURRENCY_SYMBOL}{grouped}{dec_str}"


def validate_transaction_inputs(
    user_id: int,
    amount: float,
    tx_type: str,
    category_id: int,
    tx_date: date | str,
    payment_method: str,
    description: str,
) -> tuple[bool, str]:
    """Validate transaction inputs and verify category ownership."""
    try:
        amt = float(amount)
    except (TypeError, ValueError):
        return False, "Amount must be a valid number."
    if amt <= 0:
        return False, "Amount must be greater than zero."
    if tx_type not in config.TRANSACTION_TYPES:
        return False, "Transaction type must be Expense or Income."
    if payment_method not in config.PAYMENT_METHODS:
        return False, "Invalid payment method selected."
    if not description or not description.strip():
        return False, "Please provide a transaction description."
    if len(description.strip()) > 255:
        return False, "Description cannot exceed 255 characters."

    try:
        if isinstance(tx_date, str):
            date.fromisoformat(tx_date[:10])
    except ValueError:
        return False, "Invalid transaction date format (expected YYYY-MM-DD)."

    cat = get_category_by_id(user_id, category_id)
    if not cat:
        return False, "Selected category does not exist for your account."
    if cat["category_type"] != tx_type:
        return (
            False,
            f"Category '{cat['category_name']}' is an {cat['category_type']} category and cannot be used for {tx_type}.",
        )
    return True, ""


def add_transaction(
    user_id: int,
    category_id: int,
    amount: float,
    tx_type: str,
    tx_date: date | str,
    payment_method: str,
    description: str,
    notes: str = "",
    recurring_id: int | None = None,
) -> tuple[bool, str, int | None]:
    """Insert a new transaction with validation and user isolation."""
    ok, err = validate_transaction_inputs(
        user_id, amount, tx_type, category_id, tx_date, payment_method, description
    )
    if not ok:
        return False, err, None

    tx_id = execute_insert(
        SQL_INSERT_TRANSACTION,
        {
            "user_id": int(user_id),
            "category_id": int(category_id),
            "amount": round(float(amount), 2),
            "tx_type": tx_type,
            "tx_date": format_date_param(tx_date),
            "payment_method": payment_method,
            "description": description.strip(),
            "notes": (notes or "").strip() or None,
            "recurring_id": int(recurring_id) if recurring_id else None,
        },
        id_column="TRANSACTION_ID",
    )
    return True, "Transaction added successfully.", tx_id


def update_transaction(
    user_id: int,
    transaction_id: int,
    category_id: int,
    amount: float,
    tx_type: str,
    tx_date: date | str,
    payment_method: str,
    description: str,
    notes: str = "",
) -> tuple[bool, str]:
    """Update an existing transaction owned by user_id."""
    existing = get_transaction_by_id(user_id, transaction_id)
    if not existing:
        return False, "Transaction not found."

    ok, err = validate_transaction_inputs(
        user_id, amount, tx_type, category_id, tx_date, payment_method, description
    )
    if not ok:
        return False, err

    sql = SQL_UPDATE_TRANSACTION.format(now=sql_now())
    execute_query(
        sql,
        {
            "transaction_id": int(transaction_id),
            "user_id": int(user_id),
            "category_id": int(category_id),
            "amount": round(float(amount), 2),
            "tx_type": tx_type,
            "tx_date": format_date_param(tx_date),
            "payment_method": payment_method,
            "description": description.strip(),
            "notes": (notes or "").strip() or None,
        },
    )
    return True, "Transaction updated successfully."


def delete_transaction(user_id: int, transaction_id: int) -> tuple[bool, str]:
    """Delete a transaction owned by user_id."""
    affected = execute_query(
        SQL_DELETE_TRANSACTION,
        {"transaction_id": int(transaction_id), "user_id": int(user_id)},
    )
    if affected == 0:
        return False, "Transaction not found or already deleted."
    return True, "Transaction deleted successfully."


def get_transaction_by_id(user_id: int, transaction_id: int) -> dict[str, Any] | None:
    """Fetch a single transaction belonging to the user."""
    return fetch_one(
        """
        SELECT t.TRANSACTION_ID, t.USER_ID, t.CATEGORY_ID, c.CATEGORY_NAME,
               c.ICON AS CATEGORY_ICON, c.COLOR AS CATEGORY_COLOR,
               t.AMOUNT, t.TX_TYPE, t.TX_DATE, t.PAYMENT_METHOD,
               t.DESCRIPTION, t.NOTES, t.RECURRING_ID, t.CREATED_AT
        FROM TRANSACTIONS t
        JOIN CATEGORIES c ON t.CATEGORY_ID = c.CATEGORY_ID
        WHERE t.TRANSACTION_ID = :transaction_id AND t.USER_ID = :user_id
        """,
        {"transaction_id": int(transaction_id), "user_id": int(user_id)},
    )


def get_transactions(
    user_id: int,
    start_date: date | str | None = None,
    end_date: date | str | None = None,
    category_id: int | None = None,
    payment_method: str | None = None,
    tx_type: str | None = None,
    search_query: str | None = None,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Fetch filtered transactions for a user using parameterized SQL."""
    clauses = ["t.USER_ID = :user_id"]
    params: dict[str, Any] = {"user_id": int(user_id)}

    if start_date:
        clauses.append("t.TX_DATE >= :start_date")
        params["start_date"] = format_date_param(start_date)
    if end_date:
        clauses.append("t.TX_DATE <= :end_date")
        params["end_date"] = format_date_param(end_date)
    if category_id:
        clauses.append("t.CATEGORY_ID = :category_id")
        params["category_id"] = int(category_id)
    if payment_method and payment_method != "All":
        clauses.append("t.PAYMENT_METHOD = :payment_method")
        params["payment_method"] = payment_method
    if tx_type and tx_type != "All":
        clauses.append("t.TX_TYPE = :tx_type")
        params["tx_type"] = tx_type
    if search_query and search_query.strip():
        clauses.append(
            "(LOWER(t.DESCRIPTION) LIKE :q OR LOWER(COALESCE(t.NOTES, '')) LIKE :q OR LOWER(c.CATEGORY_NAME) LIKE :q)"
        )
        params["q"] = f"%{search_query.strip().lower()}%"

    where_sql = " AND ".join(clauses)
    sql = f"""
        SELECT t.TRANSACTION_ID, t.USER_ID, t.CATEGORY_ID,
               c.CATEGORY_NAME, c.ICON AS CATEGORY_ICON, c.COLOR AS CATEGORY_COLOR,
               t.AMOUNT, t.TX_TYPE, t.TX_DATE, t.PAYMENT_METHOD,
               t.DESCRIPTION, t.NOTES, t.RECURRING_ID, t.CREATED_AT
        FROM TRANSACTIONS t
        JOIN CATEGORIES c ON t.CATEGORY_ID = c.CATEGORY_ID
        WHERE {where_sql}
        ORDER BY t.TX_DATE DESC, t.TRANSACTION_ID DESC
    """
    rows = fetch_all(sql, params)
    if limit is not None and limit > 0:
        rows = rows[:limit]
    return rows


def get_transactions_df(user_id: int, **filters: Any) -> pd.DataFrame:
    """Return filtered transactions as a Pandas DataFrame."""
    rows = get_transactions(user_id, **filters)
    if not rows:
        return pd.DataFrame(
            columns=[
                "transaction_id",
                "tx_date",
                "tx_type",
                "category_name",
                "category_icon",
                "amount",
                "payment_method",
                "description",
                "notes",
            ]
        )
    df = pd.DataFrame(rows)
    df["tx_date"] = pd.to_datetime(df["tx_date"])
    df["amount"] = df["amount"].astype(float)
    return df


def render_transactions_page(user: dict[str, Any]) -> None:
    """Render the Transaction Management page in Streamlit."""
    user_id = int(user["user_id"])
    st.markdown("## 💳 Transaction Management")
    st.caption(
        "Record expenses and income in ₹, search across history, and edit or remove entries safely."
    )

    all_categories = get_categories(user_id)
    tab_history, tab_add, tab_edit = st.tabs(
        ["📜 Transaction History", "➕ Add Transaction", "✏️ Edit / Delete"]
    )

    with tab_add:
        c_type_col, _ = st.columns([1, 2])
        add_type = c_type_col.radio(
            "Transaction Type",
            config.TRANSACTION_TYPES,
            horizontal=True,
            key="add_tx_type_selector",
        )
        type_cats = [c for c in all_categories if c["category_type"] == add_type]
        if not type_cats:
            st.warning(f"No {add_type} categories found. Please create one first.")
        else:
            with st.form("add_transaction_form", clear_on_submit=True):
                col1, col2, col3 = st.columns(3)
                amount = col1.number_input(
                    f"Amount ({config.CURRENCY_SYMBOL})",
                    min_value=1.0,
                    step=50.0,
                    format="%.2f",
                )
                cat_options = {
                    f"{c['icon']} {c['category_name']}": c["category_id"]
                    for c in type_cats
                }
                chosen_cat = col2.selectbox("Category", list(cat_options.keys()))
                tx_date = col3.date_input("Date", value=date.today())

                col4, col5 = st.columns(2)
                payment_method = col4.selectbox(
                    "Payment Method", config.PAYMENT_METHODS
                )
                description = col5.text_input(
                    "Description", placeholder="e.g., Metro recharge / Monthly groceries"
                )
                notes = st.text_area(
                    "Notes (Optional)",
                    placeholder="Additional details, receipt ref, or split info...",
                    height=80,
                )
                if st.form_submit_button("Save Transaction", type="primary"):
                    ok, msg, _ = add_transaction(
                        user_id=user_id,
                        category_id=cat_options[chosen_cat],
                        amount=amount,
                        tx_type=add_type,
                        tx_date=tx_date,
                        payment_method=payment_method,
                        description=description,
                        notes=notes,
                    )
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

    with tab_history:
        with st.expander("🔍 Search & Filters", expanded=True):
            f1, f2, f3, f4 = st.columns(4)
            search_q = f1.text_input(
                "Search", placeholder="Description, category, notes..."
            )
            f_type = f2.selectbox("Type", ["All"] + config.TRANSACTION_TYPES)
            f_method = f3.selectbox("Payment Method", ["All"] + config.PAYMENT_METHODS)
            cat_filter_map = {"All": None}
            for c in all_categories:
                cat_filter_map[f"{c['icon']} {c['category_name']} ({c['category_type']})"] = int(
                    c["category_id"]
                )
            f_cat_label = f4.selectbox("Category", list(cat_filter_map.keys()))

            d1, d2 = st.columns(2)
            default_start = date.today() - timedelta(days=365)
            start_d = d1.date_input("From Date", value=default_start, key="tx_hist_start")
            end_d = d2.date_input("To Date", value=date.today(), key="tx_hist_end")

        rows = get_transactions(
            user_id=user_id,
            start_date=start_d,
            end_date=end_d,
            category_id=cat_filter_map[f_cat_label],
            payment_method=f_method,
            tx_type=f_type,
            search_query=search_q,
        )

        if not rows:
            st.info(
                "No transactions match your filters yet. Add a transaction or adjust the date range."
            )
        else:
            total_inc = sum(r["amount"] for r in rows if r["tx_type"] == "Income")
            total_exp = sum(r["amount"] for r in rows if r["tx_type"] == "Expense")
            s1, s2, s3 = st.columns(3)
            s1.metric("Matching Records", len(rows))
            s2.metric("Filtered Income", format_inr(total_inc))
            s3.metric("Filtered Expenses", format_inr(total_exp))

            table_data = [
                {
                    "ID": r["transaction_id"],
                    "Date": str(r["tx_date"])[:10],
                    "Type": r["tx_type"],
                    "Category": f"{r['category_icon']} {r['category_name']}",
                    "Description": r["description"],
                    "Payment": r["payment_method"],
                    "Amount (₹)": format_inr(r["amount"]),
                    "Notes": r["notes"] or "",
                }
                for r in rows
            ]
            st.dataframe(
                pd.DataFrame(table_data),
                use_container_width=True,
                hide_index=True,
            )

    with tab_edit:
        recent_rows = get_transactions(user_id=user_id, limit=200)
        if not recent_rows:
            st.info("No transactions to edit or delete yet.")
            return

        tx_options = {
            f"#{r['transaction_id']} | {str(r['tx_date'])[:10]} | {r['tx_type']} | {format_inr(r['amount'])} — {r['description']}": r
            for r in recent_rows
        }
        selected_key = st.selectbox("Select Transaction", list(tx_options.keys()))
        sel = tx_options[selected_key]

        edit_type = st.radio(
            "Type",
            config.TRANSACTION_TYPES,
            index=config.TRANSACTION_TYPES.index(sel["tx_type"]),
            horizontal=True,
            key=f"edit_tx_type_{sel['transaction_id']}",
        )
        edit_cats = [c for c in all_categories if c["category_type"] == edit_type]
        edit_cat_map = {
            f"{c['icon']} {c['category_name']}": int(c["category_id"])
            for c in edit_cats
        }
        cat_labels = list(edit_cat_map.keys())
        default_cat_idx = 0
        for idx, cid in enumerate(edit_cat_map.values()):
            if cid == int(sel["category_id"]):
                default_cat_idx = idx
                break

        with st.form(f"edit_tx_form_{sel['transaction_id']}"):
            c1, c2, c3 = st.columns(3)
            new_amt = c1.number_input(
                f"Amount ({config.CURRENCY_SYMBOL})",
                min_value=1.0,
                value=float(sel["amount"]),
                step=50.0,
                format="%.2f",
            )
            new_cat = c2.selectbox("Category", cat_labels, index=default_cat_idx)
            new_date = c3.date_input(
                "Date", value=date.fromisoformat(str(sel["tx_date"])[:10])
            )

            c4, c5 = st.columns(2)
            new_method = c4.selectbox(
                "Payment Method",
                config.PAYMENT_METHODS,
                index=config.PAYMENT_METHODS.index(sel["payment_method"]),
            )
            new_desc = c5.text_input("Description", value=sel["description"])
            new_notes = st.text_area("Notes", value=sel["notes"] or "", height=80)

            if st.form_submit_button("Update Transaction", type="primary"):
                ok, msg = update_transaction(
                    user_id=user_id,
                    transaction_id=int(sel["transaction_id"]),
                    category_id=edit_cat_map[new_cat],
                    amount=new_amt,
                    tx_type=edit_type,
                    tx_date=new_date,
                    payment_method=new_method,
                    description=new_desc,
                    notes=new_notes,
                )
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

        st.divider()
        st.markdown("#### Delete Transaction")
        confirm_tx_del = st.checkbox(
            f"I confirm deleting transaction #{sel['transaction_id']} ({sel['description']})",
            key=f"confirm_del_tx_{sel['transaction_id']}",
        )
        if st.button(
            "🗑️ Delete Transaction",
            disabled=not confirm_tx_del,
            key=f"btn_del_tx_{sel['transaction_id']}",
        ):
            ok, msg = delete_transaction(user_id, int(sel["transaction_id"]))
            if ok:
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)
