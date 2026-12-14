"""Application configuration for EXPENZ."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

APP_NAME = "EXPENZ"
APP_SUBTITLE = "Smart Personal Finance & Expense Management System"
APP_VERSION = "1.0.0"

CURRENCY_SYMBOL = "₹"
CURRENCY_CODE = "INR"

# Paths
DATABASE_DIR = BASE_DIR / "database"
EXPORTS_DIR = BASE_DIR / "exports"
POWERBI_DIR = BASE_DIR / "powerbi"
DOCS_DIR = BASE_DIR / "docs"
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

# Database Configuration
# Oracle SQL is the primary configured database backend.
# Set EXPENZ_DB_BACKEND=sqlite explicitly when running with the local SQLite dev adapter.
DB_BACKEND: str = os.getenv("EXPENZ_DB_BACKEND", "oracle").strip().lower()

ORACLE_HOST: str = os.getenv("ORACLE_HOST", "localhost")
ORACLE_PORT: int = int(os.getenv("ORACLE_PORT", "1521"))
ORACLE_SERVICE_NAME: str = os.getenv("ORACLE_SERVICE_NAME", "XEPDB1")
ORACLE_USER: str = os.getenv("ORACLE_USER", "expenz_user")
ORACLE_PASSWORD: str = os.getenv("ORACLE_PASSWORD", "")
ORACLE_DSN: str = os.getenv(
    "ORACLE_DSN", f"{ORACLE_HOST}:{ORACLE_PORT}/{ORACLE_SERVICE_NAME}"
)

SQLITE_DB_PATH: Path = Path(
    os.getenv("SQLITE_DB_PATH", str(DATABASE_DIR / "expenz_dev.db"))
)

# Security
MIN_PASSWORD_LENGTH = 8
SESSION_TIMEOUT_MINUTES = 120

# Payment Methods
PAYMENT_METHODS: list[str] = [
    "Cash",
    "UPI",
    "Credit Card",
    "Debit Card",
    "Net Banking",
    "Other",
]

TRANSACTION_TYPES: list[str] = ["Expense", "Income"]

RECURRING_FREQUENCIES: list[str] = ["Daily", "Weekly", "Monthly", "Yearly"]

# Default Categories (13 standard categories + Income categories)
DEFAULT_CATEGORIES: list[dict[str, str]] = [
    {"name": "Food & Dining", "type": "Expense", "icon": "🍽️", "color": "#1E3A8A"},
    {"name": "Shopping", "type": "Expense", "icon": "🛍️", "color": "#7C3AED"},
    {"name": "Transportation", "type": "Expense", "icon": "🚗", "color": "#2563EB"},
    {"name": "Education", "type": "Expense", "icon": "🎓", "color": "#4F46E5"},
    {"name": "Entertainment", "type": "Expense", "icon": "🎬", "color": "#9333EA"},
    {"name": "Healthcare", "type": "Expense", "icon": "🩺", "color": "#10B981"},
    {"name": "Rent", "type": "Expense", "icon": "🏠", "color": "#0F172A"},
    {"name": "Bills & Utilities", "type": "Expense", "icon": "⚡", "color": "#0284C7"},
    {"name": "Travel", "type": "Expense", "icon": "✈️", "color": "#6366F1"},
    {"name": "Groceries", "type": "Expense", "icon": "🛒", "color": "#059669"},
    {"name": "Personal Care", "type": "Expense", "icon": "✨", "color": "#A855F7"},
    {"name": "Investments", "type": "Expense", "icon": "📈", "color": "#14B8A6"},
    {"name": "Other", "type": "Expense", "icon": "📦", "color": "#64748B"},
    # Standard Income Categories
    {"name": "Salary", "type": "Income", "icon": "💼", "color": "#10B981"},
    {"name": "Freelance", "type": "Income", "icon": "💻", "color": "#7C3AED"},
    {"name": "Investment Returns", "type": "Income", "icon": "🏦", "color": "#1E3A8A"},
    {"name": "Allowance / Gift", "type": "Income", "icon": "🎁", "color": "#059669"},
    {"name": "Other Income", "type": "Income", "icon": "💰", "color": "#3B82F6"},
]

# Budget Alert Thresholds (percentage consumed)
BUDGET_ALERT_THRESHOLDS = [
    (100.0, "exceeded", "Budget Exceeded", "error"),
    (90.0, "critical", "Critical Warning", "error"),
    (75.0, "warning", "Warning", "warning"),
    (50.0, "normal", "Normal Notification", "info"),
]

# Color Palette
PALETTE = {
    "navy_dark": "#0F172A",
    "navy": "#1E3A8A",
    "navy_soft": "#1E40AF",
    "purple": "#7C3AED",
    "purple_soft": "#8B5CF6",
    "green": "#10B981",
    "green_dark": "#059669",
    "amber": "#F59E0B",
    "red": "#EF4444",
    "white": "#FFFFFF",
    "slate_50": "#F8FAFC",
    "slate_100": "#F1F5F9",
    "slate_200": "#E2E8F0",
    "slate_500": "#64748B",
    "slate_700": "#334155",
    "slate_900": "#0F172A",
}
