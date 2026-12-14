"""Main Overview Dashboard module for EXPENZ."""

from __future__ import annotations

import calendar
from datetime import date
from typing import Any

import pandas as pd
import streamlit as st

from components.cards import render_empty_state, render_kpi_card
from components.charts import (
    build_category_bar,
    build_category_donut,
    build_income_vs_expense_bar,
    build_spending_trend_line,
)
from modules.analytics import (
    compute_category_breakdown,
    compute_dashboard_kpis,
    compute_monthly_summary,
)
from modules.budgets import get_budget_alerts, get_budget_status
from modules.insights import generate_financial_insights
from modules.transactions import format_inr, get_transactions


def render_dashboard_page(user: dict[str, Any], theme_mode: str = "light") -> None:
    """Render the commercial-grade main overview dashboard."""
    user_id = int(user["user_id"])
    today = date.today()

    # Hero Welcome Banner
    st.markdown(
        f"""
        <div class="expenz-hero">
            <div>
                <div style="font-size:0.82rem; opacity:0.85; text-transform:uppercase; letter-spacing:0.06em;">Personal Finance Command Center</div>
                <div style="font-size:1.7rem; font-weight:800; margin-top:4px;">Welcome back, {user['full_name']} 👋</div>
                <div style="font-size:0.9rem; opacity:0.88; margin-top:2px;">Live overview for {calendar.month_name[today.month]} {today.year} · All figures computed in real time</div>
            </div>
            <div style="text-align:right;">
                <span style="background:rgba(255,255,255,0.16); padding:8px 14px; border-radius:999px; font-weight:600; font-size:0.85rem;">
                    Currency: INR (₹)
                </span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Month Selector for Monthly Summary / Budget Scope
    f_col1, f_col2, _ = st.columns([1, 1, 2])
    sel_month = f_col1.selectbox(
        "Dashboard Month",
        list(range(1, 13)),
        index=today.month - 1,
        format_func=lambda m: calendar.month_name[m],
        key="dash_month",
    )
    sel_year = f_col2.number_input(
        "Dashboard Year",
        min_value=2020,
        max_value=2050,
        value=today.year,
        key="dash_year",
    )

    kpis = compute_dashboard_kpis(user_id, sel_month, sel_year)
    alerts = get_budget_alerts(user_id, sel_month, sel_year)

    # Show Budget Alerts banner right on Dashboard
    if alerts:
        with st.expander(f"⚠️ Budget Alerts ({len(alerts)} active)", expanded=True):
            for a in alerts:
                if a["severity"] == "error":
                    st.error(a["message"])
                elif a["severity"] == "warning":
                    st.warning(a["message"])
                else:
                    st.info(a["message"])

    # 8 Required KPI Cards (2 rows of 4)
    r1c1, r1c2, r1c3, r1c4 = st.columns(4)
    with r1c1:
        render_kpi_card(
            "Total Balance",
            format_inr(kpis["total_balance"]),
            "Cumulative net position",
            accent_color="#1E3A8A",
            icon="💼",
        )
    with r1c2:
        render_kpi_card(
            "Total Income",
            format_inr(kpis["total_income"]),
            f"This month: {format_inr(kpis['month_income'])}",
            accent_color="#10B981",
            icon="📈",
            delta_color="#10B981",
        )
    with r1c3:
        render_kpi_card(
            "Total Expenses",
            format_inr(kpis["total_expenses"]),
            f"This month: {format_inr(kpis['month_expenses'])}",
            accent_color="#7C3AED",
            icon="💸",
        )
    with r1c4:
        render_kpi_card(
            "Total Savings",
            format_inr(kpis["total_savings"]),
            "Income minus expenses",
            accent_color="#059669",
            icon="🏦",
        )

    r2c1, r2c2, r2c3, r2c4 = st.columns(4)
    with r2c1:
        render_kpi_card(
            "Monthly Budget",
            format_inr(kpis["monthly_budget"]),
            f"{calendar.month_name[sel_month]} {sel_year}",
            accent_color="#0F172A",
            icon="🎯",
        )
    with r2c2:
        rem_color = "#EF4444" if kpis["remaining_budget"] < 0 else "#10B981"
        render_kpi_card(
            "Remaining Budget",
            format_inr(kpis["remaining_budget"]),
            "Available for this month" if kpis["remaining_budget"] >= 0 else "Over budget",
            accent_color=rem_color,
            icon="🛡️",
            delta_color=rem_color,
        )
    with r2c3:
        sr_color = "#10B981" if kpis["savings_rate"] >= 20 else "#F59E0B"
        render_kpi_card(
            "Savings Rate",
            f"{kpis['savings_rate']:.1f}%",
            "Target benchmark: 20%+",
            accent_color="#10B981",
            icon="📊",
            delta_color=sr_color,
        )
    with r2c4:
        chg = kpis["monthly_expense_change_pct"]
        chg_label = f"{chg:+.1f}%"
        chg_color = "#EF4444" if chg > 0 else "#10B981"
        render_kpi_card(
            "Monthly Expense Change",
            chg_label,
            f"vs prev month ({format_inr(kpis['prev_month_expenses'])})",
            accent_color="#7C3AED",
            icon="📉",
            delta_color=chg_color,
        )

    # Charts Section
    monthly_df = compute_monthly_summary(user_id)
    month_start = date(sel_year, sel_month, 1)
    month_end = date(sel_year, sel_month, calendar.monthrange(sel_year, sel_month)[1])
    cat_df = compute_category_breakdown(user_id, start_date=month_start, end_date=month_end)
    if cat_df.empty:
        cat_df = compute_category_breakdown(user_id)

    if monthly_df.empty:
        render_empty_state(
            "Your Dashboard is Ready for Data",
            "Head over to Transactions to log your first income/expense, or enable Demo Data from the login screen.",
        )
    else:
        c_left, c_right = st.columns(2)
        with c_left:
            st.plotly_chart(
                build_income_vs_expense_bar(monthly_df, theme_mode),
                use_container_width=True,
            )
        with c_right:
            st.plotly_chart(
                build_spending_trend_line(monthly_df, theme_mode),
                use_container_width=True,
            )

        c2_left, c2_right = st.columns(2)
        with c2_left:
            if not cat_df.empty:
                st.plotly_chart(
                    build_category_bar(cat_df, theme_mode),
                    use_container_width=True,
                )
        with c2_right:
            if not cat_df.empty:
                st.plotly_chart(
                    build_category_donut(cat_df, theme_mode),
                    use_container_width=True,
                )

    # Budget Utilization Progress Bars & Top Spending Categories
    b_col, t_col = st.columns(2)
    with b_col:
        st.markdown("### 🎯 Budget Utilization")
        b_statuses = get_budget_status(user_id, sel_month, sel_year)
        if not b_statuses:
            st.info("No budgets set for this month. Visit the Budgets page to set limits.")
        else:
            for b in b_statuses[:6]:
                st.markdown(
                    f"**{b['icon']} {b['category_name']}** — "
                    f"{format_inr(b['actual_spent'])} / {format_inr(b['budget_amount'])} (`{b['utilization_pct']:.1f}%`)"
                )
                st.progress(min(max(b["utilization_pct"] / 100.0, 0.0), 1.0))

    with t_col:
        st.markdown("### 🏆 Top Spending Categories")
        if cat_df.empty:
            st.info("No expense categories recorded yet.")
        else:
            top_disp = cat_df.head(6).copy()
            top_disp["Category"] = top_disp["category_icon"] + " " + top_disp["category_name"]
            top_disp["Spent (₹)"] = top_disp["total_spent"].map(format_inr)
            top_disp["Share"] = top_disp["share_pct"].map(lambda p: f"{p:.1f}%")
            st.dataframe(
                top_disp[["Category", "tx_count", "Spent (₹)", "Share"]].rename(
                    columns={"tx_count": "Txns"}
                ),
                use_container_width=True,
                hide_index=True,
            )

    # Monthly Financial Summary & Recent Transactions
    m_col, r_col = st.columns([1, 1.4])
    with m_col:
        st.markdown(f"### 📋 {calendar.month_name[sel_month]} {sel_year} Summary")
        net_month = kpis["month_income"] - kpis["month_expenses"]
        summary_df = pd.DataFrame(
            [
                {"Metric": "Month Income", "Value": format_inr(kpis["month_income"])},
                {"Metric": "Month Expenses", "Value": format_inr(kpis["month_expenses"])},
                {"Metric": "Net Monthly Savings", "Value": format_inr(net_month)},
                {"Metric": "Monthly Budget Cap", "Value": format_inr(kpis["monthly_budget"])},
                {"Metric": "Budget Remaining", "Value": format_inr(kpis["remaining_budget"])},
                {"Metric": "Savings Rate", "Value": f"{kpis['savings_rate']:.1f}%"},
            ]
        )
        st.dataframe(summary_df, use_container_width=True, hide_index=True)

        # Mini Quick Insights
        quick_ins = generate_financial_insights(user_id, sel_month, sel_year)
        if quick_ins:
            st.markdown("#### 💡 Quick Insight")
            st.info(f"**{quick_ins[0]['title']}** — {quick_ins[0]['detail']}")

    with r_col:
        st.markdown("### 🕒 Recent Transactions")
        recent = get_transactions(user_id, limit=8)
        if not recent:
            st.info("No recent transactions yet.")
        else:
            rec_df = pd.DataFrame(
                [
                    {
                        "Date": str(r["tx_date"])[:10],
                        "Category": f"{r['category_icon']} {r['category_name']}",
                        "Description": r["description"],
                        "Type": r["tx_type"],
                        "Amount (₹)": format_inr(r["amount"]),
                    }
                    for r in recent
                ]
            )
            st.dataframe(rec_df, use_container_width=True, hide_index=True)
