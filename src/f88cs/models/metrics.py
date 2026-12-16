"""Chỉ số đánh giá mô hình chấm điểm."""
from __future__ import annotations

import numpy as np
from sklearn.metrics import roc_auc_score, roc_curve


def auc(y, risk) -> float:
    return float(roc_auc_score(np.asarray(y), np.asarray(risk)))


def ks(y, risk) -> float:
    fpr, tpr, _ = roc_curve(np.asarray(y), np.asarray(risk))
    return float(np.max(tpr - fpr))
