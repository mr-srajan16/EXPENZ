"""Transaction CRUD, filtering, INR formatting, and category management tests."""

from __future__ import annotations

from modules.authentication import register_user
from modules.categories import add_category, delete_category, get_categories, update_category
from modules.transactions import (
    add_transaction,
    delete_transaction,
    format_inr,
    get_transactions,
    update_transaction,
)


def test_indian_rupee_formatting():
    assert format_inr(124500) == "₹1,24,500.00"
    assert format_inr(950.5) == "₹950.50"
    assert format_inr(-1234567.25) == "-₹12,34,567.25"


def test_category_crud_and_delete_protection():
    _, _, user = register_user("cat_tester", "Cat Tester", "cat@example.com", "Pass@1234")
    uid = int(user["user_id"])

    ok, _, cat = add_category(uid, "Gym & Fitness", "Expense", "🏋️", "#7C3AED")
    assert ok and cat is not None

    ok_upd, _ = update_category(
        uid, int(cat["category_id"]), "Fitness Club", "Expense", "🏋️", "#10B981"
    )
    assert ok_upd is True

    # Attach a transaction -> deletion must be blocked
    add_transaction(
        uid, int(cat["category_id"]), 1500.0, "Expense", "2026-12-02", "UPI", "Membership"
    )
    ok_del_used, msg = delete_category(uid, int(cat["category_id"]))
    assert ok_del_used is False
    assert "used" in msg.lower()

    # Add unused category -> deletion succeeds
    ok2, _, unused_cat = add_category(uid, "Unused Temp", "Expense", "📦", "#1E3A8A")
    assert ok2 and unused_cat
    ok_del_free, _ = delete_category(uid, int(unused_cat["category_id"]))
    assert ok_del_free is True


def test_transaction_crud_search_filters_and_validation():
    _, _, user = register_user("tx_tester", "Tx Tester", "tx@example.com", "Pass@1234")
    uid = int(user["user_id"])
    exp_cats = get_categories(uid, "Expense")
    inc_cats = get_categories(uid, "Income")

    # Invalid negative amount rejected
    ok_bad, _, _ = add_transaction(
        uid, int(exp_cats[0]["category_id"]), -100, "Expense", "2026-12-01", "Cash", "Bad"
    )
    assert ok_bad is False

    ok1, _, tx1 = add_transaction(
        uid, int(inc_cats[0]["category_id"]), 50000.0, "Income", "2026-12-01", "Net Banking", "Salary Dec"
    )
    ok2, _, tx2 = add_transaction(
        uid, int(exp_cats[0]["category_id"]), 1200.0, "Expense", "2026-12-03", "UPI", "Swiggy Order"
    )
    assert ok1 and ok2 and tx1 and tx2

    # Search and filter
    hits = get_transactions(uid, search_query="Swiggy", payment_method="UPI", tx_type="Expense")
    assert len(hits) == 1
    assert hits[0]["transaction_id"] == tx2

    # Update
    ok_up, _ = update_transaction(
        uid, tx2, int(exp_cats[0]["category_id"]), 1350.0, "Expense", "2026-12-03", "Credit Card", "Swiggy Dinner"
    )
    assert ok_up is True
    updated = get_transactions(uid, search_query="Dinner")
    assert len(updated) == 1 and float(updated[0]["amount"]) == 1350.0

    # Delete
    ok_del, _ = delete_transaction(uid, tx2)
    assert ok_del is True
    assert len(get_transactions(uid)) == 1
