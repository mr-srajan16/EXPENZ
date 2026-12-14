"""Savings Goals management module for EXPENZ."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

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
    SQL_DELETE_SAVINGS_GOAL,
    SQL_GET_SAVINGS_GOALS,
    SQL_INSERT_SAVINGS_GOAL,
    SQL_UPDATE_SAVINGS_GOAL,
    sql_now,
)
from modules.transactions import format_inr

PRIORITIES = ["Low", "Medium", "High"]


def _compute_status(target_amount: float, saved_amount: float) -> str:
    return "Completed" if float(saved_amount) >= float(target_amount) else "Pending"


def get_savings_goals(
    user_id: int, status_filter: str | None = None
) -> list[dict[str, Any]]:
    """Fetch savings goals for the user with completion percentages."""
    rows = fetch_all(SQL_GET_SAVINGS_GOALS, {"user_id": int(user_id)})
    enriched: list[dict[str, Any]] = []
    for r in rows:
        target = float(r["target_amount"])
        saved = float(r["saved_amount"])
        pct = round(min((saved / target) * 100.0, 100.0), 2) if target > 0 else 0.0
        remaining = max(target - saved, 0.0)
        item = {
            **r,
            "target_amount": target,
            "saved_amount": saved,
            "remaining_amount": round(remaining, 2),
            "completion_pct": pct,
        }
        if status_filter and status_filter != "All" and item["status"] != status_filter:
            continue
        enriched.append(item)
    return enriched


def get_savings_goal_by_id(user_id: int, goal_id: int) -> dict[str, Any] | None:
    """Fetch a single savings goal scoped by user_id."""
    return fetch_one(
        """
        SELECT GOAL_ID, USER_ID, GOAL_NAME, TARGET_AMOUNT, SAVED_AMOUNT,
               TARGET_DATE, PRIORITY, STATUS, NOTES, CREATED_AT
        FROM SAVINGS_GOALS
        WHERE GOAL_ID = :goal_id AND USER_ID = :user_id
        """,
        {"goal_id": int(goal_id), "user_id": int(user_id)},
    )


def add_savings_goal(
    user_id: int,
    goal_name: str,
    target_amount: float,
    saved_amount: float,
    target_date: date | str,
    priority: str = "Medium",
    notes: str = "",
) -> tuple[bool, str, int | None]:
    """Create a new savings goal."""
    name_clean = goal_name.strip()
    if len(name_clean) < 2:
        return False, "Goal name must be at least 2 characters.", None
    if float(target_amount) <= 0:
        return False, "Target amount must be greater than zero.", None
    if float(saved_amount) < 0:
        return False, "Saved amount cannot be negative.", None
    if priority not in PRIORITIES:
        priority = "Medium"

    status = _compute_status(float(target_amount), float(saved_amount))
    goal_id = execute_insert(
        SQL_INSERT_SAVINGS_GOAL,
        {
            "user_id": int(user_id),
            "goal_name": name_clean,
            "target_amount": round(float(target_amount), 2),
            "saved_amount": round(float(saved_amount), 2),
            "target_date": format_date_param(target_date),
            "priority": priority,
            "status": status,
            "notes": (notes or "").strip() or None,
        },
        id_column="GOAL_ID",
    )
    return True, f"Savings goal '{name_clean}' created.", goal_id


def update_savings_goal(
    user_id: int,
    goal_id: int,
    goal_name: str,
    target_amount: float,
    saved_amount: float,
    target_date: date | str,
    priority: str,
    notes: str = "",
) -> tuple[bool, str]:
    """Update an existing savings goal and recalculate completion status."""
    existing = get_savings_goal_by_id(user_id, goal_id)
    if not existing:
        return False, "Savings goal not found."
    if len(goal_name.strip()) < 2:
        return False, "Goal name must be at least 2 characters."
    if float(target_amount) <= 0:
        return False, "Target amount must be greater than zero."
    if float(saved_amount) < 0:
        return False, "Saved amount cannot be negative."
    if priority not in PRIORITIES:
        priority = "Medium"

    status = _compute_status(float(target_amount), float(saved_amount))
    sql = SQL_UPDATE_SAVINGS_GOAL.format(now=sql_now())
    execute_query(
        sql,
        {
            "goal_id": int(goal_id),
            "user_id": int(user_id),
            "goal_name": goal_name.strip(),
            "target_amount": round(float(target_amount), 2),
            "saved_amount": round(float(saved_amount), 2),
            "target_date": format_date_param(target_date),
            "priority": priority,
            "status": status,
            "notes": (notes or "").strip() or None,
        },
    )
    return True, "Savings goal updated."


def add_contribution_to_goal(
    user_id: int, goal_id: int, amount: float
) -> tuple[bool, str]:
    """Add funds toward an existing savings goal."""
    if float(amount) <= 0:
        return False, "Contribution amount must be greater than zero."
    existing = get_savings_goal_by_id(user_id, goal_id)
    if not existing:
        return False, "Savings goal not found."
    new_saved = round(float(existing["saved_amount"]) + float(amount), 2)
    return update_savings_goal(
        user_id=user_id,
        goal_id=goal_id,
        goal_name=existing["goal_name"],
        target_amount=float(existing["target_amount"]),
        saved_amount=new_saved,
        target_date=str(existing["target_date"])[:10],
        priority=existing["priority"],
        notes=existing["notes"] or "",
    )


def delete_savings_goal(user_id: int, goal_id: int) -> tuple[bool, str]:
    """Delete a savings goal belonging to the user."""
    affected = execute_query(
        SQL_DELETE_SAVINGS_GOAL,
        {"goal_id": int(goal_id), "user_id": int(user_id)},
    )
    if affected == 0:
        return False, "Savings goal not found."
    return True, "Savings goal deleted."


def render_savings_page(user: dict[str, Any]) -> None:
    """Render Savings Goals page in Streamlit."""
    user_id = int(user["user_id"])
    st.markdown("## 🏦 Savings Goals")
    st.caption(
        "Plan milestones such as Emergency Fund, New Laptop, or College Fees and track progress."
    )

    goals = get_savings_goals(user_id)
    pending_goals = [g for g in goals if g["status"] == "Pending"]
    completed_goals = [g for g in goals if g["status"] == "Completed"]

    s1, s2, s3, s4 = st.columns(4)
    s1.metric("Total Goals", len(goals))
    s2.metric("Pending / Completed", f"{len(pending_goals)} / {len(completed_goals)}")
    s3.metric(
        "Total Target",
        format_inr(sum(g["target_amount"] for g in goals)),
    )
    s4.metric(
        "Total Saved",
        format_inr(sum(g["saved_amount"] for g in goals)),
    )

    tab_view, tab_new, tab_edit = st.tabs(
        ["🎯 Active & Completed Goals", "➕ Create Goal", "✏️ Edit / Delete"]
    )

    with tab_view:
        filter_status = st.radio(
            "View", ["All", "Pending", "Completed"], horizontal=True
        )
        shown = (
            goals
            if filter_status == "All"
            else [g for g in goals if g["status"] == filter_status]
        )
        if not shown:
            st.info("No savings goals found in this view. Create one to start saving!")
        else:
            for g in shown:
                status_icon = "✅" if g["status"] == "Completed" else "⏳"
                with st.container(border=True):
                    c1, c2 = st.columns([3, 1])
                    c1.markdown(
                        f"### {status_icon} {g['goal_name']} "
                        f"<span style='font-size:0.8rem; opacity:0.7;'>({g['priority']} Priority · Target: {str(g['target_date'])[:10]})</span>",
                        unsafe_allow_html=True,
                    )
                    c2.markdown(
                        f"<div style='text-align:right; font-weight:700; color:#10B981;'>{g['completion_pct']:.1f}%</div>",
                        unsafe_allow_html=True,
                    )
                    st.progress(min(max(g["completion_pct"] / 100.0, 0.0), 1.0))
                    st.caption(
                        f"Saved: **{format_inr(g['saved_amount'])}** of **{format_inr(g['target_amount'])}** "
                        f"(Remaining: {format_inr(g['remaining_amount'])})"
                    )
                    if g["notes"]:
                        st.caption(f"Notes: {g['notes']}")

                    if g["status"] == "Pending":
                        qc1, qc2 = st.columns([2, 1])
                        contrib = qc1.number_input(
                            f"Add contribution ({config.CURRENCY_SYMBOL})",
                            min_value=100.0,
                            step=500.0,
                            value=1000.0,
                            key=f"contrib_amt_{g['goal_id']}",
                        )
                        if qc2.button(
                            "➕ Add Savings", key=f"btn_contrib_{g['goal_id']}"
                        ):
                            ok, msg = add_contribution_to_goal(
                                user_id, int(g["goal_id"]), contrib
                            )
                            if ok:
                                st.success(msg)
                                st.rerun()
                            else:
                                st.error(msg)

    with tab_new:
        with st.form("create_goal_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            g_name = c1.text_input("Goal Name", placeholder="e.g., Emergency Fund")
            g_priority = c2.selectbox("Priority", PRIORITIES, index=1)
            c3, c4, c5 = st.columns(3)
            g_target = c3.number_input(
                f"Target Amount ({config.CURRENCY_SYMBOL})",
                min_value=500.0,
                step=1000.0,
                value=50000.0,
                format="%.2f",
            )
            g_saved = c4.number_input(
                f"Initial Saved ({config.CURRENCY_SYMBOL})",
                min_value=0.0,
                step=500.0,
                value=0.0,
                format="%.2f",
            )
            g_date = c5.date_input(
                "Target Date", value=date.today() + timedelta(days=180)
            )
            g_notes = st.text_area("Notes (Optional)", height=70)
            if st.form_submit_button("Create Savings Goal", type="primary"):
                ok, msg, _ = add_savings_goal(
                    user_id, g_name, g_target, g_saved, g_date, g_priority, g_notes
                )
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

    with tab_edit:
        if not goals:
            st.info("No goals available to edit.")
            return
        goal_map = {f"{g['goal_name']} ({g['status']})": g for g in goals}
        sel_label = st.selectbox("Select Goal", list(goal_map.keys()))
        sel = goal_map[sel_label]
        with st.form(f"edit_goal_form_{sel['goal_id']}"):
            c1, c2 = st.columns(2)
            e_name = c1.text_input("Goal Name", value=sel["goal_name"])
            e_prio = c2.selectbox(
                "Priority", PRIORITIES, index=PRIORITIES.index(sel["priority"])
            )
            c3, c4, c5 = st.columns(3)
            e_target = c3.number_input(
                f"Target Amount ({config.CURRENCY_SYMBOL})",
                min_value=1.0,
                value=float(sel["target_amount"]),
                format="%.2f",
            )
            e_saved = c4.number_input(
                f"Saved Amount ({config.CURRENCY_SYMBOL})",
                min_value=0.0,
                value=float(sel["saved_amount"]),
                format="%.2f",
            )
            e_date = c5.date_input(
                "Target Date", value=date.fromisoformat(str(sel["target_date"])[:10])
            )
            e_notes = st.text_area("Notes", value=sel["notes"] or "", height=70)
            if st.form_submit_button("Save Goal Changes", type="primary"):
                ok, msg = update_savings_goal(
                    user_id,
                    int(sel["goal_id"]),
                    e_name,
                    e_target,
                    e_saved,
                    e_date,
                    e_prio,
                    e_notes,
                )
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

        st.divider()
        confirm_g = st.checkbox(
            f"Confirm deleting goal '{sel['goal_name']}'",
            key=f"confirm_del_goal_{sel['goal_id']}",
        )
        if st.button("Delete Goal", disabled=not confirm_g):
            ok, msg = delete_savings_goal(user_id, int(sel["goal_id"]))
            if ok:
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)
