"""Chạy lại toàn bộ từ dữ liệu gốc đến lý do từ chối.

    python -m f88cs.pipeline                 # chạy tất cả các bước
    python -m f88cs.pipeline --from split    # chạy từ một bước
    python -m f88cs.pipeline --list          # xem danh sách bước

Mỗi bước là một tiến trình riêng để giải phóng bộ nhớ. Nếu trước khi chạy đã có pd_final.parquet, AUC holdout
trước và sau được ghi vào reports/metrics/reproducibility.json.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time

import pandas as pd

from f88cs import config
from f88cs.io import write_json
from f88cs.models.metrics import auc

STEPS = [
    ("manifest", "f88cs.data.manifest"),
    ("load", "f88cs.data.load"),
    ("profile", "f88cs.data.profile"),
    ("application", "f88cs.synth.application.generate"),
    ("outcome", "f88cs.synth.outcome.generate"),
    ("features", "f88cs.features.build"),
    ("split", "f88cs.models.split"),
    ("scorecard", "f88cs.models.scorecard"),
    ("lgbm", "f88cs.models.lgbm"),
    ("sequence", "f88cs.models.sequence"),
    ("calibrate", "f88cs.models.calibrate"),
    ("strategy", "f88cs.strategy.cutoff"),
    ("ablation", "f88cs.models.ablation"),
    ("stability", "f88cs.monitoring.stability"),
    ("reasons", "f88cs.explain.reasons"),
    ("fairness", "f88cs.monitoring.fairness"),
]


def holdout_auc() -> float | None:
    """AUC holdout của pd_final đang có trên đĩa; None nếu chưa chạy lần nào."""
    path = config.PROC_DIR / "pd_final.parquet"
    splits = config.PROC_DIR / "splits.parquet"
    if not (path.exists() and splits.exists()):
        return None
    frame = pd.read_parquet(splits).merge(pd.read_parquet(path, columns=["SK_ID_CURR", "pd_final"]), on="SK_ID_CURR")
    frame = frame[frame["split"] == "holdout"]
    if "TARGET" not in frame:
        target = pd.read_csv(config.RAW_DIR / "application_train.csv", usecols=["SK_ID_CURR", "TARGET"])
        frame = frame.merge(target, on="SK_ID_CURR")
    return auc(frame["TARGET"].to_numpy(), frame["pd_final"].to_numpy())


def select(start: str | None) -> list[tuple[str, str]]:
    if start is None:
        return STEPS
    names = [n for n, _ in STEPS]
    if start not in names:
        raise SystemExit(f"Không có bước '{start}'. Các bước: {', '.join(names)}")
    return STEPS[names.index(start):]


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Chạy lại pipeline chấm điểm")
    parser.add_argument("--from", dest="start", help="bước bắt đầu")
    parser.add_argument("--list", action="store_true", help="in danh sách bước rồi thoát")
    args = parser.parse_args(argv)
    if args.list:
        print("\n".join(f"{n:12s} python -m {m}" for n, m in STEPS))
        return
    steps = select(args.start)
    before = holdout_auc()
    for name, module in steps:
        started = time.time()
        print(f"== {name}: python -m {module}", flush=True)
        subprocess.run([sys.executable, "-m", module], cwd=config.ROOT, check=True)
        print(f"== {name} xong sau {time.time() - started:.0f} giây", flush=True)
    after = holdout_auc()
    print(f"AUC holdout trước: {before}, sau: {after}")
    if before is not None and after is not None:
        command = "python -m f88cs.pipeline" + (f" --from {args.start}" if args.start else "")
        write_json(config.METRICS_DIR / "reproducibility.json",
                   {"auc_holdout_before": before, "auc_holdout_after": after, "command": command,
                    "steps": [n for n, _ in steps]})


if __name__ == "__main__":
    main()
