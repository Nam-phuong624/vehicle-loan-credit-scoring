import re

import pytest

from f88cs import config
from f88cs.data import load
from f88cs.data.manifest import count_rows


def test_load_keeps_values_and_types(tmp_path):
    (tmp_path / "a.csv").write_text('ID,DAYS,NAME\n1,365243,"x, y"\n2,,XNA\n', encoding="utf-8")
    sql = tmp_path / "load.sql"
    sql.write_text(
        "CREATE OR REPLACE TABLE raw_a AS SELECT * FROM read_csv('{raw_dir}/a.csv', header=true, "
        "auto_detect=false, delim=',', quote='\"', columns={'ID':'BIGINT','DAYS':'BIGINT','NAME':'VARCHAR'});",
        encoding="utf-8")
    db = tmp_path / "w.duckdb"
    assert load.load(raw_dir=tmp_path, db_path=db, sql_path=sql) == {"raw_a": 2}

    from f88cs.io import connect
    con = connect(db, read_only=False)
    rows = con.execute("SELECT * FROM raw_a ORDER BY ID").fetchall()
    con.close()
    # dữ liệu gốc giữ nguyên: 365243 và XNA không bị làm sạch, ô trống là NULL
    assert rows == [(1, 365243, "x, y"), (2, None, "XNA")]


def test_load_fails_on_missing_file(tmp_path):
    with pytest.raises(Exception):
        load.load(raw_dir=tmp_path, db_path=tmp_path / "w.duckdb")


def test_load_sql_declares_every_table_with_explicit_types():
    sql = load.LOAD_SQL.read_text(encoding="utf-8")
    assert re.findall(r"CREATE OR REPLACE TABLE (\w+)", sql) == list(config.RAW_FILES)
    assert sql.count("auto_detect = false") == len(config.RAW_FILES)


def test_count_rows_handles_newline_inside_quotes(tmp_path):
    f = tmp_path / "b.csv"
    f.write_text('A,B\n1,"dòng một\ndòng hai"\n2,z\n', encoding="utf-8")
    assert count_rows(f) == 2
