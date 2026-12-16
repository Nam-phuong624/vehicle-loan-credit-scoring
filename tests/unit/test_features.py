import duckdb
import pytest

from f88cs.features import build


@pytest.fixture()
def con():
    c = duckdb.connect()
    yield c
    c.close()


def run(con, name):
    sql = (build.FEATURE_SQL_DIR / f"{name}.sql").read_text(encoding="utf-8")
    return con.execute(sql).df().set_index("SK_ID_CURR")


def test_installments_sums_split_payments_and_counts_late(con):
    con.execute("CREATE TABLE raw_installments_payments (SK_ID_PREV BIGINT, SK_ID_CURR BIGINT, "
                "NUM_INSTALMENT_VERSION DOUBLE, NUM_INSTALMENT_NUMBER BIGINT, DAYS_INSTALMENT DOUBLE, "
                "DAYS_ENTRY_PAYMENT DOUBLE, AMT_INSTALMENT DOUBLE, AMT_PAYMENT DOUBLE)")
    con.execute("INSERT INTO raw_installments_payments VALUES "
                "(1, 7, 1, 1, -60, -62, 100, 100), "          # sớm 2 ngày
                "(1, 7, 1, 2, -30, -30, 100, 60), "           # trả làm hai lần, lần sau trễ 45 ngày
                "(1, 7, 1, 2, -30, 15, 100, 40)")
    r = run(con, "installments").loc[7]
    assert r["ins_count"] == 2 and r["ins_late_share"] == 0.5 and r["ins_late30_count"] == 1
    assert r["ins_days_late_max"] == 45 and r["ins_shortfall_sum"] == 0 and r["ins_total_paid_ratio"] == 1.0


def test_bureau_uses_monthly_status(con):
    con.execute("CREATE TABLE raw_bureau (SK_ID_CURR BIGINT, SK_ID_BUREAU BIGINT, CREDIT_ACTIVE VARCHAR, "
                "CREDIT_TYPE VARCHAR, DAYS_CREDIT BIGINT, CREDIT_DAY_OVERDUE BIGINT, DAYS_CREDIT_ENDDATE DOUBLE, "
                "DAYS_ENDDATE_FACT DOUBLE, AMT_CREDIT_MAX_OVERDUE DOUBLE, CNT_CREDIT_PROLONG BIGINT, "
                "AMT_CREDIT_SUM DOUBLE, AMT_CREDIT_SUM_DEBT DOUBLE, AMT_CREDIT_SUM_LIMIT DOUBLE, "
                "AMT_CREDIT_SUM_OVERDUE DOUBLE, AMT_ANNUITY DOUBLE)")
    con.execute("CREATE TABLE raw_bureau_balance (SK_ID_BUREAU BIGINT, MONTHS_BALANCE BIGINT, STATUS VARCHAR)")
    con.execute("INSERT INTO raw_bureau VALUES "
                "(7, 1, 'Active', 'Microloan', -100, 0, -50000, NULL, 0, 0, 1000, -5, 0, 0, NULL), "
                "(7, 2, 'Closed', 'Credit card', -900, 0, -10, -20, 0, 0, 3000, 0, 0, 0, NULL)")
    con.execute("INSERT INTO raw_bureau_balance VALUES (1, -1, '2'), (1, -2, '0'), (2, -30, '1'), (2, -1, 'C')")
    r = run(con, "bureau").loc[7]
    assert r["bureau_loan_count"] == 2 and r["bureau_active_count"] == 1
    assert r["bureau_debt_sum"] == 0, "dư nợ âm được kẹp về 0"
    assert r["bureau_bb_late_months"] == 2 and r["bureau_bb_worst_status"] == 2
    assert r["bureau_bb_late_months_12m"] == 1 and r["bureau_bb_currently_late_count"] == 1
    assert r["bureau_enddate_max"] == -10


def test_previous_application_latest_decision(con):
    con.execute("CREATE TABLE raw_previous_application (SK_ID_PREV BIGINT, SK_ID_CURR BIGINT, "
                "NAME_CONTRACT_STATUS VARCHAR, DAYS_DECISION BIGINT, AMT_APPLICATION DOUBLE, AMT_CREDIT DOUBLE, "
                "AMT_ANNUITY DOUBLE, AMT_DOWN_PAYMENT DOUBLE, RATE_DOWN_PAYMENT DOUBLE, CNT_PAYMENT DOUBLE, "
                "HOUR_APPR_PROCESS_START BIGINT, NAME_CONTRACT_TYPE VARCHAR, NAME_YIELD_GROUP VARCHAR, "
                "NAME_CLIENT_TYPE VARCHAR, CODE_REJECT_REASON VARCHAR, DAYS_TERMINATION DOUBLE, "
                "DAYS_LAST_DUE DOUBLE, DAYS_FIRST_DUE DOUBLE, NFLAG_INSURED_ON_APPROVAL DOUBLE)")
    con.execute("INSERT INTO raw_previous_application VALUES "
                "(1, 7, 'Approved', -700, 100, 100, 10, 0, 0, 12, 10, 'Cash loans', 'high', 'New', 'XAP', "
                "365243, -300, -650, 1), "
                "(2, 7, 'Refused', -30, 200, 0, NULL, NULL, NULL, NULL, 11, 'Cash loans', 'XNA', 'Repeater', "
                "'SCO', NULL, NULL, NULL, NULL)")
    r = run(con, "previous_application").loc[7]
    assert r["prev_app_count"] == 2 and r["prev_refused_share"] == 0.5 and r["prev_last_refused_flag"] == 1
    assert r["prev_risk_reject_count"] == 1 and r["prev_application_credit_ratio"] == 1.0
    assert r.isna()["prev_days_last_termination"], "365243 được coi là thiếu"


def test_comment_parser_reads_only_final_alias():
    sql = "SELECT\n  CAST(x AS DOUBLE) AS a,  -- mô tả a\n  y AS b  -- mô tả b\nFROM t"
    assert build.comments_from_sql(sql) == {"a": "mô tả a", "b": "mô tả b"}


def test_no_feature_file_reads_label_or_outcome():
    for f in build.FEATURE_SQL_DIR.glob("*.sql"):
        text = f.read_text(encoding="utf-8")
        assert "syn_outcome" not in text
        # nhãn chỉ được xuất hiện trong mệnh đề loại bỏ
        assert text.replace("EXCLUDE (TARGET)", "").count("TARGET") == 0, f.name
