"""Category management logic and Streamlit UI for EXPENZ."""

from __future__ import annotations

import re
from typing import Any

import streamlit as st

import config
from database.connection import execute_insert, execute_query, fetch_all, fetch_one
from database.queries import (
    SQL_DELETE_CATEGORY,
    SQL_GET_CATEGORIES,
    SQL_INSERT_CATEGORY,
    SQL_UPDATE_CATEGORY,
)

HEX_COLOR_REGEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
SUGGESTED_ICONS = [
    "🍽️", "🛍️", "🚗", "🎓", "🎬", "🩺", "🏠", "⚡",
    "✈️", "🛒", "✨", "📈", "📦", "💼", "💻", "🏦",
    "🎁", "💰", "☕", "📱", "🏋️", "🐾", "🎵", "📚",
]


def get_categories(
    user_id: int, category_type: str | None = None
) -> list[dict[str, Any]]:
    """Fetch all categories belonging to a user, optionally filtered by type."""
    rows = fetch_all(SQL_GET_CATEGORIES, {"user_id": int(user_id)})
    if category_type:
        rows = [r for r in rows if r["category_type"] == category_type]
    return rows


def get_category_by_id(user_id: int, category_id: int) -> dict[str, Any] | None:
    """Fetch a single category ensuring user isolation."""
    return fetch_one(
        """
        SELECT CATEGORY_ID, USER_ID, CATEGORY_NAME, CATEGORY_TYPE, ICON, COLOR, IS_DEFAULT
        FROM CATEGORIES
        WHERE CATEGORY_ID = :category_id AND USER_ID = :user_id
        """,
        {"category_id": int(category_id), "user_id": int(user_id)},
    )


def get_or_create_category(
    user_id: int, category_name: str, category_type: str
) -> dict[str, Any]:
    """Return matching category for user+type or create a custom one cleanly."""
    clean_name = category_name.strip()
    existing = fetch_one(
        """
        SELECT CATEGORY_ID, USER_ID, CATEGORY_NAME, CATEGORY_TYPE, ICON, COLOR, IS_DEFAULT
        FROM CATEGORIES
        WHERE USER_ID = :user_id
          AND LOWER(CATEGORY_NAME) = LOWER(:category_name)
          AND CATEGORY_TYPE = :category_type
        """,
        {
            "user_id": int(user_id),
            "category_name": clean_name,
            "category_type": category_type,
        },
    )
    if existing:
        return existing
    ok, _, cat = add_category(
        user_id=user_id,
        category_name=clean_name,
        category_type=category_type,
        icon="📦" if category_type == "Expense" else "💰",
        color="#7C3AED" if category_type == "Expense" else "#10B981",
    )
    if not ok or cat is None:
        raise ValueError(f"Could not create category '{clean_name}'")
    return cat


def add_category(
    user_id: int,
    category_name: str,
    category_type: str,
    icon: str = "📦",
    color: str = "#1E3A8A",
) -> tuple[bool, str, dict[str, Any] | None]:
    """Add a custom category for the user."""
    name_clean = category_name.strip()
    if len(name_clean) < 2 or len(name_clean) > 80:
        return False, "Category name must be between 2 and 80 characters.", None
    if category_type not in config.TRANSACTION_TYPES:
        return False, "Category type must be Expense or Income.", None
    if not HEX_COLOR_REGEX.match(color.strip()):
        color = "#1E3A8A"

    dup = fetch_one(
        """
        SELECT CATEGORY_ID FROM CATEGORIES
        WHERE USER_ID = :user_id
          AND LOWER(CATEGORY_NAME) = LOWER(:category_name)
          AND CATEGORY_TYPE = :category_type
        """,
        {
            "user_id": int(user_id),
            "category_name": name_clean,
            "category_type": category_type,
        },
    )
    if dup:
        return False, f"Category '{name_clean}' ({category_type}) already exists.", None

    cat_id = execute_insert(
        SQL_INSERT_CATEGORY,
        {
            "user_id": int(user_id),
            "category_name": name_clean,
            "category_type": category_type,
            "icon": (icon or "📦").strip(),
            "color": color.strip(),
            "is_default": 0,
        },
        id_column="CATEGORY_ID",
    )
    return True, f"Category '{name_clean}' added.", get_category_by_id(user_id, cat_id)


def update_category(
    user_id: int,
    category_id: int,
    category_name: str,
    category_type: str,
    icon: str,
    color: str,
) -> tuple[bool, str]:
    """Update an existing category belonging to the user."""
    existing = get_category_by_id(user_id, category_id)
    if not existing:
        return False, "Category not found."

    name_clean = category_name.strip()
    if len(name_clean) < 2 or len(name_clean) > 80:
        return False, "Category name must be between 2 and 80 characters."
    if category_type not in config.TRANSACTION_TYPES:
        return False, "Invalid category type."
    if not HEX_COLOR_REGEX.match(color.strip()):
        color = existing["color"]

    dup = fetch_one(
        """
        SELECT CATEGORY_ID FROM CATEGORIES
        WHERE USER_ID = :user_id
          AND LOWER(CATEGORY_NAME) = LOWER(:category_name)
          AND CATEGORY_TYPE = :category_type
          AND CATEGORY_ID != :category_id
        """,
        {
            "user_id": int(user_id),
            "category_name": name_clean,
            "category_type": category_type,
            "category_id": int(category_id),
        },
    )
    if dup:
        return False, f"Another {category_type} category named '{name_clean}' already exists."

    execute_query(
        SQL_UPDATE_CATEGORY,
        {
            "category_id": int(category_id),
            "user_id": int(user_id),
            "category_name": name_clean,
            "category_type": category_type,
            "icon": (icon or existing["icon"]).strip(),
            "color": color.strip(),
        },
    )
    return True, f"Category '{name_clean}' updated."


def delete_category(user_id: int, category_id: int) -> tuple[bool, str]:
    """Delete an unused category belonging to the user."""
    existing = get_category_by_id(user_id, category_id)
    if not existing:
        return False, "Category not found."

    tx_ref = fetch_one(
        "SELECT COUNT(*) AS CNT FROM TRANSACTIONS WHERE CATEGORY_ID = :category_id AND USER_ID = :user_id",
        {"category_id": int(category_id), "user_id": int(user_id)},
    )
    if tx_ref and int(tx_ref["cnt"]) > 0:
        return (
            False,
            f"Cannot delete '{existing['category_name']}' because it is used by {tx_ref['cnt']} transaction(s).",
        )

    rec_ref = fetch_one(
        "SELECT COUNT(*) AS CNT FROM RECURRING_TRANSACTIONS WHERE CATEGORY_ID = :category_id AND USER_ID = :user_id",
        {"category_id": int(category_id), "user_id": int(user_id)},
    )
    if rec_ref and int(rec_ref["cnt"]) > 0:
        return (
            False,
            f"Cannot delete '{existing['category_name']}' because it is linked to {rec_ref['cnt']} recurring rule(s).",
        )

    execute_query(
        SQL_DELETE_CATEGORY,
        {"category_id": int(category_id), "user_id": int(user_id)},
    )
    return True, f"Category '{existing['category_name']}' deleted."


def render_categories_page(user: dict[str, Any]) -> None:
    """Render Category Management page in Streamlit."""
    user_id = int(user["user_id"])
    st.markdown("## 🏷️ Category Management")
    st.caption(
        "Customize expense and income categories with icons and color tags. Unused categories can be safely deleted."
    )

    tab_browse, tab_add, tab_manage = st.tabs(
        ["📋 All Categories", "➕ Add Category", "✏️ Edit / Delete"]
    )

    categories = get_categories(user_id)

    with tab_browse:
        filter_type = st.radio(
            "Filter by type", ["All", "Expense", "Income"], horizontal=True
        )
        filtered = (
            categories
            if filter_type == "All"
            else [c for c in categories if c["category_type"] == filter_type]
        )
        if not filtered:
            st.info("No categories found.")
        else:
            cols = st.columns(3)
            for idx, cat in enumerate(filtered):
                with cols[idx % 3]:
                    badge = "Default" if cat["is_default"] else "Custom"
                    type_color = "#EF4444" if cat["category_type"] == "Expense" else "#10B981"
                    st.markdown(
                        f"""
                        <div class="expenz-card" style="border-left: 4px solid {cat['color']}; padding: 14px 16px; margin-bottom: 12px;">
                            <div style="display:flex; justify-content:space-between; align-items:center;">
                                <span style="font-size:1.1rem; font-weight:600;">{cat['icon']} {cat['category_name']}</span>
                                <span style="font-size:0.72rem; padding:2px 8px; border-radius:999px; background:{type_color}20; color:{type_color}; font-weight:600;">{cat['category_type']}</span>
                            </div>
                            <div style="margin-top:8px; font-size:0.82rem; opacity:0.75; display:flex; justify-content:space-between;">
                                <span>{badge}</span>
                                <span>{cat['tx_count']} transaction(s)</span>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

    with tab_add:
        with st.form("add_category_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            cat_name = c1.text_input("Category Name", placeholder="e.g., Fitness & Gym")
            cat_type = c2.selectbox("Category Type", config.TRANSACTION_TYPES)
            c3, c4 = st.columns(2)
            icon = c3.selectbox("Icon", SUGGESTED_ICONS, index=0)
            color = c4.color_picker("Accent Color", "#7C3AED")
            submitted = st.form_submit_button("Create Category", type="primary")
            if submitted:
                ok, msg, _ = add_category(user_id, cat_name, cat_type, icon, color)
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

    with tab_manage:
        if not categories:
            st.info("No categories available to edit.")
            return
        cat_map = {
            f"{c['icon']} {c['category_name']} ({c['category_type']})": c
            for c in categories
        }
        selected_label = st.selectbox("Select Category", list(cat_map.keys()))
        selected = cat_map[selected_label]

        with st.form("edit_category_form"):
            c1, c2 = st.columns(2)
            new_name = c1.text_input("Category Name", value=selected["category_name"])
            new_type = c2.selectbox(
                "Category Type",
                config.TRANSACTION_TYPES,
                index=config.TRANSACTION_TYPES.index(selected["category_type"]),
            )
            c3, c4 = st.columns(2)
            icon_choices = (
                SUGGESTED_ICONS
                if selected["icon"] in SUGGESTED_ICONS
                else [selected["icon"]] + SUGGESTED_ICONS
            )
            new_icon = c3.selectbox(
                "Icon", icon_choices, index=icon_choices.index(selected["icon"])
            )
            new_color = c4.color_picker("Color", value=selected["color"])
            if st.form_submit_button("Save Changes", type="primary"):
                ok, msg = update_category(
                    user_id,
                    int(selected["category_id"]),
                    new_name,
                    new_type,
                    new_icon,
                    new_color,
                )
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

        st.divider()
        st.markdown("#### Delete Unused Category")
        if int(selected["tx_count"]) > 0:
            st.warning(
                f"'{selected['category_name']}' has {selected['tx_count']} linked transaction(s) and cannot be deleted."
            )
        else:
            confirm_del = st.checkbox(
                f"Confirm deletion of '{selected['category_name']}'",
                key=f"confirm_del_cat_{selected['category_id']}",
            )
            if st.button(
                "Delete Category",
                disabled=not confirm_del,
                key=f"btn_del_cat_{selected['category_id']}",
            ):
                ok, msg = delete_category(user_id, int(selected["category_id"]))
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)
