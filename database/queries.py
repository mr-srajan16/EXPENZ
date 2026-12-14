"""Parameterized SQL query helpers and dialect adapters for EXPENZ."""

from __future__ import annotations

from database.connection import is_oracle


def sql_year_month(col: str = "TX_DATE") -> str:
    """Return SQL expression formatting a date column as YYYY-MM."""
    if is_oracle():
        return f"TO_CHAR({col}, 'YYYY-MM')"
    return f"strftime('%Y-%m', {col})"


def sql_year(col: str = "TX_DATE") -> str:
    """Return SQL expression extracting integer year from a date column."""
    if is_oracle():
        return f"EXTRACT(YEAR FROM {col})"
    return f"CAST(strftime('%Y', {col}) AS INTEGER)"


def sql_month(col: str = "TX_DATE") -> str:
    """Return SQL expression extracting integer month (1-12) from a date column."""
    if is_oracle():
        return f"EXTRACT(MONTH FROM {col})"
    return f"CAST(strftime('%m', {col}) AS INTEGER)"


def sql_now() -> str:
    """Return SQL expression for current timestamp."""
    return "CURRENT_TIMESTAMP" if is_oracle() else "datetime('now')"


def sql_limit(n: int) -> str:
    """Return SQL row-limiting clause for Oracle or SQLite."""
    n_int = max(1, int(n))
    if is_oracle():
        return f"FETCH FIRST {n_int} ROWS ONLY"
    return f"LIMIT {n_int}"


# ============================================================================
# USER QUERIES
# ============================================================================
SQL_GET_USER_BY_USERNAME_OR_EMAIL = """
SELECT USER_ID, USERNAME, FULL_NAME, EMAIL, PASSWORD_HASH,
       MONTHLY_INCOME_GOAL, PREFERRED_THEME, CURRENCY, IS_DEMO, CREATED_AT, UPDATED_AT
FROM USERS
WHERE LOWER(USERNAME) = LOWER(:identifier) OR LOWER(EMAIL) = LOWER(:identifier)
"""

SQL_GET_USER_BY_ID = """
SELECT USER_ID, USERNAME, FULL_NAME, EMAIL, PASSWORD_HASH,
       MONTHLY_INCOME_GOAL, PREFERRED_THEME, CURRENCY, IS_DEMO, CREATED_AT, UPDATED_AT
FROM USERS
WHERE USER_ID = :user_id
"""

SQL_INSERT_USER = """
INSERT INTO USERS (USERNAME, FULL_NAME, EMAIL, PASSWORD_HASH, MONTHLY_INCOME_GOAL, PREFERRED_THEME, CURRENCY, IS_DEMO)
VALUES (:username, :full_name, :email, :password_hash, :monthly_income_goal, :preferred_theme, :currency, :is_demo)
"""

SQL_UPDATE_USER_PROFILE = """
UPDATE USERS
SET FULL_NAME = :full_name,
    EMAIL = :email,
    MONTHLY_INCOME_GOAL = :monthly_income_goal,
    PREFERRED_THEME = :preferred_theme,
    UPDATED_AT = {now}
WHERE USER_ID = :user_id
"""

SQL_UPDATE_USER_PASSWORD = """
UPDATE USERS
SET PASSWORD_HASH = :password_hash,
    UPDATED_AT = {now}
WHERE USER_ID = :user_id
"""


# ============================================================================
# CATEGORY QUERIES
# ============================================================================
SQL_GET_CATEGORIES = """
SELECT c.CATEGORY_ID, c.USER_ID, c.CATEGORY_NAME, c.CATEGORY_TYPE, c.ICON, c.COLOR, c.IS_DEFAULT,
       (SELECT COUNT(*) FROM TRANSACTIONS t WHERE t.CATEGORY_ID = c.CATEGORY_ID AND t.USER_ID = c.USER_ID) AS TX_COUNT
FROM CATEGORIES c
WHERE c.USER_ID = :user_id
ORDER BY c.CATEGORY_TYPE, c.IS_DEFAULT DESC, c.CATEGORY_NAME
"""

SQL_INSERT_CATEGORY = """
INSERT INTO CATEGORIES (USER_ID, CATEGORY_NAME, CATEGORY_TYPE, ICON, COLOR, IS_DEFAULT)
VALUES (:user_id, :category_name, :category_type, :icon, :color, :is_default)
"""

SQL_UPDATE_CATEGORY = """
UPDATE CATEGORIES
SET CATEGORY_NAME = :category_name,
    CATEGORY_TYPE = :category_type,
    ICON = :icon,
    COLOR = :color
WHERE CATEGORY_ID = :category_id AND USER_ID = :user_id
"""

SQL_DELETE_CATEGORY = """
DELETE FROM CATEGORIES
WHERE CATEGORY_ID = :category_id AND USER_ID = :user_id
"""


# ============================================================================
# TRANSACTION QUERIES
# ============================================================================
SQL_INSERT_TRANSACTION = """
INSERT INTO TRANSACTIONS (USER_ID, CATEGORY_ID, AMOUNT, TX_TYPE, TX_DATE, PAYMENT_METHOD, DESCRIPTION, NOTES, RECURRING_ID)
VALUES (:user_id, :category_id, :amount, :tx_type, :tx_date, :payment_method, :description, :notes, :recurring_id)
"""

SQL_UPDATE_TRANSACTION = """
UPDATE TRANSACTIONS
SET CATEGORY_ID = :category_id,
    AMOUNT = :amount,
    TX_TYPE = :tx_type,
    TX_DATE = :tx_date,
    PAYMENT_METHOD = :payment_method,
    DESCRIPTION = :description,
    NOTES = :notes,
    UPDATED_AT = {now}
WHERE TRANSACTION_ID = :transaction_id AND USER_ID = :user_id
"""

SQL_DELETE_TRANSACTION = """
DELETE FROM TRANSACTIONS
WHERE TRANSACTION_ID = :transaction_id AND USER_ID = :user_id
"""


# ============================================================================
# BUDGET QUERIES
# ============================================================================
SQL_GET_BUDGETS_FOR_PERIOD = """
SELECT b.BUDGET_ID, b.USER_ID, b.CATEGORY_ID,
       COALESCE(c.CATEGORY_NAME, 'Overall Monthly Budget') AS CATEGORY_NAME,
       COALESCE(c.ICON, '🎯') AS ICON,
       COALESCE(c.COLOR, '#1E3A8A') AS COLOR,
       b.BUDGET_MONTH, b.BUDGET_YEAR, b.BUDGET_AMOUNT
FROM BUDGETS b
LEFT JOIN CATEGORIES c ON b.CATEGORY_ID = c.CATEGORY_ID
WHERE b.USER_ID = :user_id
  AND b.BUDGET_MONTH = :budget_month
  AND b.BUDGET_YEAR = :budget_year
ORDER BY CASE WHEN b.CATEGORY_ID IS NULL THEN 0 ELSE 1 END, CATEGORY_NAME
"""

SQL_INSERT_BUDGET = """
INSERT INTO BUDGETS (USER_ID, CATEGORY_ID, BUDGET_MONTH, BUDGET_YEAR, BUDGET_AMOUNT)
VALUES (:user_id, :category_id, :budget_month, :budget_year, :budget_amount)
"""

SQL_UPDATE_BUDGET = """
UPDATE BUDGETS
SET BUDGET_AMOUNT = :budget_amount,
    UPDATED_AT = {now}
WHERE BUDGET_ID = :budget_id AND USER_ID = :user_id
"""

SQL_DELETE_BUDGET = """
DELETE FROM BUDGETS
WHERE BUDGET_ID = :budget_id AND USER_ID = :user_id
"""


# ============================================================================
# SAVINGS GOALS QUERIES
# ============================================================================
SQL_GET_SAVINGS_GOALS = """
SELECT GOAL_ID, USER_ID, GOAL_NAME, TARGET_AMOUNT, SAVED_AMOUNT,
       TARGET_DATE, PRIORITY, STATUS, NOTES, CREATED_AT, UPDATED_AT
FROM SAVINGS_GOALS
WHERE USER_ID = :user_id
ORDER BY CASE WHEN STATUS = 'Pending' THEN 0 ELSE 1 END, TARGET_DATE ASC
"""

SQL_INSERT_SAVINGS_GOAL = """
INSERT INTO SAVINGS_GOALS (USER_ID, GOAL_NAME, TARGET_AMOUNT, SAVED_AMOUNT, TARGET_DATE, PRIORITY, STATUS, NOTES)
VALUES (:user_id, :goal_name, :target_amount, :saved_amount, :target_date, :priority, :status, :notes)
"""

SQL_UPDATE_SAVINGS_GOAL = """
UPDATE SAVINGS_GOALS
SET GOAL_NAME = :goal_name,
    TARGET_AMOUNT = :target_amount,
    SAVED_AMOUNT = :saved_amount,
    TARGET_DATE = :target_date,
    PRIORITY = :priority,
    STATUS = :status,
    NOTES = :notes,
    UPDATED_AT = {now}
WHERE GOAL_ID = :goal_id AND USER_ID = :user_id
"""

SQL_DELETE_SAVINGS_GOAL = """
DELETE FROM SAVINGS_GOALS
WHERE GOAL_ID = :goal_id AND USER_ID = :user_id
"""


# ============================================================================
# RECURRING TRANSACTIONS QUERIES
# ============================================================================
SQL_GET_RECURRING_RULES = """
SELECT r.RECURRING_ID, r.USER_ID, r.CATEGORY_ID,
       c.CATEGORY_NAME, c.ICON AS CATEGORY_ICON, c.COLOR AS CATEGORY_COLOR,
       r.TITLE, r.AMOUNT, r.TX_TYPE, r.PAYMENT_METHOD, r.FREQUENCY,
       r.START_DATE, r.NEXT_DUE_DATE, r.LAST_GENERATED_DATE, r.IS_ACTIVE, r.NOTES
FROM RECURRING_TRANSACTIONS r
JOIN CATEGORIES c ON r.CATEGORY_ID = c.CATEGORY_ID
WHERE r.USER_ID = :user_id
ORDER BY r.IS_ACTIVE DESC, r.NEXT_DUE_DATE ASC
"""

SQL_INSERT_RECURRING = """
INSERT INTO RECURRING_TRANSACTIONS (
    USER_ID, CATEGORY_ID, TITLE, AMOUNT, TX_TYPE, PAYMENT_METHOD,
    FREQUENCY, START_DATE, NEXT_DUE_DATE, LAST_GENERATED_DATE, IS_ACTIVE, NOTES
)
VALUES (
    :user_id, :category_id, :title, :amount, :tx_type, :payment_method,
    :frequency, :start_date, :next_due_date, :last_generated_date, :is_active, :notes
)
"""

SQL_UPDATE_RECURRING = """
UPDATE RECURRING_TRANSACTIONS
SET CATEGORY_ID = :category_id,
    TITLE = :title,
    AMOUNT = :amount,
    TX_TYPE = :tx_type,
    PAYMENT_METHOD = :payment_method,
    FREQUENCY = :frequency,
    NEXT_DUE_DATE = :next_due_date,
    IS_ACTIVE = :is_active,
    NOTES = :notes
WHERE RECURRING_ID = :recurring_id AND USER_ID = :user_id
"""

SQL_DELETE_RECURRING = """
DELETE FROM RECURRING_TRANSACTIONS
WHERE RECURRING_ID = :recurring_id AND USER_ID = :user_id
"""
