"""Budget management, utilization calculations, and alert engine for EXPENZ."""

from __future__ import annotations

import calendar
from datetime import date
from typing import Any

import streamlit as st

import config
from database.connection import execute_insert, execute_query, fetch_all, fetch_one
from database.queries import (
    SQL_DELETE_BUDGET,
    SQL_GET_BUDGETS_FOR_PERIOD,
    SQL_INSERT_BUDGET,
    SQL_UPDATE_BUDGET,
    sql_month,
    sql_now,
    sql_year,
)
from modules.categories import get_categories, get_category_by_id
from modules.transactions import format_inr


def classify_budget_alert(utilization_pct: float) -> dict[str, str] | None:
    """Return alert metadata based on utilization percentage thresholds (50/75/90/100%)."""
    for threshold, level, label, severity in config.BUDGET_ALERT_THRESHOLDS:
        if utilization_pct >= threshold:
            return {
                "level": level,
                "label": label,
                "severity": severity,
                "threshold": str(int(threshold)),
            }
    return None


def upsert_budget(
    user_id: int,
    budget_month: int,
    budget_year: int,
    budget_amount: float,
    category_id: int | None = None,
) -> tuple[bool, str, int | None]:
    """Create or update a monthly overall or category-wise budget."""
    if not (1 <= int(budget_month) <= 12):
        return False, "Budget month must be between 1 and 12.", None
    if not (2000 <= int(budget_year) <= 2100):
        return False, "Budget year must be between 2000 and 2100.", None
    try:
        amt = float(budget_amount)
    except (TypeError, ValueError):
        return False, "Budget amount must be numeric.", None
    if amt <= 0:
        return False, "Budget amount must be greater than zero.", None

    if category_id is not None:
        cat = get_category_by_id(user_id, category_id)
        if not cat or cat["category_type"] != "Expense":
            return False, "Budget category must be a valid Expense category.", None

        existing = fetch_one(
            """
            SELECT BUDGET_ID FROM BUDGETS
            WHERE USER_ID = :user_id
              AND CATEGORY_ID = :category_id
              AND BUDGET_MONTH = :budget_month
              AND BUDGET_YEAR = :budget_year
            """,
            {
                "user_id": int(user_id),
                "category_id": int(category_id),
                "budget_month": int(budget_month),
                "budget_year": int(budget_year),
            },
        )
    else:
        existing = fetch_one(
            """
            SELECT BUDGET_ID FROM BUDGETS
            WHERE USER_ID = :user_id
              AND CATEGORY_ID IS NULL
              AND BUDGET_MONTH = :budget_month
              AND BUDGET_YEAR = :budget_year
            """,
            {
                "user_id": int(user_id),
                "budget_month": int(budget_month),
                "budget_year": int(budget_year),
            },
        )

    if existing:
        sql = SQL_UPDATE_BUDGET.format(now=sql_now())
        execute_query(
            sql,
            {
                "budget_id": int(existing["budget_id"]),
                "user_id": int(user_id),
                "budget_amount": round(amt, 2),
            },
        )
        return True, "Budget updated successfully.", int(existing["budget_id"])

    budget_id = execute_insert(
        SQL_INSERT_BUDGET,
        {
            "user_id": int(user_id),
            "category_id": int(category_id) if category_id is not None else None,
            "budget_month": int(budget_month),
            "budget_year": int(budget_year),
            "budget_amount": round(amt, 2),
        },
        id_column="BUDGET_ID",
    )
    return True, "Budget saved successfully.", budget_id


def update_budget_amount(
    user_id: int, budget_id: int, budget_amount: float
) -> tuple[bool, str]:
    """Update the amount of an existing budget."""
    if float(budget_amount) <= 0:
        return False, "Budget amount must be greater than zero."
    sql = SQL_UPDATE_BUDGET.format(now=sql_now())
    affected = execute_query(
        sql,
        {
            "budget_id": int(budget_id),
            "user_id": int(user_id),
            "budget_amount": round(float(budget_amount), 2),
        },
    )
    if affected == 0:
        return False, "Budget not found."
    return True, "Budget updated."


def delete_budget(user_id: int, budget_id: int) -> tuple[bool, str]:
    """Delete a budget belonging to the user."""
    affected = execute_query(
        SQL_DELETE_BUDGET,
        {"budget_id": int(budget_id), "user_id": int(user_id)},
    )
    if affected == 0:
        return False, "Budget not found."
    return True, "Budget deleted."


def get_budget_status(
    user_id: int, month: int | None = None, year: int | None = None
) -> list[dict[str, Any]]:
    """Return budgets for the month/year enriched with actual spent, remaining, %, and alert."""
    today = date.today()
    m = int(month or today.month)
    y = int(year or today.year)

    budgets = fetch_all(
        SQL_GET_BUDGETS_FOR_PERIOD,
        {"user_id": int(user_id), "budget_month": m, "budget_year": y},
    )
    if not budgets:
        return []

    spent_rows = fetch_all(
        f"""
        SELECT CATEGORY_ID, SUM(AMOUNT) AS SPENT
        FROM TRANSACTIONS
        WHERE USER_ID = :user_id
          AND TX_TYPE = 'Expense'
          AND {sql_month('TX_DATE')} = :m
          AND {sql_year('TX_DATE')} = :y
        GROUP BY CATEGORY_ID
        """,
        {"user_id": int(user_id), "m": m, "y": y},
    )
    spent_by_cat = {int(r["category_id"]): float(r["spent"]) for r in spent_rows}
    total_month_spent = sum(spent_by_cat.values())

    enriched: list[dict[str, Any]] = []
    for b in budgets:
        cat_id = b["category_id"]
        actual = (
            total_month_spent
            if cat_id is None
            else spent_by_cat.get(int(cat_id), 0.0)
        )
        limit_amt = float(b["budget_amount"])
        remaining = limit_amt - actual
        pct = round((actual / limit_amt) * 100.0, 2) if limit_amt > 0 else 0.0
        alert = classify_budget_alert(pct)
        enriched.append(
            {
                **b,
                "budget_amount": limit_amt,
                "actual_spent": round(actual, 2),
                "remaining_amount": round(remaining, 2),
                "utilization_pct": pct,
                "alert": alert,
            }
        )
    return enriched


def get_budget_alerts(
    user_id: int, month: int | None = None, year: int | None = None
) -> list[dict[str, Any]]:
    """Return active budget alerts (>= 50% consumed) ordered by severity."""
    statuses = get_budget_status(user_id, month, year)
    alerts = []
    for s in statuses:
        if s["alert"] is None:
            continue
        scope = s["category_name"]
        pct = s["utilization_pct"]
        lvl = s["alert"]["level"]
        if lvl == "exceeded":
            msg = f"Budget Exceeded: {scope} is at {pct:.1f}% ({format_inr(s['actual_spent'])} / {format_inr(s['budget_amount'])})."
        elif lvl == "critical":
            msg = f"Critical Warning: {scope} has reached {pct:.1f}% of your budget."
        elif lvl == "warning":
            msg = f"Warning: {scope} is at {pct:.1f}% utilization ({format_inr(s['remaining_amount'])} left)."
        else:
            msg = f"Notice: {scope} has crossed 50% ({pct:.1f}% used)."
        alerts.append(
            {
                "budget_id": s["budget_id"],
                "scope": scope,
                "level": lvl,
                "label": s["alert"]["label"],
                "severity": s["alert"]["severity"],
                "utilization_pct": pct,
                "message": msg,
            }
        )
    alerts.sort(key=lambda a: a["utilization_pct"], reverse=True)
    return alerts


def render_budgets_page(user: dict[str, Any]) -> None:
    """Render Budget Management page in Streamlit."""
    user_id = int(user["user_id"])
    st.markdown("## 🎯 Budget Management")
    st.caption(
        "Configure overall monthly and category-level spending caps with automatic 50%, 75%, 90%, and 100% alerts."
    )

    today = date.today()
    p1, p2 = st.columns(2)
    sel_month = p1.selectbox(
        "Month",
        list(range(1, 13)),
        index=today.month - 1,
        format_func=lambda m: calendar.month_name[m],
    )
    sel_year = p2.number_input(
        "Year", min_value=2020, max_value=2050, value=today.year, step=1
    )

    statuses = get_budget_status(user_id, sel_month, sel_year)
    alerts = get_budget_alerts(user_id, sel_month, sel_year)

    if alerts:
        with st.expander(f"🔔 Active Budget Alerts ({len(alerts)})", expanded=True):
            for a in alerts:
                if a["severity"] == "error":
                    st.error(a["message"])
                elif a["severity"] == "warning":
                    st.warning(a["message"])
                else:
                    st.info(a["message"])

    tab_overview, tab_set, tab_manage = st.tabs(
        ["📊 Budget Utilization", "➕ Set / Update Budget", "🗑️ Remove Budget"]
    )

    with tab_overview:
        if not statuses:
            st.info(
                f"No budgets configured for {calendar.month_name[sel_month]} {sel_year}. Switch to 'Set / Update Budget' to create one."
            )
        else:
            overall = [s for s in statuses if s["category_id"] is None]
            cat_budgets = [s for s in statuses if s["category_id"] is not None]

            if overall:
                ov = overall[0]
                st.markdown("### 🏦 Overall Monthly Budget")
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Monthly Cap", format_inr(ov["budget_amount"]))
                m2.metric("Actual Spent", format_inr(ov["actual_spent"]))
                m3.metric("Remaining", format_inr(ov["remaining_amount"]))
                m4.metric("Utilization", f"{ov['utilization_pct']:.1f}%")
                st.progress(min(max(ov["utilization_pct"] / 100.0, 0.0), 1.0))

            if cat_budgets:
                st.markdown("### 🗂️ Category-Wise Budgets")
                for b in cat_budgets:
                    badge = b["alert"]["label"] if b["alert"] else "Healthy"
                    st.markdown(
                        f"**{b['icon']} {b['category_name']}** — {format_inr(b['actual_spent'])} / {format_inr(b['budget_amount'])} "
                        f"(`{b['utilization_pct']:.1f}%` · {badge} · Remaining: {format_inr(b['remaining_amount'])})"
                    )
                    st.progress(min(max(b["utilization_pct"] / 100.0, 0.0), 1.0))

    with tab_set:
        expense_cats = get_categories(user_id, "Expense")
        scope_options: dict[str, int | None] = {"🎯 Overall Monthly Budget": None}
        for c in expense_cats:
            scope_options[f"{c['icon']} {c['category_name']}"] = int(c["category_id"])

        with st.form("set_budget_form"):
            chosen_scope = st.selectbox("Budget Scope", list(scope_options.keys()))
            amt = st.number_input(
                f"Budget Amount ({config.CURRENCY_SYMBOL})",
                min_value=100.0,
                step=500.0,
                value=5000.0,
                format="%.2f",
            )
            if st.form_submit_button("Save Budget", type="primary"):
                ok, msg, _ = upsert_budget(
                    user_id=user_id,
                    budget_month=sel_month,
                    budget_year=sel_year,
                    budget_amount=amt,
                    category_id=scope_options[chosen_scope],
                )
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

    with tab_manage:
        if not statuses:
            st.info("No budgets to delete for this month.")
        else:
            del_map = {
                f"{s['icon']} {s['category_name']} ({format_inr(s['budget_amount'])})": s
                for s in statuses
            }
            chosen_del = st.selectbox("Select Budget", list(del_map.keys()))
            target_b = del_map[chosen_del]
            confirm = st.checkbox(
                f"Confirm removing budget for {target_b['category_name']}",
                key=f"confirm_del_budget_{target_b['budget_id']}",
            )
            if st.button("Delete Budget", disabled=not confirm):
                ok, msg = delete_budget(user_id, int(target_b["budget_id"]))
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)
