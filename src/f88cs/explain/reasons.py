"""Lý do bất lợi cho từng hồ sơ holdout và test, gom theo nhóm nghiệp vụ.

Chạy: python -m f88cs.explain.reasons
Đóng góp lấy từ TreeSHAP của các mô hình LightGBM (đơn vị log-odds); nếu mô hình cuối là blend thì cộng thêm
một nhóm cho mô hình chuỗi.
"""
from __future__ import annotations

import re

import lightgbm as lgb
import numpy as np
import pandas as pd

from f88cs import config
from f88cs.io import read_json, write_parquet
from f88cs.models import data

SEQUENCE_FEATURE = "seq_repayment_pattern"
TOP_K = 3

# (mã, câu cho nhân viên phòng giao dịch, biểu thức tên biến). Khớp theo thứ tự, mục đầu tiên thắng.
GROUPS = [
    ("R01", "Điểm đánh giá tín dụng từ đơn vị bên ngoài đang thấp", r"EXT_SOURCE|app_ext_source"),
    ("R02", "Có kỳ trả góp hoặc thẻ bị trễ hạn trong lịch sử", r"ins_late|ins_days_late|ins_last_late|pos_late|pos_dpd|pos_last_dpd|cc_dpd|cc_late"),
    ("R03", "Từng trả thiếu hoặc chỉ trả ở mức tối thiểu", r"ins_paid_ratio|ins_underpaid|ins_shortfall|ins_total_paid|cc_payment|cc_below_min"),
    ("R04", "Từng quá hạn hoặc nợ xấu tại tổ chức tín dụng khác", r"bureau_(overdue|bb_|max_overdue|day_overdue|bad_sold|prolong)"),
    ("R05", "Dư nợ và số khoản đang vay ở nơi khác còn cao", r"bureau_(debt|active|annuity|limit)|AMT_REQ_CREDIT_BUREAU"),
    ("R06", "Lịch sử tín dụng ở nơi khác mỏng, ngắn hoặc mới phát sinh nhiều", r"^bureau_"),
    ("R07", "Từng bị từ chối hồ sơ vay trước đây", r"prev_(refused|risk_reject|last_refused)"),
    ("R08", "Đặc điểm các hồ sơ vay trước đây chưa thuận lợi", r"^prev_"),
    ("R09", "Cách dùng thẻ tín dụng cho thấy phụ thuộc nhiều vào hạn mức", r"^cc_"),
    ("R10", "Số tiền vay hoặc kỳ trả lớn so với thu nhập và giá trị mua", r"^AMT_(CREDIT|ANNUITY|GOODS_PRICE)$|app_(credit|annuity)_"),
    ("R11", "Mức thu nhập hoặc nguồn thu nhập kém ổn định", r"AMT_INCOME_TOTAL|app_income_per_person|NAME_INCOME_TYPE"),
    ("R12", "Thời gian và loại hình công việc chưa đủ ổn định", r"DAYS_EMPLOYED|app_employed_age|app_not_employed|OCCUPATION_TYPE|ORGANIZATION_TYPE|FLAG_EMP_PHONE|FLAG_WORK_PHONE"),
    ("R13", "Nhóm độ tuổi có rủi ro lịch sử cao hơn", r"DAYS_BIRTH|app_age_years"),
    ("R14", "Trình độ học vấn thuộc nhóm có rủi ro lịch sử cao hơn", r"NAME_EDUCATION_TYPE"),
    ("R15", "Tình trạng gia đình, nhà ở hoặc nơi ở", r"CNT_CHILDREN|CNT_FAM|NAME_FAMILY|NAME_HOUSING|FLAG_OWN_REALTY|_(AVG|MODE|MEDI)$"),
    ("R16", "Đặc điểm khu vực sinh sống hoặc làm việc", r"REGION_|_CITY_NOT_|_REGION_NOT_"),
    ("R17", "Thông tin định danh, liên lạc hoặc giấy tờ mới thay đổi hay chưa đầy đủ", r"FLAG_DOCUMENT|app_document|DAYS_ID_PUBLISH|DAYS_REGISTRATION|DAYS_LAST_PHONE|FLAG_(MOBIL|CONT_MOBILE|PHONE|EMAIL)"),
    ("R18", "Thông tin về xe đang sở hữu", r"FLAG_OWN_CAR|OWN_CAR_AGE"),
    ("R19", "Lịch sử các khoản vay trả góp trước đây còn ít hoặc chưa hoàn tất", r"^pos_|^ins_"),
    ("R20", "Người quen trong mạng lưới từng trễ hạn", r"SOCIAL_CIRCLE"),
    ("R21", "Mẫu trả góp theo thời gian cho thấy rủi ro tăng", SEQUENCE_FEATURE),
    ("R99", "Đặc điểm khác của hồ sơ", r".*"),
]


def code_of(feature: str) -> str:
    for code, _, pattern in GROUPS:
        if re.search(pattern, feature):
            return code
    raise ValueError(feature)


def catalog(features: list[str]) -> pd.DataFrame:
    text = {code: t for code, t, _ in GROUPS}
    rows = [{"code": code_of(f), "feature": f, "text_vi": text[code_of(f)]} for f in features]
    return pd.DataFrame(rows).sort_values(["code", "feature"]).reset_index(drop=True)


def top_reasons(contrib: np.ndarray, features: list[str], k: int = TOP_K) -> tuple[np.ndarray, np.ndarray]:
    """Cộng đóng góp theo nhóm rồi lấy k nhóm đẩy rủi ro lên nhiều nhất (mỗi nhóm một lần)."""
    codes = np.array([code_of(f) for f in features])
    names = np.unique(codes)
    grouped = np.column_stack([contrib[:, codes == c].sum(axis=1) for c in names])
    order = np.argsort(-grouped, axis=1, kind="stable")[:, :k]
    return names[order], np.take_along_axis(grouped, order, axis=1)


def shap_contributions(x: pd.DataFrame, model_paths: list, chunk: int = 20_000) -> np.ndarray:
    total = np.zeros((len(x), x.shape[1]))
    for path in model_paths:
        model = lgb.Booster(model_file=str(path))
        for start in range(0, len(x), chunk):
            part = x.iloc[start:start + chunk]
            total[start:start + chunk] += model.predict(part, pred_contrib=True, num_threads=8)[:, :-1]
    return total / len(model_paths)


def main() -> None:
    features = data.feature_names()
    frame = data.load_frame(features)
    target = frame["split"].isin(["holdout", "test"]).to_numpy()
    paths = sorted((config.MODELS_DIR / "lgbm").glob("fold*.txt"))
    contrib = shap_contributions(frame.loc[target, features], paths)
    names = list(features)

    final = read_json(config.METRICS_DIR / "calibration.json")["final_model"]
    if final == "blend":
        sequence = read_json(config.METRICS_DIR / "sequence.json")
        seq = pd.read_parquet(config.PROC_DIR / "scores_sequence.parquet").set_index("SK_ID_CURR")
        p = np.clip(seq.loc[frame["SK_ID_CURR"], "pd_seq"].to_numpy(), 1e-6, 1 - 1e-6)
        z = np.log(p / (1 - p))
        coef_lgbm, coef_seq = sequence["blend_coef"][0], sequence["blend_coef"][1]
        baseline = z[data.part(frame, "train")].mean()
        contrib = np.column_stack([contrib * coef_lgbm, coef_seq * (z[target] - baseline)])
        names.append(SEQUENCE_FEATURE)

    codes, values = top_reasons(contrib, names)
    out = pd.DataFrame({"SK_ID_CURR": frame.loc[target, "SK_ID_CURR"].to_numpy()})
    for i in range(TOP_K):
        out[f"reason_{i + 1}"] = codes[:, i]
        out[f"contribution_{i + 1}"] = values[:, i]
    write_parquet(out, config.PROC_DIR / "reason_codes.parquet")
    catalog(names).to_csv(config.DOCS_DIR / "reason_code_catalog.csv", index=False, encoding="utf-8")
    print(out["reason_1"].value_counts(normalize=True).round(3).head(10).to_dict())


if __name__ == "__main__":
    main()
