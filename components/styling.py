"""Custom CSS and Light/Dark theme engine for EXPENZ."""

from __future__ import annotations

import streamlit as st


LIGHT_THEME = {
    "bg_primary": "#F8FAFC",
    "bg_card": "#FFFFFF",
    "bg_sidebar": "#0F172A",
    "text_primary": "#0F172A",
    "text_secondary": "#475569",
    "text_sidebar": "#F8FAFC",
    "border": "#E2E8F0",
    "shadow": "0 4px 20px rgba(15, 23, 42, 0.06)",
    "accent_navy": "#1E3A8A",
    "accent_purple": "#7C3AED",
    "accent_green": "#10B981",
    "plotly_template": "plotly_white",
    "chart_text": "#0F172A",
    "chart_grid": "#E2E8F0",
}

DARK_THEME = {
    "bg_primary": "#0B1120",
    "bg_card": "#131C31",
    "bg_sidebar": "#070B14",
    "text_primary": "#F1F5F9",
    "text_secondary": "#94A3B8",
    "text_sidebar": "#F8FAFC",
    "border": "#1E293B",
    "shadow": "0 6px 24px rgba(0, 0, 0, 0.35)",
    "accent_navy": "#3B82F6",
    "accent_purple": "#A78BFA",
    "accent_green": "#34D399",
    "plotly_template": "plotly_dark",
    "chart_text": "#F1F5F9",
    "chart_grid": "#1E293B",
}


def get_theme_tokens(theme_mode: str) -> dict[str, str]:
    """Return color tokens for light or dark mode."""
    return DARK_THEME if str(theme_mode).lower() == "dark" else LIGHT_THEME


def apply_custom_css(theme_mode: str = "light") -> None:
    """Inject modern fintech CSS styling into Streamlit."""
    t = get_theme_tokens(theme_mode)
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
        }}

        .stApp {{
            background-color: {t['bg_primary']};
            color: {t['text_primary']};
        }}

        [data-testid="stSidebar"] {{
            background: linear-gradient(180deg, {t['bg_sidebar']} 0%, #172554 100%);
            color: {t['text_sidebar']};
            border-right: 1px solid rgba(255,255,255,0.08);
        }}

        [data-testid="stSidebar"] * {{
            color: {t['text_sidebar']};
        }}

        [data-testid="stSidebar"] .stSelectbox div[data-baseweb="select"] > div,
        [data-testid="stSidebar"] .stTextInput input {{
            background-color: rgba(255, 255, 255, 0.08) !important;
            color: #FFFFFF !important;
            border-color: rgba(255, 255, 255, 0.18) !important;
        }}

        .expenz-hero {{
            background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 55%, #7C3AED 100%);
            color: #FFFFFF;
            padding: 24px 28px;
            border-radius: 18px;
            margin-bottom: 20px;
            box-shadow: 0 10px 30px rgba(30, 58, 138, 0.22);
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 16px;
        }}

        .expenz-card {{
            background-color: {t['bg_card']};
            color: {t['text_primary']};
            border: 1px solid {t['border']};
            border-radius: 16px;
            padding: 18px 20px;
            box-shadow: {t['shadow']};
            transition: transform 0.15s ease, box-shadow 0.15s ease;
        }}

        .expenz-kpi {{
            background-color: {t['bg_card']};
            border: 1px solid {t['border']};
            border-radius: 16px;
            padding: 16px 18px;
            box-shadow: {t['shadow']};
            margin-bottom: 12px;
            position: relative;
            overflow: hidden;
        }}

        .expenz-kpi-accent {{
            position: absolute;
            top: 0;
            left: 0;
            width: 100%;
            height: 4px;
        }}

        .expenz-kpi-label {{
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: {t['text_secondary']};
            margin-bottom: 6px;
        }}

        .expenz-kpi-value {{
            font-size: 1.5rem;
            font-weight: 800;
            color: {t['text_primary']};
            line-height: 1.2;
        }}

        .expenz-kpi-sub {{
            font-size: 0.78rem;
            margin-top: 6px;
            color: {t['text_secondary']};
        }}

        .expenz-badge {{
            display: inline-block;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 600;
        }}

        div[data-testid="stMetric"] {{
            background-color: {t['bg_card']};
            border: 1px solid {t['border']};
            border-radius: 14px;
            padding: 14px 16px;
            box-shadow: {t['shadow']};
        }}

        .stTabs [data-baseweb="tab-list"] {{
            gap: 8px;
        }}

        .stTabs [data-baseweb="tab"] {{
            border-radius: 10px;
            padding: 8px 16px;
            font-weight: 600;
        }}

        .stButton > button[kind="primary"] {{
            background: linear-gradient(135deg, #1E3A8A 0%, #7C3AED 100%);
            border: none;
            border-radius: 10px;
            font-weight: 600;
            color: #FFFFFF;
        }}

        .stButton > button {{
            border-radius: 10px;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
