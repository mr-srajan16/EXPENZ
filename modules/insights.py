"""Automated real-data Financial Insights engine for EXPENZ."""

from __future__ import annotations

from datetime import date
from typing import Any

import streamlit as st

from components.cards import render_empty_state, render_insight_card
from modules.analytics import (
    compute_category_breakdown,
    compute_dashboard_kpis,
    compute_weekday_vs_weekend,
)
from modules.budgets import get_budget_alerts
from modules.transactions import format_inr, get_transactions_df


def generate_financial_insights(
    user_id: int, target_month: int | None = None, target_year: int | None = None
) -> list[dict[str, str]]:
    """Generate factual, database-computed financial insights and saving suggestions."""
    today = date.today()
    m = int(target_month or today.month)
    y = int(target_year or today.year)
    prev_m = 12 if m == 1 else m - 1
    prev_y = y - 1 if m == 1 else y

    df = get_transactions_df(user_id)
    if df.empty:
        return []

    insights: list[dict[str, str]] = []
    df["year"] = df["tx_date"].dt.year
    df["month"] = df["tx_date"].dt.month

    cur_exp_df = df[(df["year"] == y) & (df["month"] == m) & (df["tx_type"] == "Expense")]
    prev_exp_df = df[
        (df["year"] == prev_y) & (df["month"] == prev_m) & (df["tx_type"] == "Expense")
    ]

    # 1. Top spending category (current month if available, else overall)
    scope_df = cur_exp_df if not cur_exp_df.empty else df[df["tx_type"] == "Expense"]
    if not scope_df.empty:
        by_cat = (
            scope_df.groupby("category_name")["amount"]
            .sum()
            .sort_values(ascending=False)
        )
        top_cat = str(by_cat.index[0])
        top_amt = float(by_cat.iloc[0])
        total_scope = float(by_cat.sum())
        share = (top_amt / total_scope) * 100.0 if total_scope > 0 else 0.0
        insights.append(
            {
                "title": f"{top_cat} is your highest spending category",
                "detail": f"You spent {format_inr(top_amt)} on {top_cat}, accounting for {share:.1f}% of your expenses.",
                "category": "info",
                "suggestion": f"Setting a dedicated category budget 10% below {format_inr(top_amt)} for {top_cat} can noticeably boost monthly savings.",
            }
        )

    # 2. Month-over-Month category shifts
    if not cur_exp_df.empty and not prev_exp_df.empty:
        cur_cat = cur_exp_df.groupby("category_name")["amount"].sum()
        prev_cat = prev_exp_df.groupby("category_name")["amount"].sum()
        for cat_name in cur_cat.index:
            if cat_name in prev_cat.index and prev_cat[cat_name] > 0:
                change_pct = ((cur_cat[cat_name] - prev_cat[cat_name]) / prev_cat[cat_name]) * 100.0
                if change_pct >= 15.0:
                    insights.append(
                        {
                            "title": f"Your {cat_name} expenses increased by {change_pct:.1f}% compared to last month",
                            "detail": f"Spent {format_inr(cur_cat[cat_name])} this month vs {format_inr(prev_cat[cat_name])} last month.",
                            "category": "warning",
                            "suggestion": f"Review recent {cat_name} transactions to identify avoidable spikes.",
                        }
                    )
                elif change_pct <= -15.0:
                    insights.append(
                        {
                            "title": f"Your {cat_name} expenses decreased by {abs(change_pct):.1f}%",
                            "detail": f"Down from {format_inr(prev_cat[cat_name])} last month to {format_inr(cur_cat[cat_name])} this month.",
                            "category": "positive",
                            "suggestion": f"Consider transferring the {format_inr(prev_cat[cat_name] - cur_cat[cat_name])} saved into one of your Savings Goals.",
                        }
                    )

    # 3. Savings rate insight
    kpis = compute_dashboard_kpis(user_id, m, y)
    if kpis["month_income"] > 0:
        sr = kpis["savings_rate"]
        if sr >= 20.0:
            insights.append(
                {
                    "title": f"You saved {sr:.1f}% of your income this month",
                    "detail": f"Income: {format_inr(kpis['month_income'])} | Expenses: {format_inr(kpis['month_expenses'])}.",
                    "category": "positive",
                    "suggestion": "Great discipline! Keep channeling surplus funds toward high-priority savings goals or investments.",
                }
            )
        elif sr >= 0:
            insights.append(
                {
                    "title": f"Your monthly savings rate is {sr:.1f}%",
                    "detail": f"Standard personal finance benchmarks recommend saving at least 20% of monthly income.",
                    "category": "warning",
                    "suggestion": f"Reducing discretionary expenses by {format_inr(max(kpis['month_income'] * 0.20 - (kpis['month_income'] - kpis['month_expenses']), 0))} would reach a 20% savings rate.",
                }
            )
        else:
            insights.append(
                {
                    "title": "Monthly expenses exceeded monthly income",
                    "detail": f"Deficit of {format_inr(abs(kpis['month_income'] - kpis['month_expenses']))} observed this month.",
                    "category": "critical",
                    "suggestion": "Pause non-essential categories and review recurring subscriptions immediately.",
                }
            )

    # 4. Budget alerts integration
    for alert in get_budget_alerts(user_id, m, y):
        if alert["level"] in {"exceeded", "critical"}:
            insights.append(
                {
                    "title": f"Budget Alert: {alert['scope']}",
                    "detail": alert["message"],
                    "category": "critical",
                    "suggestion": f"Restrict further {alert['scope']} spending until next month's budget cycle resets.",
                }
            )

    # 5. Weekday vs Weekend spending pattern
    ww = compute_weekday_vs_weekend(user_id)
    wkday = float(ww.loc[ww["period_type"] == "Weekday", "total_spent"].sum())
    wkend = float(ww.loc[ww["period_type"] == "Weekend", "total_spent"].sum())
    total_ww = wkday + wkend
    if total_ww > 0 and (wkend / total_ww) > 0.40:
        insights.append(
            {
                "title": f"High weekend spending concentration ({(wkend / total_ww) * 100:.1f}%)",
                "detail": f"Weekend spending totals {format_inr(wkend)} compared to {format_inr(wkday)} on weekdays.",
                "category": "info",
                "suggestion": "Setting a weekend cash/UPI allowance helps curb impulse dining and entertainment spends.",
            }
        )

    return insights


def render_insights_page(user: dict[str, Any]) -> None:
    """Render Financial Insights & Saving Suggestions page."""
    user_id = int(user["user_id"])
    st.markdown("## 💡 Financial Insights")
    st.caption(
        "Real-time analytical observations and practical saving recommendations computed strictly from your recorded database transactions."
    )

    insights = generate_financial_insights(user_id)
    if not insights:
        render_empty_state(
            "Not Enough Data for Insights Yet",
            "Record at least a few income and expense transactions to generate personalized financial insights.",
        )
        return

    st.markdown("### 📌 Key Findings")
    for ins in insights:
        render_insight_card(ins["title"], ins["detail"], ins["category"])

    st.markdown("### 💰 Actionable Saving Suggestions")
    for idx, ins in enumerate(insights, start=1):
        st.markdown(f"**{idx}.** {ins['suggestion']}")
