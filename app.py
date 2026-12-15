"""EXPENZ — Smart Personal Finance & Expense Management System (Streamlit Entrypoint)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import streamlit as st

import config
from components.sidebar import render_sidebar
from components.styling import apply_custom_css
from database.connection import (
    ensure_schema_initialized,
    get_active_backend,
    get_configured_backend,
    set_active_backend,
    test_connection,
)
from modules.analytics import render_analytics_page, render_calendar_page
from modules.authentication import (
    authenticate_user,
    change_password,
    is_session_valid,
    register_user,
    update_user_profile,
)
from modules.budgets import render_budgets_page
from modules.categories import render_categories_page
from modules.dashboard import render_dashboard_page
from modules.demo import DEMO_PASSWORD, DEMO_USERNAME, ensure_demo_user
from modules.insights import render_insights_page
from modules.recurring import process_due_recurring_transactions, render_recurring_page
from modules.reports import render_reports_page
from modules.retail_dataset import render_retail_dataset_page
from modules.savings import render_savings_page
from modules.transactions import format_inr, render_transactions_page
from powerbi.export_datasets import export_powerbi_csvs, fetch_powerbi_datasets

st.set_page_config(
    page_title=f"{config.APP_NAME} — Personal Finance & Expense Management",
    page_icon="💎",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _sync_runtime_backend() -> tuple[bool, str]:
    """Ensure active database backend is respected and verify connectivity."""
    chosen = st.session_state.get("runtime_db_backend")
    if chosen in {"oracle", "sqlite"}:
        set_active_backend(chosen)

    ok, msg = test_connection()
    if ok:
        ensure_schema_initialized()
    return ok, msg


def _render_db_connection_gate(error_msg: str) -> None:
    """Display clear Oracle connection guidance and explicit SQLite dev adapter switch."""
    st.markdown(
        f"""
        <div class="expenz-hero">
            <div>
                <div style="font-size:1.75rem; font-weight:800;">💎 {config.APP_NAME}</div>
                <div style="opacity:0.9;">{config.APP_SUBTITLE}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.error(f"Primary Database Connection Unavailable ({get_configured_backend().upper()}): {error_msg}")
    st.markdown(
        f"""
        ### 🔧 Oracle SQL Configuration
        EXPENZ is configured to connect to **Oracle SQL** (`{config.ORACLE_DSN}`, user `{config.ORACLE_USER}`).
        - Ensure your Oracle Database service is running and `.env` contains valid `ORACLE_USER`, `ORACLE_PASSWORD`, and `ORACLE_DSN`.
        - Run `database/schema.sql` or allow EXPENZ to initialize tables automatically on first connection.
        """
    )
    c1, c2 = st.columns(2)
    if c1.button("🔄 Retry Oracle SQL Connection", type="primary", use_container_width=True):
        st.session_state["runtime_db_backend"] = "oracle"
        st.rerun()
    if c2.button("🧪 Use Local SQLite Development Adapter", use_container_width=True):
        st.session_state["runtime_db_backend"] = "sqlite"
        st.rerun()


def _render_auth_screen() -> None:
    """Render modern fintech Login / Register / Demo Mode authentication screen."""
    st.markdown(
        f"""
        <div class="expenz-hero">
            <div>
                <div style="font-size:0.8rem; opacity:0.85; letter-spacing:0.08em; text-transform:uppercase;">B.Tech Data Analytics Project</div>
                <div style="font-size:2rem; font-weight:800; margin-top:4px;">💎 {config.APP_NAME}</div>
                <div style="font-size:0.98rem; opacity:0.92;">{config.APP_SUBTITLE}</div>
            </div>
            <div style="text-align:right;">
                <div style="font-size:0.82rem; opacity:0.85;">Active Backend</div>
                <div style="font-weight:700; font-size:0.95rem;">{"Oracle SQL" if get_active_backend() == "oracle" else "SQLite Dev Adapter"}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_left, col_right = st.columns([1.15, 1])

    with col_left:
        tab_login, tab_register = st.tabs(["🔐 Sign In", "📝 Create Account"])

        with tab_login:
            with st.form("login_form"):
                identifier = st.text_input(
                    "Username or Email", placeholder="Enter your username or email"
                )
                password = st.text_input(
                    "Password", type="password", placeholder="Enter your password"
                )
                submit_login = st.form_submit_button(
                    "Sign In to EXPENZ", type="primary", use_container_width=True
                )
                if submit_login:
                    ok, msg, user = authenticate_user(identifier, password)
                    if ok and user:
                        st.session_state["user"] = user
                        st.session_state["login_timestamp"] = datetime.now().isoformat()
                        st.session_state["theme_mode"] = user.get("preferred_theme", "light")
                        process_due_recurring_transactions(int(user["user_id"]))
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

        with tab_register:
            with st.form("register_form"):
                r_username = st.text_input(
                    "Username", placeholder="e.g., srajan_k"
                )
                r_fullname = st.text_input(
                    "Full Name", placeholder="e.g., Srajan Sharma"
                )
                r_email = st.text_input(
                    "Email Address", placeholder="e.g., srajan@example.com"
                )
                r_goal = st.number_input(
                    f"Monthly Income Goal ({config.CURRENCY_SYMBOL})",
                    min_value=0.0,
                    step=5000.0,
                    value=50000.0,
                )
                r_pw = st.text_input(
                    "Password (min 8 chars)", type="password"
                )
                r_pw2 = st.text_input("Confirm Password", type="password")
                submit_reg = st.form_submit_button(
                    "Create Personal Account", type="primary", use_container_width=True
                )
                if submit_reg:
                    if r_pw != r_pw2:
                        st.error("Passwords do not match.")
                    else:
                        ok, msg, user = register_user(
                            username=r_username,
                            full_name=r_fullname,
                            email=r_email,
                            password=r_pw,
                            monthly_income_goal=r_goal,
                        )
                        if ok and user:
                            st.session_state["user"] = user
                            st.session_state["login_timestamp"] = datetime.now().isoformat()
                            st.session_state["theme_mode"] = "light"
                            st.success("Account created! Welcome to EXPENZ.")
                            st.rerun()
                        else:
                            st.error(msg)

    with col_right:
        st.markdown(
            """
            <div class="expenz-card">
                <h3 style="margin-top:0;">🚀 Instant Commercial Demo Mode</h3>
                <p style="font-size:0.92rem; opacity:0.85;">
                    Explore EXPENZ immediately with a realistic 4-month Indian personal finance dataset (₹),
                    including active budgets, alert thresholds, savings goals, and recurring rules.
                </p>
                <ul style="font-size:0.88rem; opacity:0.85;">
                    <li>100% isolated demo user account</li>
                    <li>Real database transactions & live Pandas/Plotly analytics</li>
                    <li>Ready for PDF, Excel & Power BI exports</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.write("")
        if st.button(
            "✨ Launch Demo Mode (1-Click)", type="primary", use_container_width=True
        ):
            with st.spinner("Preparing live demo dataset..."):
                demo_user = ensure_demo_user()
                st.session_state["user"] = demo_user
                st.session_state["login_timestamp"] = datetime.now().isoformat()
                st.session_state["theme_mode"] = demo_user.get("preferred_theme", "light")
                process_due_recurring_transactions(int(demo_user["user_id"]))
                st.rerun()
        st.caption(f"Demo credentials: `{DEMO_USERNAME}` / `{DEMO_PASSWORD}`")


def _render_powerbi_hub_page(user: dict[str, Any]) -> None:
    """Render Power BI integration hub with live SQL view previews and dataset export."""
    user_id = int(user["user_id"])
    st.markdown("## 📊 Microsoft Power BI Integration Hub")
    st.caption(
        "Inspect the 5 normalized analytical SQL views from your live database and export datasets or copy DAX measures for Power BI Desktop."
    )

    with st.spinner("Querying live Power BI analytical views..."):
        datasets = fetch_powerbi_datasets(user_id)

    c1, c2 = st.columns([1.2, 2])
    if c1.button("📦 Export All 5 Power BI Datasets (CSV)", type="primary"):
        written = export_powerbi_csvs(user_id)
        st.success(
            f"Exported {len(written)} live datasets to `{config.EXPORTS_DIR / 'powerbi'}`."
        )
    c2.info(
        "For direct Oracle SQL connectivity, point Power BI Desktop to your Oracle instance and load the views from `powerbi/sql_views.sql`."
    )

    tab_names = [
        "1. Transactions",
        "2. Monthly Trends",
        "3. Category Expenses",
        "4. Budget Utilization",
        "5. Savings Goals",
        "📐 DAX & Setup Guide",
    ]
    tabs = st.tabs(tab_names)
    keys = [
        "transactions_dataset",
        "monthly_income_expense_dataset",
        "category_expense_dataset",
        "budget_utilization_dataset",
        "savings_dataset",
    ]
    for tab, key in zip(tabs[:5], keys):
        with tab:
            df = datasets[key]
            if df.empty:
                st.info("No records yet in this analytical view.")
            else:
                st.caption(f"Rows: {len(df)}")
                st.dataframe(df, use_container_width=True, hide_index=True)
                st.download_button(
                    f"⬇️ Download {key}.csv",
                    data=df.to_csv(index=False).encode("utf-8"),
                    file_name=f"{key}.csv",
                    mime="text/csv",
                    key=f"dl_pbi_{key}",
                )

    with tabs[5]:
        dax_path = config.POWERBI_DIR / "dax_measures.md"
        guide_path = config.POWERBI_DIR / "setup_guide.md"
        if guide_path.exists():
            st.markdown(guide_path.read_text(encoding="utf-8"))
        if dax_path.exists():
            with st.expander("📐 View DAX Measures Reference", expanded=False):
                st.markdown(dax_path.read_text(encoding="utf-8"))


def _render_profile_page(user: dict[str, Any]) -> None:
    """Render User Profile, Password Change, and Backend Settings page."""
    user_id = int(user["user_id"])
    st.markdown("## 👤 User Profile & Settings")
    st.caption("Manage your personal profile, security credentials, and theme preference.")

    c_prof, c_sec = st.columns(2)

    with c_prof:
        st.markdown("### Profile Information")
        with st.form("update_profile_form"):
            st.text_input("Username", value=user["username"], disabled=True)
            full_name = st.text_input("Full Name", value=user["full_name"])
            email = st.text_input("Email", value=user["email"])
            income_goal = st.number_input(
                f"Monthly Income Goal ({config.CURRENCY_SYMBOL})",
                min_value=0.0,
                value=float(user.get("monthly_income_goal", 0.0)),
                step=1000.0,
            )
            theme_pref = st.selectbox(
                "Preferred Theme",
                ["light", "dark"],
                index=0 if user.get("preferred_theme", "light") == "light" else 1,
            )
            if st.form_submit_button("Save Profile", type="primary"):
                ok, msg, updated = update_user_profile(
                    user_id, full_name, email, income_goal, theme_pref
                )
                if ok and updated:
                    st.session_state["user"] = updated
                    st.session_state["theme_mode"] = updated["preferred_theme"]
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

    with c_sec:
        st.markdown("### Security & Change Password")
        with st.form("change_pw_form", clear_on_submit=True):
            cur_pw = st.text_input("Current Password", type="password")
            new_pw = st.text_input("New Password (min 8 chars)", type="password")
            conf_pw = st.text_input("Confirm New Password", type="password")
            if st.form_submit_button("Update Password", type="primary"):
                if new_pw != conf_pw:
                    st.error("New passwords do not match.")
                else:
                    ok, msg = change_password(user_id, cur_pw, new_pw)
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)

        st.divider()
        st.markdown("### 🗄️ Database Connection Info")
        st.info(
            f"Configured Default: **{get_configured_backend().upper()}** | "
            f"Active Session Backend: **{get_active_backend().upper()}**"
        )
        if get_active_backend() == "sqlite":
            if st.button("Switch Session Back to Oracle SQL"):
                st.session_state["runtime_db_backend"] = "oracle"
                st.rerun()


def main() -> None:
    """Main Streamlit execution flow."""
    theme_mode = st.session_state.get("theme_mode", "light")
    apply_custom_css(theme_mode)

    db_ok, db_msg = _sync_runtime_backend()
    if not db_ok:
        _render_db_connection_gate(db_msg)
        return

    if not is_session_valid(st.session_state):
        if "user" in st.session_state:
            st.session_state.pop("user", None)
        _render_auth_screen()
        return

    user = st.session_state["user"]
    selected_page, theme_mode = render_sidebar(user)
    apply_custom_css(theme_mode)

    if selected_page == "🏠 Dashboard":
        render_dashboard_page(user, theme_mode)
    elif selected_page == "💳 Transactions":
        render_transactions_page(user)
    elif selected_page == "🏷️ Categories":
        render_categories_page(user)
    elif selected_page == "🎯 Budgets":
        render_budgets_page(user)
    elif selected_page == "📈 Analytics":
        render_analytics_page(user, theme_mode)
    elif selected_page == "🏦 Savings Goals":
        render_savings_page(user)
    elif selected_page == "🔁 Recurring":
        render_recurring_page(user)
    elif selected_page == "💡 Insights":
        render_insights_page(user)
    elif selected_page == "📅 Financial Calendar":
        render_calendar_page(user, theme_mode)
    elif selected_page == "📤 Import & Export":
        render_reports_page(user)
    elif selected_page == "📊 Power BI Hub":
        _render_powerbi_hub_page(user)
    elif selected_page == "📦 Retail Dataset EDA":
        render_retail_dataset_page(theme_mode)
    elif selected_page == "👤 Profile & Settings":
        _render_profile_page(user)


if __name__ == "__main__":
    main()
