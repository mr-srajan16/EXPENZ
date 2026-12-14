"""Authentication, password hashing, profile management, and user isolation tests."""

from __future__ import annotations

from database.connection import fetch_one
from modules.authentication import (
    authenticate_user,
    change_password,
    register_user,
    update_user_profile,
)
from modules.categories import get_categories
from modules.transactions import add_transaction, get_transactions


def test_registration_hashes_password_and_seeds_categories():
    ok, _, user = register_user(
        "alice_fin", "Alice Verma", "alice@example.com", "SecurePass@99", 60000.0
    )
    assert ok is True
    assert user is not None
    assert "password_hash" not in user

    raw_row = fetch_one(
        "SELECT PASSWORD_HASH FROM USERS WHERE USER_ID = :uid",
        {"uid": int(user["user_id"])},
    )
    assert raw_row is not None
    assert raw_row["password_hash"] != "SecurePass@99"
    assert raw_row["password_hash"].startswith("$2")

    cats = get_categories(int(user["user_id"]), "Expense")
    assert len(cats) == 13


def test_duplicate_username_and_email_rejected():
    ok1, _, _ = register_user("bob_user", "Bob", "bob@example.com", "Password@123")
    assert ok1 is True

    ok2, msg2, _ = register_user("bob_user", "Bob 2", "bob2@example.com", "Password@123")
    assert ok2 is False
    assert "Username" in msg2

    ok3, msg3, _ = register_user("bob_other", "Bob 3", "bob@example.com", "Password@123")
    assert ok3 is False
    assert "email" in msg3.lower()


def test_login_profile_update_and_change_password():
    register_user("charlie", "Charlie Nair", "charlie@example.com", "Initial@123")

    ok, _, user = authenticate_user("charlie@example.com", "Initial@123")
    assert ok and user is not None

    ok_bad, _, _ = authenticate_user("charlie", "WrongPassword")
    assert ok_bad is False

    ok_prof, _, updated = update_user_profile(
        int(user["user_id"]), "Charlie R. Nair", "charlie@example.com", 80000.0, "dark"
    )
    assert ok_prof and updated["preferred_theme"] == "dark"

    ok_pw, _ = change_password(int(user["user_id"]), "Initial@123", "Updated@456")
    assert ok_pw is True

    ok_old, _, _ = authenticate_user("charlie", "Initial@123")
    assert ok_old is False

    ok_new, _, _ = authenticate_user("charlie", "Updated@456")
    assert ok_new is True


def test_user_data_isolation():
    _, _, u1 = register_user("user_one", "User One", "u1@example.com", "Pass@12345")
    _, _, u2 = register_user("user_two", "User Two", "u2@example.com", "Pass@12345")
    assert u1 and u2

    u1_cats = get_categories(int(u1["user_id"]), "Expense")
    ok, _, tx_id = add_transaction(
        int(u1["user_id"]),
        int(u1_cats[0]["category_id"]),
        999.0,
        "Expense",
        "2026-12-01",
        "UPI",
        "Private U1 Expense",
    )
    assert ok and tx_id

    # User 2 cannot see User 1's transactions or use User 1's category
    assert get_transactions(int(u2["user_id"])) == []
    ok_cross, _, _ = add_transaction(
        int(u2["user_id"]),
        int(u1_cats[0]["category_id"]),
        500.0,
        "Expense",
        "2026-12-01",
        "Cash",
        "Cross User Attack",
    )
    assert ok_cross is False
