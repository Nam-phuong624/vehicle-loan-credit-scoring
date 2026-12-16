"""Chạy sql/features/*.sql, ghép thành data/processed/features.parquet và docs/feature_dictionary.csv.

Chạy: python -m f88cs.features.build
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

import pandas as pd

from f88cs import config
from f88cs.io import connect

# tên file -> bảng nguồn; thứ tự là thứ tự cột trong bảng đặc trưng
SOURCES = {
    "application": "raw_application_train, raw_application_test",
    "bureau": "raw_bureau, raw_bureau_balance",
    "previous_application": "raw_previous_application",
    "pos_cash": "raw_pos_cash_balance",
    "installments": "raw_installments_payments",
    "credit_card": "raw_credit_card_balance",
    "synthetic": "syn_customer_vn, syn_collateral, syn_loan",
}
FEATURE_SQL_DIR = config.SQL_DIR / "features"
COMMENT_RE = re.compile(r"\bAS\s+([A-Za-z_]\w*)\s*,?\s*--\s*(.+?)\s*$")


def comments_from_sql(sql: str) -> dict[str, str]:
    """Mô tả viết ngay trên dòng 'AS tên,  -- mô tả'."""
    found = {}
    for line in sql.splitlines():
        m = COMMENT_RE.search(line)
        if m:
            found[m.group(1)] = m.group(2)
    return found


def raw_application_descriptions(path: Path) -> dict[str, str]:
    """Mô tả cột gốc từ HomeCredit_columns_description.csv."""
    out = {}
    with path.open(encoding="latin-1", newline="") as f:
        for row in csv.DictReader(f):
            if row["Table"].startswith("application_"):
                text = " ".join((row["Description"] or "").split())
                out[row["Row"].strip()] = text
    return out


def build(con, syn_dir: Path = config.SYN_DIR, sql_dir: Path = FEATURE_SQL_DIR,
          sources: dict[str, str] = SOURCES) -> tuple[str, pd.DataFrame]:
    """Tạo bảng tạm cho từng file; trả về (câu SQL ghép, từ điển biến)."""
    raw_desc = raw_application_descriptions(config.RAW_DIR / "HomeCredit_columns_description.csv") \
        if "application" in sources else {}
    entries, columns, joins = [], [], []
    for i, (name, tables) in enumerate(sources.items()):
        path = sql_dir / f"{name}.sql"
        sql = path.read_text(encoding="utf-8")
        query = sql.replace("{syn_dir}", syn_dir.as_posix())
        con.execute(f"CREATE OR REPLACE TEMP TABLE f_{name} AS {query}")
        feats = [r[0] for r in con.execute(f"DESCRIBE f_{name}").fetchall() if r[0] != "SK_ID_CURR"]
        described = comments_from_sql(sql)
        for feat in feats:
            text = described.get(feat) or raw_desc.get(feat)
            if not text:
                raise ValueError(f"{path.name}: biến {feat} chưa có mô tả")
            entries.append({"feature": feat, "source_table": tables, "sql_file": f"sql/features/{name}.sql",
                            "description": text,
                            "origin": "SIMULATED" if feat.startswith("syn_") else "REAL"})
        columns += [f't{i}."{c}"' for c in feats]
        if i:
            joins.append(f"LEFT JOIN f_{name} t{i} USING (SK_ID_CURR)")
    first = next(iter(sources))
    query = (f"SELECT t0.SK_ID_CURR, {', '.join(columns)} FROM f_{first} t0 "
             + " ".join(joins) + " ORDER BY t0.SK_ID_CURR")
    dictionary = pd.DataFrame(entries)
    if dictionary["feature"].duplicated().any():
        raise ValueError(f"Trùng tên biến: {sorted(dictionary.loc[dictionary.feature.duplicated(), 'feature'])}")
    return query, dictionary


def main() -> None:
    out = config.PROC_DIR / "features.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    con = connect(read_only=True)
    try:
        query, dictionary = build(con)
        con.execute(f"COPY ({query}) TO '{out.as_posix()}' (FORMAT parquet)")
        rows = con.execute(f"SELECT count(*) FROM read_parquet('{out.as_posix()}')").fetchone()[0]
    finally:
        con.close()
    dictionary.to_csv(config.DOCS_DIR / "feature_dictionary.csv", index=False, encoding="utf-8")
    print(f"features.parquet: {rows:,} dòng, {len(dictionary)} biến "
          f"({(dictionary.origin == 'SIMULATED').sum()} mô phỏng)")


if __name__ == "__main__":
    main()
