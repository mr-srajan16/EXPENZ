"""Tests for retail_customer_sales_dataset.csv ingestion, cleaning, and audit reconciliation."""

from __future__ import annotations

from modules.retail_dataset import CLEAN_RETAIL_CSV, RAW_RETAIL_CSV, clean_and_audit_retail_dataset


def test_retail_dataset_cleaning_and_reconciliation():
    assert RAW_RETAIL_CSV.exists()
    res = clean_and_audit_retail_dataset()
    assert res["raw_rows"] == 7084
    assert res["dup_txn_ids"] == 84
    assert res["unique_rows"] == 7000
    assert res["returned_count"] == 880
    assert res["total_orders"] == 6120
    assert round(res["net_sales"] - res["total_cost"], 2) == res["total_profit"]
    assert set(res["region_df"]["Region"]) == {"East", "West", "South", "North"}
    assert CLEAN_RETAIL_CSV.exists()
