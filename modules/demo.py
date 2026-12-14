"""Demo mode helper creating realistic multi-month personal finance data for EXPENZ."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from database.connection import fetch_one
from modules.authentication import authenticate_user, register_user
from modules.budgets import upsert_budget
from modules.categories import get_categories
from modules.recurring import add_recurring_rule
from modules.savings import add_savings_goal
from modules.transactions import add_transaction

DEMO_USERNAME = "srajan_demo"
DEMO_PASSWORD = "DemoUser@2026"
DEMO_EMAIL = "srajan.gupta@expenz.local"


def ensure_demo_user() -> dict[str, Any]:
    """Ensure the realistic demo account exists with 4 months of rich INR transactions."""
    ok, _, user = authenticate_user(DEMO_USERNAME, DEMO_PASSWORD)
    if ok and user:
        return user

    existing = fetch_one(
        "SELECT USER_ID FROM USERS WHERE LOWER(USERNAME) = LOWER(:u)",
        {"u": DEMO_USERNAME},
    )
    if existing:
        # Already exists (e.g., seeded without matching password); create unique demo user
        ok_reg, _, new_u = register_user(
            username="demo_student",
            full_name="Srajan Gupta",
            email="demo.student@expenz.local",
            password=DEMO_PASSWORD,
            monthly_income_goal=75000.0,
            is_demo=1,
        )
        if not ok_reg or not new_u:
            raise RuntimeError("Failed to initialize demo user.")
        user = new_u
    else:
        ok_reg, _, new_u = register_user(
            username=DEMO_USERNAME,
            full_name="Srajan Gupta",
            email=DEMO_EMAIL,
            password=DEMO_PASSWORD,
            monthly_income_goal=75000.0,
            is_demo=1,
        )
        if not ok_reg or not new_u:
            raise RuntimeError("Failed to create demo user.")
        user = new_u

    user_id = int(user["user_id"])
    cats = get_categories(user_id)
    cat_by_name = {(c["category_name"], c["category_type"]): int(c["category_id"]) for c in cats}

    today = date.today()

    def month_anchor(months_ago: int, day_num: int) -> date:
        m = today.month - months_ago
        y = today.year
        while m <= 0:
            m += 12
            y -= 1
        d = min(day_num, 28)
        return date(y, m, d)

    # Seed 4 months of realistic transactions
    for m_ago in range(3, -1, -1):
        # Salary & Freelance Income
        add_transaction(
            user_id,
            cat_by_name[("Salary", "Income")],
            65000.0,
            "Income",
            month_anchor(m_ago, 1),
            "Net Banking",
            "Monthly Tech Stipend / Salary",
            "Primary bank credit",
        )
        if m_ago in {0, 2}:
            add_transaction(
                user_id,
                cat_by_name[("Freelance", "Income")],
                12000.0 + (2500.0 if m_ago == 0 else 0.0),
                "Income",
                month_anchor(m_ago, 14),
                "UPI",
                "Python Analytics Freelance Project",
                "Client milestone payment",
            )

        # Monthly Expenses
        expense_seed = [
            ("Rent", 14000.0, 2, "Net Banking", "Apartment Monthly Rent"),
            ("Groceries", 4200.0 + m_ago * 250, 4, "UPI", "Monthly Supermarket Groceries"),
            ("Bills & Utilities", 2150.0, 6, "Credit Card", "Electricity & Fiber Broadband"),
            ("Food & Dining", 3400.0 + (1200.0 if m_ago == 0 else 0.0), 9, "UPI", "Dining & Cafe Outings"),
            ("Transportation", 1650.0, 11, "UPI", "Metro Pass & Cab Rides"),
            ("Education", 2400.0, 13, "Debit Card", "Online Data Science Courseware"),
            ("Shopping", 2800.0 + (1900.0 if m_ago == 0 else 0.0), 17, "Credit Card", "Apparel & Electronics"),
            ("Entertainment", 1100.0, 20, "UPI", "Movies & OTT Subscriptions"),
            ("Investments", 8000.0, 10, "Net Banking", "Index Fund Monthly SIP"),
            ("Healthcare", 950.0 if m_ago % 2 == 0 else 400.0, 22, "UPI", "Pharmacy & Wellness"),
        ]
        for cname, amt, dnum, method, desc in expense_seed:
            tx_dt = min(month_anchor(m_ago, dnum), today)
            add_transaction(
                user_id,
                cat_by_name[(cname, "Expense")],
                amt,
                "Expense",
                tx_dt,
                method,
                desc,
            )

    # Budgets for current month (triggers 50/75/90/100 alerts naturally for demo!)
    upsert_budget(user_id, today.month, today.year, 45000.0, category_id=None)
    upsert_budget(
        user_id, today.month, today.year, 4500.0, category_id=cat_by_name[("Food & Dining", "Expense")]
    )
    upsert_budget(
        user_id, today.month, today.year, 4200.0, category_id=cat_by_name[("Shopping", "Expense")]
    )
    upsert_budget(
        user_id, today.month, today.year, 6000.0, category_id=cat_by_name[("Groceries", "Expense")]
    )

    # Savings Goals
    add_savings_goal(
        user_id,
        "New Laptop",
        85000.0,
        54000.0,
        today + timedelta(days=120),
        "High",
        "Workstation for Python & Power BI projects",
    )
    add_savings_goal(
        user_id,
        "Emergency Fund",
        100000.0,
        72000.0,
        today + timedelta(days=240),
        "High",
        "6-month safety reserve",
    )
    add_savings_goal(
        user_id,
        "Goa Semester Break Trip",
        20000.0,
        20000.0,
        today - timedelta(days=10),
        "Low",
        "Completed savings target",
    )

    # Recurring Rules
    next_month_first = date(
        today.year + (1 if today.month == 12 else 0),
        1 if today.month == 12 else today.month + 1,
        1,
    )
    add_recurring_rule(
        user_id,
        cat_by_name[("Rent", "Expense")],
        "Monthly Apartment Rent",
        14000.0,
        "Expense",
        "Net Banking",
        "Monthly",
        next_month_first,
        "Auto-scheduled monthly rent",
    )
    add_recurring_rule(
        user_id,
        cat_by_name[("Salary", "Income")],
        "Monthly Tech Stipend",
        65000.0,
        "Income",
        "Net Banking",
        "Monthly",
        next_month_first,
        "Primary monthly stipend",
    )

    return user
