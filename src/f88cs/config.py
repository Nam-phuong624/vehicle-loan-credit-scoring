"""Đường dẫn, tham số chung và bảng neo số liệu của dự án."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
SYN_DIR = ROOT / "data" / "synthetic"
PROC_DIR = ROOT / "data" / "processed"
WAREHOUSE = ROOT / "data" / "warehouse.duckdb"
SQL_DIR = ROOT / "sql"
DOCS_DIR = ROOT / "docs"
MODELS_DIR = ROOT / "models"
REPORTS_DIR = ROOT / "reports"
METRICS_DIR = REPORTS_DIR / "metrics"
FIGURES_DIR = REPORTS_DIR / "figures"
TABLES_DIR = REPORTS_DIR / "tables"
ANCHORS_PATH = ROOT / "config" / "anchors.yaml"
PARAMS_PATH = ROOT / "config" / "params.yaml"

# Thứ tự cũng là thứ tự nạp vào kho.
RAW_FILES = {
    "raw_application_train": "application_train.csv",
    "raw_application_test": "application_test.csv",
    "raw_bureau": "bureau.csv",
    "raw_bureau_balance": "bureau_balance.csv",
    "raw_previous_application": "previous_application.csv",
    "raw_pos_cash_balance": "POS_CASH_balance.csv",
    "raw_installments_payments": "installments_payments.csv",
    "raw_credit_card_balance": "credit_card_balance.csv",
}


@lru_cache(maxsize=1)
def params() -> dict:
    return yaml.safe_load(PARAMS_PATH.read_text(encoding="utf-8"))


def seed() -> int:
    return int(params()["seed"])


@lru_cache(maxsize=1)
def anchors() -> dict[str, dict]:
    data = yaml.safe_load(ANCHORS_PATH.read_text(encoding="utf-8"))
    return {a["id"]: a for a in data["anchors"]}


def anchor(anchor_id: str):
    return anchors()[anchor_id]["value"]
