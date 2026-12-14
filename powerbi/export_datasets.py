"""Export live database analytical datasets for Microsoft Power BI."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

import config
from database.connection import fetch_all


POWERBI_VIEW_NAMES = {
    "transactions_dataset": "VW_TRANSACTIONS_DETAIL",
    "monthly_income_expense_dataset": "VW_MONTHLY_SUMMARY",
    "category_expense_dataset": "VW_CATEGORY_EXPENSES",
    "budget_utilization_dataset": "VW_BUDGET_UTILIZATION",
    "savings_dataset": "VW_SAVINGS_GOALS_PROGRESS",
}


def fetch_powerbi_datasets(user_id: int) -> dict[str, pd.DataFrame]:
    """Query the 5 analytical SQL views for a specific user."""
    datasets: dict[str, pd.DataFrame] = {}
    for key, view_name in POWERBI_VIEW_NAMES.items():
        rows = fetch_all(
            f"SELECT * FROM {view_name} WHERE USER_ID = :user_id",
            {"user_id": int(user_id)},
        )
        datasets[key] = pd.DataFrame(rows)
    return datasets


def export_powerbi_csvs(
    user_id: int, output_dir: Path | None = None
) -> dict[str, Path]:
    """Write all 5 live Power BI datasets as CSV files in exports/powerbi/."""
    target_dir = output_dir or (config.EXPORTS_DIR / "powerbi")
    target_dir.mkdir(parents=True, exist_ok=True)
    datasets = fetch_powerbi_datasets(user_id)
    written: dict[str, Path] = {}
    for name, df in datasets.items():
        out_path = target_dir / f"{name}.csv"
        df.to_csv(out_path, index=False)
        written[name] = out_path
    return written
