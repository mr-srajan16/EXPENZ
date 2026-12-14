"""Financial analytics engine (Pandas, NumPy, SQL) and Plotly Analytics UI for EXPENZ."""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from components.cards import render_empty_state
from components.charts import (
    build_category_bar,
    build_category_donut,
    build_income_vs_expense_bar,
    build_spending_trend_line,
    build_weekday_weekend_bar,
)
from database.connection import fetch_all, format_date_param
from modules.budgets import get_budget_status
from modules.transactions import format_inr, get_transactions_df


def compute_dashboard_kpis(
    user_id: int, target_month: int | None = None, target_year: int | None = None
) -> dict[str, Any]:
    """Compute the 8 core dashboard KPIs directly from database transactions & budgets."""
    today = date.today()
    m = int(target_month or today.month)
    y = int(target_year or today.year)

    df = get_transactions_df(user_id)
    if df.empty:
        budgets = get_budget_status(user_id, m, y)
        overall_b = next((b for b in budgets if b["category_id"] is None), None)
        monthly_budget = float(overall_b["budget_amount"]) if overall_b else 0.0
        return {
            "total_balance": 0.0,
            "total_income": 0.0,
            "total_expenses": 0.0,
            "total_savings": 0.0,
            "month_income": 0.0,
            "month_expenses": 0.0,
            "monthly_budget": monthly_budget,
            "remaining_budget": monthly_budget,
            "savings_rate": 0.0,
            "monthly_expense_change_pct": 0.0,
            "prev_month_expenses": 0.0,
        }

    total_income = float(df.loc[df["tx_type"] == "Income", "amount"].sum())
    total_expenses = float(df.loc[df["tx_type"] == "Expense", "amount"].sum())
    total_balance = total_income - total_expenses
    total_savings = total_balance

    df["year"] = df["tx_date"].dt.year
    df["month"] = df["tx_date"].dt.month

    cur_mask = (df["year"] == y) & (df["month"] == m)
    month_income = float(
        df.loc[cur_mask & (df["tx_type"] == "Income"), "amount"].sum()
    )
    month_expenses = float(
        df.loc[cur_mask & (df["tx_type"] == "Expense"), "amount"].sum()
    )

    prev_m = 12 if m == 1 else m - 1
    prev_y = y - 1 if m == 1 else y
    prev_mask = (df["year"] == prev_y) & (df["month"] == prev_m)
    prev_month_expenses = float(
        df.loc[prev_mask & (df["tx_type"] == "Expense"), "amount"].sum()
    )

    if prev_month_expenses > 0:
        expense_change_pct = round(
            ((month_expenses - prev_month_expenses) / prev_month_expenses) * 100.0, 2
        )
    else:
        expense_change_pct = 0.0

    # Savings rate based on selected month if income exists, else overall
    if month_income > 0:
        savings_rate = round(((month_income - month_expenses) / month_income) * 100.0, 2)
    elif total_income > 0:
        savings_rate = round(((total_income - total_expenses) / total_income) * 100.0, 2)
    else:
        savings_rate = 0.0

    budgets = get_budget_status(user_id, m, y)
    overall_b = next((b for b in budgets if b["category_id"] is None), None)
    if overall_b:
        monthly_budget = float(overall_b["budget_amount"])
        remaining_budget = float(overall_b["remaining_amount"])
    else:
        cat_budgets = [b for b in budgets if b["category_id"] is not None]
        monthly_budget = sum(float(b["budget_amount"]) for b in cat_budgets)
        remaining_budget = monthly_budget - month_expenses if monthly_budget > 0 else 0.0

    return {
        "total_balance": round(total_balance, 2),
        "total_income": round(total_income, 2),
        "total_expenses": round(total_expenses, 2),
        "total_savings": round(total_savings, 2),
        "month_income": round(month_income, 2),
        "month_expenses": round(month_expenses, 2),
        "monthly_budget": round(monthly_budget, 2),
        "remaining_budget": round(remaining_budget, 2),
        "savings_rate": savings_rate,
        "monthly_expense_change_pct": expense_change_pct,
        "prev_month_expenses": round(prev_month_expenses, 2),
    }


def compute_monthly_summary(
    user_id: int,
    start_date: date | None = None,
    end_date: date | None = None,
) -> pd.DataFrame:
    """Compute monthly income, expense, net savings, and savings rate using Pandas."""
    df = get_transactions_df(user_id, start_date=start_date, end_date=end_date)
    if df.empty:
        return pd.DataFrame(
            columns=["year_month", "income", "expense", "savings", "savings_rate"]
        )

    df["year_month"] = df["tx_date"].dt.to_period("M").astype(str)
    grouped = (
        df.pivot_table(
            index="year_month",
            columns="tx_type",
            values="amount",
            aggfunc="sum",
            fill_value=0.0,
        )
        .reset_index()
        .sort_values("year_month")
    )
    if "Income" not in grouped.columns:
        grouped["Income"] = 0.0
    if "Expense" not in grouped.columns:
        grouped["Expense"] = 0.0

    grouped = grouped.rename(columns={"Income": "income", "Expense": "expense"})
    grouped["savings"] = grouped["income"] - grouped["expense"]
    grouped["savings_rate"] = np.where(
        grouped["income"] > 0,
        np.round((grouped["savings"] / grouped["income"]) * 100.0, 2),
        0.0,
    )
    return grouped[["year_month", "income", "expense", "savings", "savings_rate"]]


def compute_yearly_summary(user_id: int) -> pd.DataFrame:
    """Compute year-over-year income, expense, and net savings."""
    df = get_transactions_df(user_id)
    if df.empty:
        return pd.DataFrame(columns=["year", "income", "expense", "savings", "tx_count"])
    df["year"] = df["tx_date"].dt.year
    piv = (
        df.pivot_table(
            index="year",
            columns="tx_type",
            values="amount",
            aggfunc="sum",
            fill_value=0.0,
        )
        .reset_index()
        .sort_values("year")
    )
    if "Income" not in piv.columns:
        piv["Income"] = 0.0
    if "Expense" not in piv.columns:
        piv["Expense"] = 0.0
    counts = df.groupby("year")["transaction_id"].count().reset_index(name="tx_count")
    piv = piv.rename(columns={"Income": "income", "Expense": "expense"})
    piv["savings"] = piv["income"] - piv["expense"]
    return piv.merge(counts, on="year")


def compute_category_breakdown(
    user_id: int,
    start_date: date | None = None,
    end_date: date | None = None,
    tx_type: str = "Expense",
) -> pd.DataFrame:
    """Compute category-wise totals and share percentages."""
    df = get_transactions_df(
        user_id, start_date=start_date, end_date=end_date, tx_type=tx_type
    )
    if df.empty:
        return pd.DataFrame(
            columns=[
                "category_id",
                "category_name",
                "category_icon",
                "color",
                "total_spent",
                "tx_count",
                "share_pct",
            ]
        )
    grouped = (
        df.groupby(["category_id", "category_name", "category_icon", "category_color"], as_index=False)
        .agg(total_spent=("amount", "sum"), tx_count=("transaction_id", "count"))
        .rename(columns={"category_color": "color"})
        .sort_values("total_spent", ascending=False)
    )
    grand_total = grouped["total_spent"].sum()
    grouped["share_pct"] = (
        np.round((grouped["total_spent"] / grand_total) * 100.0, 2)
        if grand_total > 0
        else 0.0
    )
    return grouped


def compute_weekday_vs_weekend(
    user_id: int,
    start_date: date | None = None,
    end_date: date | None = None,
) -> pd.DataFrame:
    """Compare Weekday (Mon-Fri) vs Weekend (Sat-Sun) expenses."""
    df = get_transactions_df(
        user_id, start_date=start_date, end_date=end_date, tx_type="Expense"
    )
    if df.empty:
        return pd.DataFrame(
            {
                "period_type": ["Weekday", "Weekend"],
                "total_spent": [0.0, 0.0],
                "avg_tx": [0.0, 0.0],
                "tx_count": [0, 0],
            }
        )
    df["period_type"] = np.where(df["tx_date"].dt.day_of_week >= 5, "Weekend", "Weekday")
    res = (
        df.groupby("period_type", as_index=False)
        .agg(
            total_spent=("amount", "sum"),
            avg_tx=("amount", "mean"),
            tx_count=("transaction_id", "count"),
        )
    )
    for p in ["Weekday", "Weekend"]:
        if p not in res["period_type"].values:
            res = pd.concat(
                [
                    res,
                    pd.DataFrame(
                        [{"period_type": p, "total_spent": 0.0, "avg_tx": 0.0, "tx_count": 0}]
                    ),
                ],
                ignore_index=True,
            )
    return res


def compute_advanced_metrics(
    user_id: int,
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict[str, Any]:
    """Compute highest/lowest spending months, averages, and financial health score."""
    monthly = compute_monthly_summary(user_id, start_date, end_date)
    df_exp = get_transactions_df(
        user_id, start_date=start_date, end_date=end_date, tx_type="Expense"
    )

    if monthly.empty:
        return {
            "highest_spending_month": ("N/A", 0.0),
            "lowest_spending_month": ("N/A", 0.0),
            "avg_daily_expense": 0.0,
            "avg_monthly_savings": 0.0,
            "avg_monthly_expense": 0.0,
            "avg_monthly_income": 0.0,
            "financial_health_score": 0,
            "health_grade": "No Data",
        }

    non_zero_exp = monthly[monthly["expense"] > 0]
    if not non_zero_exp.empty:
        max_row = non_zero_exp.loc[non_zero_exp["expense"].idxmax()]
        min_row = non_zero_exp.loc[non_zero_exp["expense"].idxmin()]
        highest_month = (str(max_row["year_month"]), float(max_row["expense"]))
        lowest_month = (str(min_row["year_month"]), float(min_row["expense"]))
    else:
        highest_month = ("N/A", 0.0)
        lowest_month = ("N/A", 0.0)

    if not df_exp.empty:
        min_dt = df_exp["tx_date"].min().date()
        max_dt = df_exp["tx_date"].max().date()
        span_days = max((max_dt - min_dt).days + 1, 1)
        avg_daily = float(df_exp["amount"].sum()) / span_days
    else:
        avg_daily = 0.0

    avg_m_savings = float(monthly["savings"].mean())
    avg_m_expense = float(monthly["expense"].mean())
    avg_m_income = float(monthly["income"].mean())

    # Financial Health Score (0-100) derived purely from real metrics
    # 50 pts from savings rate (target >= 30%), 30 pts from expense stability, 20 pts from budget adherence
    overall_savings_rate = (
        (monthly["savings"].sum() / monthly["income"].sum()) * 100.0
        if monthly["income"].sum() > 0
        else 0.0
    )
    savings_pts = min(max((overall_savings_rate / 30.0) * 50.0, 0.0), 50.0)

    if len(monthly) >= 2 and avg_m_expense > 0:
        cv = float(np.std(monthly["expense"]) / avg_m_expense)
        stability_pts = max(30.0 * (1.0 - min(cv, 1.0)), 5.0)
    else:
        stability_pts = 20.0

    today = date.today()
    budgets = get_budget_status(user_id, today.month, today.year)
    if budgets:
        exceeded = sum(1 for b in budgets if b["utilization_pct"] > 100)
        adherence_pts = max(20.0 * (1.0 - (exceeded / len(budgets))), 0.0)
    else:
        adherence_pts = 12.0

    score = int(round(min(max(savings_pts + stability_pts + adherence_pts, 0.0), 100.0)))
    if score >= 80:
        grade = "Excellent"
    elif score >= 60:
        grade = "Good"
    elif score >= 40:
        grade = "Fair"
    else:
        grade = "Needs Attention"

    return {
        "highest_spending_month": highest_month,
        "lowest_spending_month": lowest_month,
        "avg_daily_expense": round(avg_daily, 2),
        "avg_monthly_savings": round(avg_m_savings, 2),
        "avg_monthly_expense": round(avg_m_expense, 2),
        "avg_monthly_income": round(avg_m_income, 2),
        "financial_health_score": score,
        "health_grade": grade,
    }


def render_analytics_page(user: dict[str, Any], theme_mode: str = "light") -> None:
    """Render Financial Analytics page with custom date range and Plotly charts."""
    user_id = int(user["user_id"])
    st.markdown("## 📈 Financial Analytics")
    st.caption(
        "Deep-dive analysis powered by Pandas, NumPy, SQL, and interactive Plotly charts."
    )

    c1, c2 = st.columns(2)
    start_d = c1.date_input(
        "Start Date", value=date.today() - timedelta(days=180), key="ana_start"
    )
    end_d = c2.date_input("End Date", value=date.today(), key="ana_end")

    if start_d > end_d:
        st.error("Start Date cannot be after End Date.")
        return

    monthly_df = compute_monthly_summary(user_id, start_d, end_d)
    if monthly_df.empty:
        render_empty_state(
            "No Financial Data in Selected Range",
            "Add income or expense transactions (or widen the date range) to unlock analytics.",
        )
        return

    adv = compute_advanced_metrics(user_id, start_d, end_d)
    cat_df = compute_category_breakdown(user_id, start_d, end_d, "Expense")
    ww_df = compute_weekday_vs_weekend(user_id, start_d, end_d)
    yearly_df = compute_yearly_summary(user_id)

    # Top Statistical Indicators
    k1, k2, k3, k4 = st.columns(4)
    k1.metric(
        "Highest Spending Month",
        adv["highest_spending_month"][0],
        format_inr(adv["highest_spending_month"][1]),
    )
    k2.metric(
        "Lowest Spending Month",
        adv["lowest_spending_month"][0],
        format_inr(adv["lowest_spending_month"][1]),
    )
    k3.metric("Avg Daily Expense", format_inr(adv["avg_daily_expense"]))
    k4.metric(
        "Avg Monthly Savings",
        format_inr(adv["avg_monthly_savings"]),
        f"Health: {adv['financial_health_score']}/100 ({adv['health_grade']})",
    )

    # Financial Health Indicator Bar
    st.markdown("### 🩺 Financial Health Indicator")
    st.progress(adv["financial_health_score"] / 100.0)
    st.caption(
        f"Composite Health Score: **{adv['financial_health_score']}/100 ({adv['health_grade']})** — computed from savings rate, spending stability, and budget adherence."
    )

    # Charts Row 1
    ch1, ch2 = st.columns(2)
    with ch1:
        st.plotly_chart(
            build_income_vs_expense_bar(monthly_df, theme_mode),
            use_container_width=True,
        )
    with ch2:
        st.plotly_chart(
            build_spending_trend_line(monthly_df, theme_mode),
            use_container_width=True,
        )

    # Charts Row 2
    ch3, ch4 = st.columns(2)
    with ch3:
        if not cat_df.empty:
            st.plotly_chart(
                build_category_bar(cat_df, theme_mode),
                use_container_width=True,
            )
    with ch4:
        st.plotly_chart(
            build_weekday_weekend_bar(ww_df, theme_mode),
            use_container_width=True,
        )

    # Monthly & Yearly Comparison Tables
    tab_m, tab_y, tab_pm = st.tabs(
        ["📅 Monthly Breakdown", "📆 Yearly Comparison", "💳 Payment Method Split"]
    )
    with tab_m:
        disp_m = monthly_df.copy()
        disp_m["Income (₹)"] = disp_m["income"].map(format_inr)
        disp_m["Expense (₹)"] = disp_m["expense"].map(format_inr)
        disp_m["Savings (₹)"] = disp_m["savings"].map(format_inr)
        disp_m["Savings Rate (%)"] = disp_m["savings_rate"].map(lambda x: f"{x:.1f}%")
        st.dataframe(
            disp_m[["year_month", "Income (₹)", "Expense (₹)", "Savings (₹)", "Savings Rate (%)"]],
            use_container_width=True,
            hide_index=True,
        )

    with tab_y:
        if yearly_df.empty:
            st.info("No yearly summary available yet.")
        else:
            disp_y = yearly_df.copy()
            disp_y["Income (₹)"] = disp_y["income"].map(format_inr)
            disp_y["Expense (₹)"] = disp_y["expense"].map(format_inr)
            disp_y["Net Savings (₹)"] = disp_y["savings"].map(format_inr)
            st.dataframe(
                disp_y[["year", "tx_count", "Income (₹)", "Expense (₹)", "Net Savings (₹)"]],
                use_container_width=True,
                hide_index=True,
            )

    with tab_pm:
        df_exp = get_transactions_df(
            user_id, start_date=start_d, end_date=end_d, tx_type="Expense"
        )
        if df_exp.empty:
            st.info("No expenses in selected range.")
        else:
            pm = (
                df_exp.groupby("payment_method", as_index=False)
                .agg(total=("amount", "sum"), count=("transaction_id", "count"))
                .sort_values("total", ascending=False)
            )
            fig_pm = px.pie(
                pm,
                names="payment_method",
                values="total",
                hole=0.45,
                title="Expenses by Payment Method",
            )
            st.plotly_chart(fig_pm, use_container_width=True)


def render_calendar_page(user: dict[str, Any], theme_mode: str = "light") -> None:
    """Render Financial Calendar view showing daily cashflows across a month."""
    user_id = int(user["user_id"])
    st.markdown("## 📅 Financial Calendar")
    st.caption("Inspect day-by-day spending and income activity for any month.")

    today = date.today()
    c1, c2 = st.columns(2)
    sel_month = c1.selectbox(
        "Month",
        list(range(1, 13)),
        index=today.month - 1,
        format_func=lambda m: calendar.month_name[m],
        key="cal_month",
    )
    sel_year = c2.number_input(
        "Year", min_value=2020, max_value=2050, value=today.year, key="cal_year"
    )

    first_day = date(sel_year, sel_month, 1)
    last_day = date(sel_year, sel_month, calendar.monthrange(sel_year, sel_month)[1])
    df = get_transactions_df(user_id, start_date=first_day, end_date=last_day)

    if df.empty:
        render_empty_state(
            f"No Activity in {calendar.month_name[sel_month]} {sel_year}",
            "Transactions recorded for this month will appear on the daily calendar.",
        )
        return

    df["day"] = df["tx_date"].dt.day
    daily = (
        df.pivot_table(
            index="day",
            columns="tx_type",
            values="amount",
            aggfunc="sum",
            fill_value=0.0,
        )
        .reset_index()
    )
    if "Income" not in daily.columns:
        daily["Income"] = 0.0
    if "Expense" not in daily.columns:
        daily["Expense"] = 0.0

    daily_map = {
        int(row["day"]): (float(row["Income"]), float(row["Expense"]))
        for _, row in daily.iterrows()
    }

    # Build clean 7-column calendar grid
    cal = calendar.Calendar(firstweekday=0)
    weeks = cal.monthdayscalendar(sel_year, sel_month)
    day_headers = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    hdr_cols = st.columns(7)
    for idx, h in enumerate(day_headers):
        hdr_cols[idx].markdown(
            f"<div style='text-align:center; font-weight:700; font-size:0.85rem; padding:4px;'>{h}</div>",
            unsafe_allow_html=True,
        )

    for week in weeks:
        cols = st.columns(7)
        for idx, day_num in enumerate(week):
            with cols[idx]:
                if day_num == 0:
                    st.markdown(
                        "<div style='min-height:76px; opacity:0.25;'></div>",
                        unsafe_allow_html=True,
                    )
                else:
                    inc, exp = daily_map.get(day_num, (0.0, 0.0))
                    inc_html = (
                        f"<div style='color:#10B981; font-size:0.72rem;'>+{format_inr(inc, 0)}</div>"
                        if inc > 0
                        else ""
                    )
                    exp_html = (
                        f"<div style='color:#EF4444; font-size:0.72rem;'>-{format_inr(exp, 0)}</div>"
                        if exp > 0
                        else ""
                    )
                    st.markdown(
                        f"""
                        <div class="expenz-card" style="min-height:76px; padding:8px; margin-bottom:6px;">
                            <div style="font-weight:700; font-size:0.82rem;">{day_num}</div>
                            {inc_html}
                            {exp_html}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
