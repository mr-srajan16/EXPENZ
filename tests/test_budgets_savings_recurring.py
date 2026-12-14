"""Budgets, alert thresholds, savings goals, and recurring duplicate prevention tests."""

from __future__ import annotations

from datetime import date, timedelta

from modules.authentication import register_user
from modules.budgets import get_budget_alerts, get_budget_status, upsert_budget
from modules.categories import get_categories
from modules.recurring import (
    add_recurring_rule,
    process_due_recurring_transactions,
)
from modules.savings import add_contribution_to_goal, add_savings_goal, get_savings_goals
from modules.transactions import add_transaction, get_transactions


def test_budget_utilization_and_alert_thresholds():
    _, _, user = register_user("bud_user", "Budget User", "bud@example.com", "Pass@1234")
    uid = int(user["user_id"])
    exp_cats = get_categories(uid, "Expense")
    food_id = int(exp_cats[0]["category_id"])
    shop_id = int(exp_cats[1]["category_id"])
    trav_id = int(exp_cats[2]["category_id"])
    edu_id = int(exp_cats[3]["category_id"])

    m, y = 12, 2026
    upsert_budget(uid, m, y, 1000.0, food_id)   # will hit 110% -> exceeded
    upsert_budget(uid, m, y, 1000.0, shop_id)   # will hit 92%  -> critical
    upsert_budget(uid, m, y, 1000.0, trav_id)   # will hit 78%  -> warning
    upsert_budget(uid, m, y, 1000.0, edu_id)    # will hit 55%  -> normal

    add_transaction(uid, food_id, 1100.0, "Expense", "2026-12-05", "UPI", "Food overshoot")
    add_transaction(uid, shop_id, 920.0, "Expense", "2026-12-05", "UPI", "Shop high")
    add_transaction(uid, trav_id, 780.0, "Expense", "2026-12-05", "UPI", "Travel warn")
    add_transaction(uid, edu_id, 550.0, "Expense", "2026-12-05", "UPI", "Edu mid")

    statuses = get_budget_status(uid, m, y)
    assert len(statuses) == 4
    alerts = get_budget_alerts(uid, m, y)
    levels = {a["level"] for a in alerts}
    assert levels == {"exceeded", "critical", "warning", "normal"}


def test_savings_goals_progress_and_completion():
    _, _, user = register_user("sav_user", "Savings User", "sav@example.com", "Pass@1234")
    uid = int(user["user_id"])

    ok, _, gid = add_savings_goal(
        uid, "New Laptop", 50000.0, 25000.0, date.today() + timedelta(days=90), "High"
    )
    assert ok and gid

    goals = get_savings_goals(uid)
    assert goals[0]["completion_pct"] == 50.0
    assert goals[0]["status"] == "Pending"

    ok_c, _ = add_contribution_to_goal(uid, gid, 25000.0)
    assert ok_c is True
    goals_after = get_savings_goals(uid, status_filter="Completed")
    assert len(goals_after) == 1
    assert goals_after[0]["completion_pct"] == 100.0


def test_recurring_generation_prevents_duplicates():
    _, _, user = register_user("rec_user", "Rec User", "rec@example.com", "Pass@1234")
    uid = int(user["user_id"])
    exp_cats = get_categories(uid, "Expense")

    start = date(2026, 10, 1)
    ok, _, rid = add_recurring_rule(
        uid,
        int(exp_cats[0]["category_id"]),
        "Monthly Internet",
        999.0,
        "Expense",
        "UPI",
        "Monthly",
        start,
    )
    assert ok and rid

    res1 = process_due_recurring_transactions(uid, as_of_date=date(2026, 12, 1))
    assert res1["generated"] == 3  # Oct 1, Nov 1, Dec 1

    # Calling again on same as_of_date must generate 0 duplicates
    res2 = process_due_recurring_transactions(uid, as_of_date=date(2026, 12, 1))
    assert res2["generated"] == 0
    assert len(get_transactions(uid)) == 3
