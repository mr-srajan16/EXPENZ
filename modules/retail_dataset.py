"""Ingestion, cleaning, auditing, and EDA aggregations for retail_customer_sales_dataset.csv."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

import config

RAW_RETAIL_CSV = config.BASE_DIR / "data" / "raw" / "retail_customer_sales_dataset.csv"
CLEAN_RETAIL_CSV = config.BASE_DIR / "data" / "processed" / "cleaned_retail_sales.csv"
RETURNED_AUDIT_CSV = config.BASE_DIR / "data" / "processed" / "returned_orders_audit.csv"


def _normalize_region(val: Any) -> str:
    s = str(val or "").strip().lower()
    if s.startswith("n"):
        return "North"
    if s.startswith("s"):
        return "South"
    if s.startswith("e"):
        return "East"
    if s.startswith("w"):
        return "West"
    return "Other"


def _normalize_gender(val: Any) -> str:
    s = str(val or "").strip().lower()
    if s.startswith("m"):
        return "Male"
    if s.startswith("f"):
        return "Female"
    return "Other"


def clean_and_audit_retail_dataset(
    raw_path: Path = RAW_RETAIL_CSV,
    clean_path: Path = CLEAN_RETAIL_CSV,
    returned_path: Path = RETURNED_AUDIT_CSV,
) -> dict[str, Any]:
    """Audit, clean, deduplicate, and aggregate the Indian retail customer sales dataset."""
    raw_df = pd.read_csv(raw_path)
    raw_rows = len(raw_df)
    raw_cols = len(raw_df.columns)
    exact_duplicates = int(raw_df.duplicated().sum())
    dup_txn_ids = int(raw_df["Transaction_ID"].duplicated().sum())

    null_counts_raw = {k: int(v) for k, v in raw_df.isna().sum().items() if v > 0}

    # Count non-ISO dates before mixed parsing
    iso_parsed = pd.to_datetime(raw_df["Order_Date"], format="%Y-%m-%d", errors="coerce")
    non_iso_dates = int(iso_parsed.isna().sum())

    # Deduplicate on primary key Transaction_ID
    df = raw_df.drop_duplicates(subset=["Transaction_ID"], keep="first").copy()
    unique_rows = len(df)

    # Parse Order_Date & Delivery_Date cleanly
    df["Order_Date_Parsed"] = pd.to_datetime(
        df["Order_Date"], format="mixed", dayfirst=True, errors="coerce"
    )
    df["Order_Date"] = df["Order_Date_Parsed"].dt.strftime("%Y-%m-%d")
    df["Year_Month"] = df["Order_Date_Parsed"].dt.to_period("M").astype(str)
    df["Date_Key"] = df["Order_Date_Parsed"].dt.strftime("%Y%m%d").astype(int)

    deliv_parsed = pd.to_datetime(
        df["Delivery_Date"], format="mixed", dayfirst=True, errors="coerce"
    )
    df["Delivery_Date"] = deliv_parsed.dt.strftime("%Y-%m-%d")

    # Standardize messy categorical casing
    df["Region"] = df["Region"].apply(_normalize_region)
    df["Gender"] = df["Gender"].apply(_normalize_gender)

    # Impute missing values cleanly
    df["Discount"] = df["Discount"].fillna(0.0).astype(float)
    df["Age"] = df["Age"].fillna(df["Age"].median()).round(0).astype(int)
    df["Income"] = df["Income"].fillna(df["Income"].median()).round(2)
    df["Customer_Rating"] = df["Customer_Rating"].fillna(df["Customer_Rating"].median()).round(1)
    df["Satisfaction_Level"] = df["Satisfaction_Level"].fillna("Medium")

    # Quarantine Returned == 'Yes' orders
    returned_df = df[df["Returned"] == "Yes"].copy()
    clean_df = df[df["Returned"] == "No"].copy()

    clean_path.parent.mkdir(parents=True, exist_ok=True)
    clean_df.drop(columns=["Order_Date_Parsed"]).to_csv(clean_path, index=False)
    returned_df.drop(columns=["Order_Date_Parsed"]).to_csv(returned_path, index=False)

    # Reconciled metrics on net completed orders (clean_df)
    total_orders = len(clean_df)
    net_sales = float(clean_df["Sales"].sum())
    total_cost = float(clean_df["Cost"].sum())
    total_profit = float(clean_df["Profit"].sum())
    profit_margin_pct = round((total_profit / net_sales) * 100.0, 2) if net_sales > 0 else 0.0
    total_units = int(clean_df["Quantity"].sum())
    aov = round(net_sales / total_orders, 2) if total_orders > 0 else 0.0
    gross_sales_est = float(
        (clean_df["Quantity"] * clean_df["Unit_Price"]).sum()
    )

    unique_customers = int(clean_df["Customer_ID"].nunique())
    unique_states = int(clean_df["State"].nunique())
    unique_cities = int(clean_df["City"].nunique())
    unique_products = int(clean_df["Product"].nunique())

    # Aggregations
    monthly_df = (
        clean_df.groupby("Year_Month", as_index=False)
        .agg(
            orders=("Transaction_ID", "count"),
            sales=("Sales", "sum"),
            cost=("Cost", "sum"),
            profit=("Profit", "sum"),
            units=("Quantity", "sum"),
        )
        .sort_values("Year_Month")
    )
    monthly_df["ma_3m"] = monthly_df["sales"].rolling(window=3, min_periods=1).mean()

    region_df = (
        clean_df.groupby("Region", as_index=False)
        .agg(
            orders=("Transaction_ID", "count"),
            sales=("Sales", "sum"),
            profit=("Profit", "sum"),
            units=("Quantity", "sum"),
        )
        .sort_values("sales", ascending=False)
    )
    region_df["share_pct"] = np.round((region_df["sales"] / net_sales) * 100.0, 2)
    region_df["margin_pct"] = np.round((region_df["profit"] / region_df["sales"]) * 100.0, 2)

    category_df = (
        clean_df.groupby("Product_Category", as_index=False)
        .agg(
            orders=("Transaction_ID", "count"),
            sales=("Sales", "sum"),
            profit=("Profit", "sum"),
            units=("Quantity", "sum"),
        )
        .sort_values("sales", ascending=False)
    )
    category_df["share_pct"] = np.round((category_df["sales"] / net_sales) * 100.0, 2)
    category_df["margin_pct"] = np.round((category_df["profit"] / category_df["sales"]) * 100.0, 2)

    product_df = (
        clean_df.groupby(["Product", "Product_Category"], as_index=False)
        .agg(
            orders=("Transaction_ID", "count"),
            sales=("Sales", "sum"),
            profit=("Profit", "sum"),
            units=("Quantity", "sum"),
        )
        .sort_values("sales", ascending=False)
    )

    payment_df = (
        clean_df.groupby("Payment_Method", as_index=False)
        .agg(
            orders=("Transaction_ID", "count"),
            sales=("Sales", "sum"),
            profit=("Profit", "sum"),
        )
        .sort_values("sales", ascending=False)
    )
    payment_df["share_pct"] = np.round((payment_df["sales"] / net_sales) * 100.0, 2)

    segment_df = (
        clean_df.groupby("Customer_Segment", as_index=False)
        .agg(
            orders=("Transaction_ID", "count"),
            sales=("Sales", "sum"),
            profit=("Profit", "sum"),
        )
        .sort_values("sales", ascending=False)
    )

    return {
        "raw_rows": raw_rows,
        "raw_cols": raw_cols,
        "exact_duplicates": exact_duplicates,
        "dup_txn_ids": dup_txn_ids,
        "non_iso_dates": non_iso_dates,
        "null_counts_raw": null_counts_raw,
        "unique_rows": unique_rows,
        "returned_count": len(returned_df),
        "total_orders": total_orders,
        "net_sales": round(net_sales, 2),
        "gross_sales_est": round(gross_sales_est, 2),
        "total_cost": round(total_cost, 2),
        "total_profit": round(total_profit, 2),
        "profit_margin_pct": profit_margin_pct,
        "total_units": total_units,
        "aov": aov,
        "unique_customers": unique_customers,
        "unique_states": unique_states,
        "unique_cities": unique_cities,
        "unique_products": unique_products,
        "date_min": str(clean_df["Order_Date"].min()),
        "date_max": str(clean_df["Order_Date"].max()),
        "clean_df": clean_df,
        "monthly_df": monthly_df,
        "region_df": region_df,
        "category_df": category_df,
        "product_df": product_df,
        "payment_df": payment_df,
        "segment_df": segment_df,
    }


def render_retail_dataset_page(theme_mode: str = "light") -> None:
    """Render interactive Retail Customer Sales Dataset Audit & EDA page."""
    import plotly.express as px
    import plotly.graph_objects as go
    import streamlit as st
    from components.styling import get_theme_tokens
    from modules.transactions import format_inr

    st.markdown("## 📦 Retail Customer Sales Dataset — Audit & EDA")
    st.caption(
        "Live ingestion, deduplication, return isolation, and 24-month exploratory analytics on `data/raw/retail_customer_sales_dataset.csv`."
    )

    if not RAW_RETAIL_CSV.exists():
        st.error(f"Dataset file not found at `{RAW_RETAIL_CSV}`.")
        return

    with st.spinner("Auditing and loading retail customer sales dataset..."):
        data = clean_and_audit_retail_dataset()

    t = get_theme_tokens(theme_mode)

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Raw -> Cleaned Orders", f"{data['total_orders']:,}", f"from {data['raw_rows']:,} raw")
    k2.metric("Net Sales Revenue", format_inr(data["net_sales"], 0))
    k3.metric("Total Net Profit", format_inr(data["total_profit"], 0), f"{data['profit_margin_pct']:.2f}% margin")
    k4.metric("Units Sold", f"{data['total_units']:,}", f"AOV {format_inr(data['aov'], 0)}")
    k5.metric("Removed Dups / Returns", f"{data['dup_txn_ids']} / {data['returned_count']}")

    c1, c2 = st.columns(2)
    with c1:
        fig_m = go.Figure()
        fig_m.add_trace(
            go.Bar(
                x=data["monthly_df"]["Year_Month"],
                y=data["monthly_df"]["sales"],
                name="Net Sales",
                marker_color="#2563EB",
            )
        )
        fig_m.add_trace(
            go.Scatter(
                x=data["monthly_df"]["Year_Month"],
                y=data["monthly_df"]["ma_3m"],
                name="3-Month Moving Avg",
                line=dict(color="#EF4444", width=2.5),
            )
        )
        fig_m.update_layout(
            title="Monthly Net Sales Trend & 3-Month Moving Average",
            template=t["plotly_template"],
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig_m, use_container_width=True)

    with c2:
        fig_r = px.pie(
            data["region_df"],
            names="Region",
            values="sales",
            hole=0.52,
            title="Revenue Share by Region",
            color_discrete_sequence=["#1E3A8A", "#7C3AED", "#10B981", "#F59E0B"],
        )
        fig_r.update_layout(
            template=t["plotly_template"],
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig_r, use_container_width=True)

    c3, c4 = st.columns(2)
    with c3:
        top10 = data["product_df"].head(10).sort_values("sales", ascending=True)
        fig_p = px.bar(
            top10,
            x="sales",
            y="Product",
            orientation="h",
            title="Top 10 Products by Net Revenue (₹)",
            color_discrete_sequence=["#2563EB"],
        )
        fig_p.update_layout(
            template=t["plotly_template"],
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig_p, use_container_width=True)

    with c4:
        fig_c = px.bar(
            data["category_df"],
            x="Product_Category",
            y="sales",
            color="Product_Category",
            title="Revenue by Product Category (₹)",
            color_discrete_sequence=["#1E3A8A", "#7C3AED", "#10B981", "#F59E0B", "#2563EB"],
        )
        fig_c.update_layout(
            template=t["plotly_template"],
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            showlegend=False,
        )
        st.plotly_chart(fig_c, use_container_width=True)

    st.markdown("### 🔍 Sample Cleaned Records (First 25)")
    st.dataframe(
        data["clean_df"].sort_values("Transaction_ID").head(25),
        use_container_width=True,
        hide_index=True,
    )
    st.download_button(
        "⬇️ Download Cleaned Retail Dataset CSV",
        data=CLEAN_RETAIL_CSV.read_bytes(),
        file_name="cleaned_retail_sales.csv",
        mime="text/csv",
    )
