"""Chỉ số đánh giá mô hình chấm điểm."""
from __future__ import annotations

import numpy as np
from sklearn.metrics import roc_auc_score, roc_curve


def auc(y, risk) -> float:
    return float(roc_auc_score(np.asarray(y), np.asarray(risk)))


def ks(y, risk) -> float:
    fpr, tpr, _ = roc_curve(np.asarray(y), np.asarray(risk))
    return float(np.max(tpr - fpr))


def approval_at_bad_rate(y, risk, target: float) -> float:
    """Duyệt từ rủi ro thấp lên cao: tỷ lệ duyệt lớn nhất mà tỷ lệ xấu trong nhóm duyệt không quá target."""
    y, risk = np.asarray(y, float), np.asarray(risk, float)
    order = np.argsort(risk, kind="stable")
    rate = np.cumsum(y[order]) / np.arange(1, len(y) + 1)
    ok = np.flatnonzero(rate <= target)
    return float((ok.max() + 1) / len(y)) if len(ok) else 0.0
