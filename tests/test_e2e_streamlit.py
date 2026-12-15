"""Streamlit AppTest end-to-end UI smoke tests for EXPENZ."""

from __future__ import annotations

from pathlib import Path
from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


def test_streamlit_app_auth_and_demo_navigation(isolated_test_db):
    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    assert not at.exception

    # Click 1-Click Demo Mode button
    demo_btn = next(
        b for b in at.button if "Demo Mode" in b.label
    )
    demo_btn.click().run()
    assert not at.exception

    # Verify Dashboard rendered and sidebar navigation exists
    assert "user" in at.session_state
    assert at.session_state["user"]["full_name"] == "Srajan Gupta"

    # Navigate across core pages to verify zero exceptions
    pages_to_check = [
        "💳 Transactions",
        "🏷️ Categories",
        "🎯 Budgets",
        "📈 Analytics",
        "🏦 Savings Goals",
        "🔁 Recurring",
        "💡 Insights",
        "📅 Financial Calendar",
        "📤 Import & Export",
        "📊 Power BI Hub",
        "📦 Retail Dataset EDA",
        "👤 Profile & Settings",
    ]
    for page in pages_to_check:
        at.sidebar.radio[0].set_value(page).run()
        assert not at.exception, f"Exception on page {page}: {at.exception}"
