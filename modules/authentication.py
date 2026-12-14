"""Authentication, password security, user profile, and session management for EXPENZ."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any

import bcrypt

import config
from database.connection import execute_insert, execute_query, fetch_one
from database.queries import (
    SQL_GET_USER_BY_ID,
    SQL_GET_USER_BY_USERNAME_OR_EMAIL,
    SQL_INSERT_CATEGORY,
    SQL_INSERT_USER,
    SQL_UPDATE_USER_PASSWORD,
    SQL_UPDATE_USER_PROFILE,
    sql_now,
)

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
USERNAME_REGEX = re.compile(r"^[A-Za-z0-9_.-]{3,30}$")


def hash_password(plain_password: str) -> str:
    """Hash a plain-text password securely using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plain-text password against a stored bcrypt hash."""
    if not plain_password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"), password_hash.encode("utf-8")
        )
    except Exception:
        return False


def validate_registration_inputs(
    username: str, full_name: str, email: str, password: str
) -> list[str]:
    """Validate registration fields and return a list of validation errors."""
    errors: list[str] = []
    if not username or not USERNAME_REGEX.match(username.strip()):
        errors.append(
            "Username must be 3-30 characters and contain only letters, numbers, '.', '-', or '_'."
        )
    if not full_name or len(full_name.strip()) < 2:
        errors.append("Full name must be at least 2 characters.")
    if not email or not EMAIL_REGEX.match(email.strip()):
        errors.append("Please enter a valid email address.")
    if not password or len(password) < config.MIN_PASSWORD_LENGTH:
        errors.append(
            f"Password must be at least {config.MIN_PASSWORD_LENGTH} characters long."
        )
    return errors


def _sanitize_user(row: dict[str, Any] | None) -> dict[str, Any] | None:
    """Strip sensitive password_hash before returning user profile data."""
    if row is None:
        return None
    user = dict(row)
    user.pop("password_hash", None)
    return user


def seed_default_categories_for_user(user_id: int) -> None:
    """Create the 13 default Expense categories and standard Income categories for a user."""
    for cat in config.DEFAULT_CATEGORIES:
        execute_insert(
            SQL_INSERT_CATEGORY,
            {
                "user_id": user_id,
                "category_name": cat["name"],
                "category_type": cat["type"],
                "icon": cat["icon"],
                "color": cat["color"],
                "is_default": 1,
            },
            id_column="CATEGORY_ID",
        )


def register_user(
    username: str,
    full_name: str,
    email: str,
    password: str,
    monthly_income_goal: float = 0.0,
    is_demo: int = 0,
) -> tuple[bool, str, dict[str, Any] | None]:
    """Register a new user, hash password, and seed default categories."""
    username_clean = username.strip()
    full_name_clean = full_name.strip()
    email_clean = email.strip().lower()

    errors = validate_registration_inputs(
        username_clean, full_name_clean, email_clean, password
    )
    if errors:
        return False, " ".join(errors), None

    if monthly_income_goal < 0:
        return False, "Monthly income goal cannot be negative.", None

    existing_u = fetch_one(
        SQL_GET_USER_BY_USERNAME_OR_EMAIL, {"identifier": username_clean}
    )
    if existing_u:
        return False, "Username is already taken.", None

    existing_e = fetch_one(
        SQL_GET_USER_BY_USERNAME_OR_EMAIL, {"identifier": email_clean}
    )
    if existing_e:
        return False, "An account with this email already exists.", None

    pw_hash = hash_password(password)
    user_id = execute_insert(
        SQL_INSERT_USER,
        {
            "username": username_clean,
            "full_name": full_name_clean,
            "email": email_clean,
            "password_hash": pw_hash,
            "monthly_income_goal": float(monthly_income_goal),
            "preferred_theme": "light",
            "currency": config.CURRENCY_CODE,
            "is_demo": int(is_demo),
        },
        id_column="USER_ID",
    )
    seed_default_categories_for_user(user_id)
    user = get_user_by_id(user_id)
    return True, "Account created successfully.", user


def authenticate_user(
    identifier: str, password: str
) -> tuple[bool, str, dict[str, Any] | None]:
    """Authenticate a user by username or email and verify password."""
    if not identifier or not password:
        return False, "Please enter both username/email and password.", None

    row = fetch_one(
        SQL_GET_USER_BY_USERNAME_OR_EMAIL, {"identifier": identifier.strip()}
    )
    if not row or not verify_password(password, row["password_hash"]):
        return False, "Invalid username/email or password.", None

    return True, "Login successful.", _sanitize_user(row)


def get_user_by_id(user_id: int) -> dict[str, Any] | None:
    """Fetch sanitized user record by user_id."""
    row = fetch_one(SQL_GET_USER_BY_ID, {"user_id": int(user_id)})
    return _sanitize_user(row)


def update_user_profile(
    user_id: int,
    full_name: str,
    email: str,
    monthly_income_goal: float,
    preferred_theme: str,
) -> tuple[bool, str, dict[str, Any] | None]:
    """Update user profile settings with validation."""
    full_name_clean = full_name.strip()
    email_clean = email.strip().lower()
    theme_clean = preferred_theme.strip().lower()

    if len(full_name_clean) < 2:
        return False, "Full name must be at least 2 characters.", None
    if not EMAIL_REGEX.match(email_clean):
        return False, "Please enter a valid email address.", None
    if monthly_income_goal < 0:
        return False, "Monthly income goal cannot be negative.", None
    if theme_clean not in {"light", "dark"}:
        theme_clean = "light"

    existing = fetch_one(
        SQL_GET_USER_BY_USERNAME_OR_EMAIL, {"identifier": email_clean}
    )
    if existing and int(existing["user_id"]) != int(user_id):
        return False, "Another account already uses this email address.", None

    sql = SQL_UPDATE_USER_PROFILE.format(now=sql_now())
    execute_query(
        sql,
        {
            "user_id": int(user_id),
            "full_name": full_name_clean,
            "email": email_clean,
            "monthly_income_goal": float(monthly_income_goal),
            "preferred_theme": theme_clean,
        },
    )
    return True, "Profile updated successfully.", get_user_by_id(user_id)


def change_password(
    user_id: int, current_password: str, new_password: str
) -> tuple[bool, str]:
    """Verify current password and update to a new hashed password."""
    row = fetch_one(SQL_GET_USER_BY_ID, {"user_id": int(user_id)})
    if not row:
        return False, "User account not found."
    if not verify_password(current_password, row["password_hash"]):
        return False, "Current password is incorrect."
    if len(new_password) < config.MIN_PASSWORD_LENGTH:
        return (
            False,
            f"New password must be at least {config.MIN_PASSWORD_LENGTH} characters long.",
        )
    if current_password == new_password:
        return False, "New password must be different from current password."

    sql = SQL_UPDATE_USER_PASSWORD.format(now=sql_now())
    execute_query(
        sql,
        {"user_id": int(user_id), "password_hash": hash_password(new_password)},
    )
    return True, "Password changed successfully."


def is_session_valid(session_state: dict[str, Any]) -> bool:
    """Check if a Streamlit session dict contains a valid non-expired user."""
    user = session_state.get("user")
    login_at = session_state.get("login_timestamp")
    if not user or not login_at:
        return False
    if isinstance(login_at, str):
        login_dt = datetime.fromisoformat(login_at)
    else:
        login_dt = login_at
    if datetime.now() - login_dt > timedelta(minutes=config.SESSION_TIMEOUT_MINUTES):
        return False
    return True
