"""Sidebar navigation, theme switcher, notification center, and global search for EXPENZ."""

from __future__ import annotations

from typing import Any

import streamlit as st

import config
from database.connection import get_active_backend
from modules.budgets import get_budget_alerts
from modules.transactions import format_inr, get_transactions


NAV_PAGES = [
    "🏠 Dashboard",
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


def render_sidebar(user: dict[str, Any]) -> tuple[str, str]:
    """Render sidebar navigation, global search, notification center, and theme toggle."""
    user_id = int(user["user_id"])

    with st.sidebar:
        st.markdown(
            f"""
            <div style="padding:8px 4px 14px 4px; border-bottom:1px solid rgba(255,255,255,0.12); margin-bottom:14px;">
                <div style="font-size:1.55rem; font-weight:800; letter-spacing:0.04em;">💎 {config.APP_NAME}</div>
                <div style="font-size:0.74rem; opacity:0.75;">Personal Finance & Analytics</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # User Badge
        demo_pill = " · DEMO" if int(user.get("is_demo", 0)) == 1 else ""
        st.markdown(
            f"""
            <div style="background:rgba(255,255,255,0.08); border-radius:12px; padding:10px 12px; margin-bottom:14px;">
                <div style="font-weight:700; font-size:0.95rem;">{user['full_name']}</div>
                <div style="font-size:0.76rem; opacity:0.75;">@{user['username']}{demo_pill}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Navigation
        selected_page = st.radio(
            "Navigation",
            NAV_PAGES,
            key="nav_selected_page",
            label_visibility="collapsed",
        )

        st.divider()

        # Global Search
        global_q = st.text_input(
            "🔍 Global Search",
            placeholder="Search description or category...",
            key="sidebar_global_search",
        )
        if global_q and global_q.strip():
            hits = get_transactions(user_id, search_query=global_q.strip(), limit=5)
            if hits:
                st.caption(f"Top {len(hits)} match(es):")
                for h in hits:
                    st.caption(
                        f"• {str(h['tx_date'])[:10]} | {h['description']} ({format_inr(h['amount'])})"
                    )
            else:
                st.caption("No matching transactions.")

        # Notification Center
        alerts = get_budget_alerts(user_id)
        with st.expander(f"🔔 Notifications ({len(alerts)})", expanded=False):
            if not alerts:
                st.caption("All budgets are within healthy limits.")
            else:
                for a in alerts[:6]:
                    st.caption(f"• {a['message']}")

        # Academic Submission PDFs Quick Download
        pdf1_file = config.EXPORTS_DIR / "Srajan_Gupta_EXPENZ_Dataset_Proof_and_Metadata_Report.pdf"
        pdf2_file = config.EXPORTS_DIR / "Srajan_Gupta_EXPENZ_Academic_Project_Report.pdf"
        if pdf1_file.exists() or pdf2_file.exists():
            with st.expander("🎓 Submission PDFs", expanded=True):
                if pdf1_file.exists():
                    st.download_button(
                        "⬇️ Dataset Proof PDF",
                        data=pdf1_file.read_bytes(),
                        file_name=pdf1_file.name,
                        mime="application/pdf",
                        use_container_width=True,
                        key="sidebar_dl_pdf1",
                    )
                if pdf2_file.exists():
                    st.download_button(
                        "⬇️ Project Report PDF",
                        data=pdf2_file.read_bytes(),
                        file_name=pdf2_file.name,
                        mime="application/pdf",
                        use_container_width=True,
                        key="sidebar_dl_pdf2",
                    )

        # Theme Switcher
        current_theme = st.session_state.get(
            "theme_mode", user.get("preferred_theme", "light")
        )
        dark_on = st.toggle(
            "🌙 Dark Mode",
            value=(current_theme == "dark"),
            key="sidebar_theme_toggle",
        )
        theme_mode = "dark" if dark_on else "light"
        st.session_state["theme_mode"] = theme_mode

        # DB Backend Status Badge (never silent!)
        backend = get_active_backend()
        backend_label = (
            "Oracle SQL" if backend == "oracle" else "SQLite Dev Adapter"
        )
        st.caption(f"🗄️ DB: **{backend_label}** | Currency: **{config.CURRENCY_SYMBOL} INR**")

        if st.button("🚪 Logout", use_container_width=True):
            for k in list(st.session_state.keys()):
                if k not in {"theme_mode"}:
                    del st.session_state[k]
            st.rerun()

    return selected_page, theme_mode
