"""Interactive Plotly visualization builders for EXPENZ."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from components.styling import get_theme_tokens


def _apply_layout(fig: go.Figure, theme_mode: str, title: str = "") -> go.Figure:
    t = get_theme_tokens(theme_mode)
    fig.update_layout(
        template=t["plotly_template"],
        title=dict(text=title, font=dict(size=15, color=t["chart_text"])),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=t["chart_text"], family="Plus Jakarta Sans, sans-serif"),
        margin=dict(l=20, r=20, t=44, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig.update_xaxes(gridcolor=t["chart_grid"])
    fig.update_yaxes(gridcolor=t["chart_grid"])
    return fig


def build_income_vs_expense_bar(
    monthly_df: pd.DataFrame, theme_mode: str = "light"
) -> go.Figure:
    """Build a grouped bar chart comparing monthly Income vs Expense."""
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=monthly_df["year_month"],
            y=monthly_df["income"],
            name="Income",
            marker_color="#10B981",
            hovertemplate="Month: %{x}<br>Income: ₹%{y:,.2f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            x=monthly_df["year_month"],
            y=monthly_df["expense"],
            name="Expense",
            marker_color="#1E3A8A",
            hovertemplate="Month: %{x}<br>Expense: ₹%{y:,.2f}<extra></extra>",
        )
    )
    fig.update_layout(barmode="group", yaxis_title="Amount (₹)")
    return _apply_layout(fig, theme_mode, "Income vs Expense Comparison")


def build_spending_trend_line(
    monthly_df: pd.DataFrame, theme_mode: str = "light"
) -> go.Figure:
    """Build an area/line chart of monthly spending and net savings trend."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=monthly_df["year_month"],
            y=monthly_df["expense"],
            mode="lines+markers",
            name="Monthly Spending",
            line=dict(color="#7C3AED", width=3),
            fill="tozeroy",
            fillcolor="rgba(124, 58, 237, 0.14)",
            hovertemplate="Month: %{x}<br>Spent: ₹%{y:,.2f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=monthly_df["year_month"],
            y=monthly_df["savings"],
            mode="lines+markers",
            name="Net Savings",
            line=dict(color="#10B981", width=2.5, dash="dot"),
            hovertemplate="Month: %{x}<br>Savings: ₹%{y:,.2f}<extra></extra>",
        )
    )
    fig.update_layout(yaxis_title="Amount (₹)")
    return _apply_layout(fig, theme_mode, "Monthly Spending & Savings Trend")


def build_category_donut(
    cat_df: pd.DataFrame, theme_mode: str = "light"
) -> go.Figure:
    """Build an interactive donut chart for expense distribution."""
    colors = (
        cat_df["color"].tolist()
        if "color" in cat_df.columns
        else ["#1E3A8A", "#7C3AED", "#10B981", "#2563EB", "#8B5CF6", "#059669"]
    )
    fig = go.Figure(
        data=[
            go.Pie(
                labels=cat_df["category_name"],
                values=cat_df["total_spent"],
                hole=0.56,
                marker=dict(colors=colors),
                textinfo="percent+label",
                hovertemplate="%{label}<br>Spent: ₹%{value:,.2f} (%{percent})<extra></extra>",
            )
        ]
    )
    return _apply_layout(fig, theme_mode, "Expense Distribution by Category")


def build_category_bar(
    cat_df: pd.DataFrame, theme_mode: str = "light"
) -> go.Figure:
    """Build a horizontal bar chart of category-wise spending."""
    sorted_df = cat_df.sort_values("total_spent", ascending=True)
    fig = px.bar(
        sorted_df,
        x="total_spent",
        y="category_name",
        orientation="h",
        color="total_spent",
        color_continuous_scale=["#8B5CF6", "#1E3A8A"],
        labels={"total_spent": "Total Spent (₹)", "category_name": "Category"},
    )
    fig.update_traces(
        hovertemplate="%{y}<br>Spent: ₹%{x:,.2f}<extra></extra>"
    )
    fig.update_coloraxes(showscale=False)
    return _apply_layout(fig, theme_mode, "Category-Wise Spending Breakdown")


def build_weekday_weekend_bar(
    ww_df: pd.DataFrame, theme_mode: str = "light"
) -> go.Figure:
    """Build a comparison chart for Weekday vs Weekend spending."""
    fig = px.bar(
        ww_df,
        x="period_type",
        y="total_spent",
        color="period_type",
        color_discrete_map={"Weekday": "#1E3A8A", "Weekend": "#7C3AED"},
        text_auto=".2s",
        labels={"period_type": "Day Type", "total_spent": "Total Spent (₹)"},
    )
    fig.update_traces(
        hovertemplate="%{x}<br>Spent: ₹%{y:,.2f}<extra></extra>"
    )
    return _apply_layout(fig, theme_mode, "Weekday vs Weekend Spending")
