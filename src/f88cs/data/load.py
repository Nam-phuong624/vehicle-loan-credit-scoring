"""Nạp 8 bảng gốc vào data/warehouse.duckdb theo sql/00_load_raw.sql.

Chạy: python -m f88cs.data.load
"""
from __future__ import annotations

from pathlib import Path

from f88cs import config
from f88cs.io import connect

LOAD_SQL = config.SQL_DIR / "00_load_raw.sql"


def render_sql(template: str, raw_dir: Path) -> str:
    return template.replace("{raw_dir}", raw_dir.as_posix().replace("'", "''"))


def load(raw_dir: Path = config.RAW_DIR, db_path: Path = config.WAREHOUSE, sql_path: Path = LOAD_SQL) -> dict[str, int]:
    """Chạy script nạp, trả về số dòng từng bảng raw_*."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = connect(db_path)
    try:
        con.execute(render_sql(sql_path.read_text(encoding="utf-8"), raw_dir))
        tables = [r[0] for r in con.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_name LIKE 'raw\\_%' ESCAPE '\\' "
            "ORDER BY table_name").fetchall()]
        return {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in tables}
    finally:
        con.close()


def main() -> None:
    for table, rows in load().items():
        print(f"{table}: {rows:,} dòng")


if __name__ == "__main__":
    main()
