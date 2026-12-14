"""Reusable card, KPI, alert, and empty-state UI components for EXPENZ."""

from __future__ import annotations

import html
import streamlit as st


def render_kpi_card(
    title: str,
    value: str,
    subtitle: str = "",
    accent_color: str = "#1E3A8A",
    icon: str = "💎",
    delta_color: str | None = None,
) -> None:
    """Render a styled fintech KPI card with top accent bar."""
    sub_style = f"color: {delta_color}; font-weight: 600;" if delta_color else ""
    st.markdown(
        f"""
        <div class="expenz-kpi">
            <div class="expenz-kpi-accent" style="background:{accent_color};"></div>
            <div class="expenz-kpi-label">{html.escape(icon)} {html.escape(title)}</div>
            <div class="expenz-kpi-value">{html.escape(value)}</div>
            <div class="expenz-kpi-sub" style="{sub_style}">{html.escape(subtitle)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_empty_state(title: str, message: str) -> None:
    """Render a clean SVG empty-state illustration card."""
    st.markdown(
        f"""
        <div class="expenz-card" style="text-align:center; padding:32px 24px; margin:12px 0;">
            <svg width="72" height="72" viewBox="0 0 72 72" fill="none" xmlns="http://www.w3.org/2000/svg" style="margin-bottom:12px;">
                <circle cx="36" cy="36" r="34" fill="#EEF2FF" stroke="#7C3AED" stroke-width="2" stroke-dasharray="4 4"/>
                <rect x="20" y="24" width="32" height="24" rx="5" fill="#1E3A8A"/>
                <path d="M26 36H46" stroke="#10B981" stroke-width="3" stroke-linecap="round"/>
                <circle cx="44" cy="36" r="3" fill="#FFFFFF"/>
            </svg>
            <h4 style="margin:0 0 6px 0;">{html.escape(title)}</h4>
            <p style="margin:0; opacity:0.75; font-size:0.92rem;">{html.escape(message)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_insight_card(title: str, detail: str, category: str = "info") -> None:
    """Render an analytical insight banner card."""
    color_map = {
        "positive": "#10B981",
        "warning": "#F59E0B",
        "critical": "#EF4444",
        "info": "#7C3AED",
    }
    border_col = color_map.get(category, "#7C3AED")
    st.markdown(
        f"""
        <div class="expenz-card" style="border-left: 5px solid {border_col}; margin-bottom:10px; padding:14px 18px;">
            <div style="font-weight:700; font-size:0.96rem; margin-bottom:4px;">{html.escape(title)}</div>
            <div style="font-size:0.88rem; opacity:0.85;">{html.escape(detail)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
