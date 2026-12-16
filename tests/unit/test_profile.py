import duckdb
import pytest

from f88cs.data import profile


@pytest.fixture()
def con():
    c = duckdb.connect()
    c.execute("CREATE TABLE t (id BIGINT, x DOUBLE, s VARCHAR)")
    c.execute("INSERT INTO t VALUES (1, 1.0, 'a'), (1, NULL, 'b'), (2, 5.0, NULL), (3, 3.0, 'a')")
    c.execute("CREATE TABLE parent (id BIGINT)")
    c.execute("INSERT INTO parent VALUES (1), (2)")
    yield c
    c.close()


def test_profile_table(con):
    p = profile.profile_table(con, "t")
    assert (p["rows"], p["cols"]) == (4, 3)
    assert p["columns"]["x"]["missing_rate"] == 0.25
    assert (p["columns"]["x"]["min"], p["columns"]["x"]["max"], p["columns"]["x"]["mean"]) == (1.0, 5.0, 3.0)
    assert p["columns"]["s"]["distinct"] == 2


def test_duplicate_keys(con):
    assert profile.duplicate_keys(con, "t", ["id"]) == 1
    assert profile.duplicate_keys(con, "t", ["id", "s"]) == 0


def test_relation_stats_counts_orphans(con):
    r = profile.relation_stats(con, "t", "id", "parent")
    assert r == {"rows": 4, "orphan_rows": 1, "distinct_keys": 3, "rows_per_key_mean": 1.333, "rows_per_key_max": 2}
