import numpy as np

from f88cs.explain import reasons
from f88cs.models import data


def test_every_model_feature_has_a_meaningful_group():
    features = data.feature_names()
    cat = reasons.catalog(features)
    assert set(cat["feature"]) == set(features)
    assert cat["text_vi"].str.len().gt(5).all()
    # nhóm "khác" chỉ được chiếm phần nhỏ
    assert (cat["code"] == "R99").mean() < 0.05, cat.loc[cat.code == "R99", "feature"].tolist()


def test_grouping_examples():
    assert reasons.code_of("app_ext_source_mean") == "R01"
    assert reasons.code_of("ins_days_late_max_12m") == "R02"
    assert reasons.code_of("bureau_debt_sum") == "R05"
    assert reasons.code_of("bureau_loan_count") == "R06"
    assert reasons.code_of("AMT_CREDIT") == "R10"
    assert reasons.code_of("FLOORSMAX_MEDI") == "R15"


def test_top_reasons_sum_within_group_and_are_distinct():
    features = ["EXT_SOURCE_2", "EXT_SOURCE_3", "DAYS_BIRTH", "AMT_CREDIT"]
    contrib = np.array([[0.2, 0.3, 0.4, -1.0], [-0.1, -0.1, 0.0, 0.9]])
    codes, values = reasons.top_reasons(contrib, features)
    assert list(codes[0]) == ["R01", "R13", "R10"] and np.isclose(values[0, 0], 0.5)
    assert list(codes[1]) == ["R10", "R13", "R01"]
    assert all(len(set(row)) == 3 for row in codes)
