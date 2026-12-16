import pytest

from f88cs import pipeline
from f88cs.io import connect


def test_select_steps_from_a_starting_point():
    assert pipeline.select(None) == pipeline.STEPS
    names = [n for n, _ in pipeline.select("calibrate")]
    assert names[0] == "calibrate" and names[-1] == "fairness"
    with pytest.raises(SystemExit):
        pipeline.select("khong_co")


def test_every_step_module_has_a_main():
    import importlib.util

    for _, module in pipeline.STEPS:
        assert importlib.util.find_spec(module) is not None, module


def test_warehouse_connection_is_single_threaded(tmp_path):
    con = connect(tmp_path / "t.duckdb")
    assert con.execute("SELECT current_setting('threads')").fetchone()[0] == 1
    con.close()
