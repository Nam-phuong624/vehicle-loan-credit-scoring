"""Hồ sơ và chất lượng 8 bảng gốc, tính hoàn toàn bằng SQL.

Chạy: python -m f88cs.data.profile
Đầu ra: reports/metrics/data_profile.json, reports/data_quality.md
"""
from __future__ import annotations

import duckdb

from f88cs import config
from f88cs.io import connect, write_json

NUMERIC = ("BIGINT", "DOUBLE", "INTEGER", "HUGEINT")

# Khóa kỳ vọng của từng bảng (theo mô tả dữ liệu), dùng để đếm bản ghi trùng.
KEYS = {
    "raw_application_train": ["SK_ID_CURR"],
    "raw_application_test": ["SK_ID_CURR"],
    "raw_bureau": ["SK_ID_BUREAU"],
    "raw_bureau_balance": ["SK_ID_BUREAU", "MONTHS_BALANCE"],
    "raw_previous_application": ["SK_ID_PREV"],
    "raw_pos_cash_balance": ["SK_ID_PREV", "MONTHS_BALANCE"],
    "raw_installments_payments": ["SK_ID_PREV", "NUM_INSTALMENT_NUMBER"],
    "raw_credit_card_balance": ["SK_ID_PREV", "MONTHS_BALANCE"],
}

APPLICATIONS = "(SELECT SK_ID_CURR FROM raw_application_train UNION ALL SELECT SK_ID_CURR FROM raw_application_test)"
# (bảng con, khóa, bảng cha)
RELATIONS = [
    ("raw_bureau", "SK_ID_CURR", APPLICATIONS),
    ("raw_bureau_balance", "SK_ID_BUREAU", "raw_bureau"),
    ("raw_previous_application", "SK_ID_CURR", APPLICATIONS),
    ("raw_pos_cash_balance", "SK_ID_PREV", "raw_previous_application"),
    ("raw_installments_payments", "SK_ID_PREV", "raw_previous_application"),
    ("raw_credit_card_balance", "SK_ID_PREV", "raw_previous_application"),
]

# tên -> (mô tả, cách xử lý ở bước sau, câu SQL đếm)
ANOMALIES = {
    "days_employed_365243_train": (
        "DAYS_EMPLOYED = 365243 (khoảng 1000 năm): mã thay cho 'không đi làm'", "coi là thiếu, thêm cờ",
        "SELECT count(*) FROM raw_application_train WHERE DAYS_EMPLOYED = 365243"),
    "code_gender_xna_train": (
        "CODE_GENDER = 'XNA'", "coi là thiếu",
        "SELECT count(*) FROM raw_application_train WHERE CODE_GENDER = 'XNA'"),
    "income_over_10m_train": (
        "AMT_INCOME_TOTAL > 10 triệu (đơn vị gốc), ngoại lai rất xa", "dùng phân vị, không dùng giá trị thô khi quy đổi",
        "SELECT count(*) FROM raw_application_train WHERE AMT_INCOME_TOTAL > 10000000"),
    "own_car_age_missing_owner_train": (
        "Có ô tô nhưng thiếu OWN_CAR_AGE", "lấy mẫu tuổi xe từ nhóm cùng phân vị thu nhập",
        "SELECT count(*) FROM raw_application_train WHERE FLAG_OWN_CAR = 'Y' AND OWN_CAR_AGE IS NULL"),
    "prev_days_first_drawing_365243": (
        "previous_application.DAYS_FIRST_DRAWING = 365243", "coi là thiếu",
        "SELECT count(*) FROM raw_previous_application WHERE DAYS_FIRST_DRAWING = 365243"),
    "prev_days_termination_365243": (
        "previous_application.DAYS_TERMINATION = 365243", "coi là thiếu",
        "SELECT count(*) FROM raw_previous_application WHERE DAYS_TERMINATION = 365243"),
    "bureau_enddate_before_40000d": (
        "bureau.DAYS_CREDIT_ENDDATE < -40000 (hơn 100 năm trước)", "coi là thiếu",
        "SELECT count(*) FROM raw_bureau WHERE DAYS_CREDIT_ENDDATE < -40000"),
    "bureau_negative_debt": (
        "bureau.AMT_CREDIT_SUM_DEBT < 0", "kẹp về 0",
        "SELECT count(*) FROM raw_bureau WHERE AMT_CREDIT_SUM_DEBT < 0"),
    "installments_unpaid": (
        "Kỳ trả góp không có ngày/số tiền thanh toán", "giữ lại, đánh dấu là chưa trả",
        "SELECT count(*) FROM raw_installments_payments WHERE DAYS_ENTRY_PAYMENT IS NULL OR AMT_PAYMENT IS NULL"),
}


def profile_table(con: duckdb.DuckDBPyConnection, table: str) -> dict:
    """Số dòng, số cột, tỷ lệ thiếu và tóm tắt phân phối từng cột."""
    schema = [(r[0], r[1]) for r in con.execute(f"DESCRIBE {table}").fetchall()]
    exprs = ["count(*)"]
    for col, typ in schema:
        q = f'"{col}"'
        exprs.append(f"count({q})")
        if typ in NUMERIC:
            exprs += [f"min({q})", f"avg({q})", f"approx_quantile({q}, 0.5)", f"max({q})"]
        else:
            exprs.append(f"approx_count_distinct({q})")
    values = list(con.execute(f"SELECT {', '.join(exprs)} FROM {table}").fetchone())
    rows = values.pop(0)
    columns = {}
    for col, typ in schema:
        non_null = values.pop(0)
        info = {"type": typ, "missing_rate": round(1 - non_null / rows, 6) if rows else 0.0}
        if typ in NUMERIC:
            stats = [values.pop(0) for _ in range(4)]
            info.update({k: None if v is None else round(float(v), 4)
                         for k, v in zip(("min", "mean", "median", "max"), stats)})
        else:
            info["distinct"] = int(values.pop(0))
        columns[col] = info
    return {"rows": rows, "cols": len(schema), "columns": columns}


def duplicate_keys(con: duckdb.DuckDBPyConnection, table: str, keys: list[str]) -> int:
    """Số dòng dư so với số tổ hợp khóa khác nhau."""
    k = ", ".join(keys)
    return con.execute(
        f"SELECT coalesce(sum(n - 1), 0) FROM (SELECT count(*) AS n FROM {table} GROUP BY {k})").fetchone()[0]


def relation_stats(con: duckdb.DuckDBPyConnection, child: str, key: str, parent: str) -> dict:
    n_rows, n_orphan = con.execute(
        f"SELECT count(*), count(*) FILTER (WHERE p.{key} IS NULL) FROM {child} c "
        f"LEFT JOIN (SELECT DISTINCT {key} FROM {parent}) p USING ({key})").fetchone()
    n_keys, avg_children, max_children = con.execute(
        f"SELECT count(*), avg(n), max(n) FROM (SELECT count(*) AS n FROM {child} GROUP BY {key})").fetchone()
    return {"rows": n_rows, "orphan_rows": n_orphan, "distinct_keys": n_keys,
            "rows_per_key_mean": round(avg_children, 3), "rows_per_key_max": max_children}


def build_profile(con: duckdb.DuckDBPyConnection) -> dict:
    tables = {}
    for table in config.RAW_FILES:
        tables[table] = profile_table(con, table)
        tables[table]["key"] = KEYS[table]
        tables[table]["duplicate_key_rows"] = int(duplicate_keys(con, table, KEYS[table]))
    relations = {f"{child}.{key}": relation_stats(con, child, key, parent) for child, key, parent in RELATIONS}
    target_rate = con.execute("SELECT avg(TARGET) FROM raw_application_train").fetchone()[0]
    anomalies = {name: int(con.execute(sql).fetchone()[0]) for name, (_, _, sql) in ANOMALIES.items()}
    return {"tables": tables, "target_rate": target_rate, "relations": relations, "anomalies": anomalies}


def render_report(prof: dict) -> str:
    lines = ["# Chất lượng dữ liệu Home Credit", "",
             "Sinh tự động bởi `python -m f88cs.data.profile`; số liệu gốc ở `reports/metrics/data_profile.json`.", "",
             f"Tỷ lệ TARGET = 1 trên tập train: {prof['target_rate']:.4f}.", "",
             "## Quy mô, khóa và mức thiếu", "",
             "| Bảng | Số dòng | Số cột | Khóa kỳ vọng | Dòng trùng khóa | Cột thiếu > 50% |",
             "|---|---:|---:|---|---:|---:|"]
    for name, t in prof["tables"].items():
        sparse = sum(c["missing_rate"] > 0.5 for c in t["columns"].values())
        lines.append(f"| {name} | {t['rows']:,} | {t['cols']} | {', '.join(t['key'])} | "
                     f"{t['duplicate_key_rows']:,} | {sparse} |")
    lines += ["", "`raw_installments_payments` trùng khóa là bình thường: một kỳ có thể được trả làm nhiều lần "
              "hoặc đổi lịch (NUM_INSTALMENT_VERSION), nên khi tổng hợp phải cộng theo kỳ trước.", "",
              "## Quan hệ 1-n", "",
              "| Bảng con.khóa | Số khóa | Dòng/khóa TB | Dòng/khóa max | Dòng mồ côi |", "|---|---:|---:|---:|---:|"]
    for name, r in prof["relations"].items():
        lines.append(f"| {name} | {r['distinct_keys']:,} | {r['rows_per_key_mean']:.2f} | "
                     f"{r['rows_per_key_max']:,} | {r['orphan_rows']:,} |")
    lines += ["", "Dòng mồ côi (không tìm thấy bảng cha) bị bỏ tự nhiên khi join về SK_ID_CURR.", "",
              "## Giá trị bất thường và cách xử lý", "", "| Vấn đề | Số dòng | Xử lý |", "|---|---:|---|"]
    for name, (desc, action, _) in ANOMALIES.items():
        lines.append(f"| {desc} | {prof['anomalies'][name]:,} | {action} |")
    lines += ["", "## Cột thiếu nhiều nhất mỗi bảng", ""]
    for name, t in prof["tables"].items():
        worst = sorted(t["columns"].items(), key=lambda kv: -kv[1]["missing_rate"])[:5]
        text = ", ".join(f"{c} ({v['missing_rate']:.1%})" for c, v in worst if v["missing_rate"] > 0)
        lines.append(f"- `{name}`: {text or 'không thiếu'}")
    lines += ["", "## Giới hạn", "",
              "- Không có ngày nộp đơn (chỉ có mốc tương đối DAYS_*), nên không chia out-of-time được.",
              "- Định nghĩa TARGET của Home Credit không công bố số ngày trễ cụ thể."]
    return "\n".join(lines) + "\n"


def main() -> None:
    con = connect(read_only=True)
    try:
        prof = build_profile(con)
    finally:
        con.close()
    write_json(config.METRICS_DIR / "data_profile.json", prof)
    (config.REPORTS_DIR / "data_quality.md").write_text(render_report(prof), encoding="utf-8")
    print("anomalies:", prof["anomalies"])


if __name__ == "__main__":
    main()
