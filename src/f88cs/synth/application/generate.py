"""Sinh syn_customer_vn, syn_collateral, syn_loan cho mọi hồ sơ train và test.

Chạy: python -m f88cs.synth.application.generate
"""
from __future__ import annotations

import hashlib

import pandas as pd

from f88cs import config
from f88cs.io import connect, write_json, write_parquet
from f88cs.synth.application import validate
from f88cs.synth.application.collateral import build_collateral
from f88cs.synth.application.customer import build_customers
from f88cs.synth.application.loan import build_loans

GENERATOR_VERSION = "1.0"
RULES = ["R-VN-01", "R-VN-02", "R-VN-03", "R-COL-01", "R-COL-02", "R-COL-03", "R-COL-04", "R-COL-05",
         "R-LOAN-01", "R-LOAN-02", "R-LOAN-03", "R-LOAN-04"]
# Chỉ những cột có lúc nộp đơn mà các quy tắc dùng tới.
REAL_COLUMNS = ["SK_ID_CURR", "AMT_INCOME_TOTAL", "AMT_CREDIT", "AMT_ANNUITY", "REGION_RATING_CLIENT",
                "REGION_POPULATION_RELATIVE", "FLAG_OWN_CAR", "OWN_CAR_AGE"]


def load_applications() -> pd.DataFrame:
    cols = ", ".join(REAL_COLUMNS)
    con = connect(read_only=True)
    try:
        # sắp theo khóa để kết quả không phụ thuộc thứ tự đọc
        return con.execute(f"SELECT {cols} FROM raw_application_train UNION ALL "
                           f"SELECT {cols} FROM raw_application_test ORDER BY SK_ID_CURR").df()
    finally:
        con.close()


def generate(app: pd.DataFrame, anchor=config.anchor) -> dict[str, pd.DataFrame]:
    customers = build_customers(app, anchor)
    collateral = build_collateral(app, customers, anchor)
    loans = build_loans(app, collateral, anchor)
    return {"syn_customer_vn": customers, "syn_collateral": collateral, "syn_loan": loans}


def meta() -> dict:
    anchors_bytes = config.ANCHORS_PATH.read_bytes().replace(b"\r\n", b"\n")
    return {
        "seed": config.seed(),
        "generator_version": GENERATOR_VERSION,
        "anchors_sha256": hashlib.sha256(anchors_bytes).hexdigest(),
        "target_used_in_application_layer": False,
        "rules_implemented": RULES,
        "real_columns_used": REAL_COLUMNS,
        "assumptions": {k: a["value"] for k, a in config.anchors().items() if a["status"] == "ASSUMPTION"},
    }


def main() -> None:
    app = load_applications()
    frames = generate(app)
    for name, df in frames.items():
        write_parquet(df, config.SYN_DIR / f"{name}.parquet")
        print(f"{name}: {len(df):,} dòng")
    write_json(config.SYN_DIR / "_meta.json", meta())
    validate.write_report(app, frames)


if __name__ == "__main__":
    main()
