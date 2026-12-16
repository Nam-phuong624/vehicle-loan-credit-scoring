"""Đọc/ghi dùng chung: kết nối DuckDB, parquet, JSON."""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd

from f88cs import config


def connect(path: Path | str | None = None, read_only: bool = False, memory_limit: str = "3GB") -> duckdb.DuckDBPyConnection:
    """Mở kho dữ liệu với giới hạn bộ nhớ, phần vượt quá được ghi tạm ra đĩa.

    Chạy một luồng để tổng số thực, phân vị xấp xỉ và thứ tự dòng giống hệt nhau giữa các lần chạy.
    """
    con = duckdb.connect(str(path or config.WAREHOUSE), read_only=read_only)
    tmp = config.ROOT / "data" / "interim" / "duckdb_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    con.execute(f"SET memory_limit='{memory_limit}'")
    con.execute(f"SET temp_directory='{tmp.as_posix()}'")
    con.execute("SET preserve_insertion_order=false")
    con.execute("SET threads=1")
    return con


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_parquet(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
