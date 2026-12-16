"""Ghi data/manifest.json: số dòng và sha256 của từng file dữ liệu gốc.

Chạy: python -m f88cs.data.manifest
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import duckdb

from f88cs import config
from f88cs.io import write_json


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while block := f.read(chunk):
            h.update(block)
    return h.hexdigest()


def count_rows(path: Path) -> int:
    """Số bản ghi CSV (không tính header); trường trong ngoặc kép có xuống dòng vẫn tính 1 bản ghi."""
    sql = "SELECT count(*) FROM read_csv(?, header=true, all_varchar=true)"
    return duckdb.execute(sql, [path.as_posix()]).fetchone()[0]


def build(raw_dir: Path = config.RAW_DIR, names: list[str] | None = None) -> dict:
    names = names or list(config.RAW_FILES.values())
    missing = [n for n in names if not (raw_dir / n).exists()]
    if missing:
        raise FileNotFoundError(f"Thiếu file trong {raw_dir}: {missing}. Xem README, mục Dữ liệu.")
    files = {}
    for name in names:
        path = raw_dir / name
        files[name] = {"rows": count_rows(path), "sha256": sha256_file(path)}
        print(f"{name}: {files[name]['rows']:,} dòng")
    return {"files": files}


def main() -> None:
    write_json(config.ROOT / "data" / "manifest.json", build())


if __name__ == "__main__":
    main()
