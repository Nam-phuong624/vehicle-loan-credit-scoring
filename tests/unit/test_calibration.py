import numpy as np
import pytest

from f88cs.models import calibrate


@pytest.fixture(scope="module")
def sample():
    rng = np.random.default_rng(0)
    true_p = rng.beta(1.5, 15, 40_000)
    y = (rng.random(40_000) < true_p).astype(int)
    distorted = 1 / (1 + np.exp(-(2 * calibrate.logit(true_p) + 1)))
    return distorted, y, true_p


def test_ece_zero_for_matching_probabilities():
    p = np.repeat([0.1, 0.3], 1000)
    y = np.concatenate([np.repeat([1, 0], [100, 900]), np.repeat([1, 0], [300, 700])])
    assert calibrate.ece(y, p, bins=2) == pytest.approx(0, abs=1e-12)
    assert calibrate.ece(y, p + 0.05, bins=2) == pytest.approx(0.05)


@pytest.mark.parametrize("name", ["platt", "isotonic"])
def test_calibrators_fix_distortion(sample, name):
    distorted, y, _ = sample
    out = calibrate.CALIBRATORS[name](distorted[:20_000], y[:20_000])(distorted[20_000:])
    assert calibrate.ece(y[20_000:], out) < 0.01 < calibrate.ece(y[20_000:], distorted[20_000:])
    assert ((out > 0) & (out < 1)).all()


def test_method_choice_prefers_platt_for_logit_distortion(sample):
    distorted, y, _ = sample
    method, scores = calibrate.choose_method(distorted, y, seed=1)
    assert method == "platt" and set(scores) == {"platt", "isotonic"}


def test_score_scale_is_monotone():
    p = np.array([1 / 51, 1 / 101, 0.3])
    s = calibrate.score_from_pd(p)
    assert s[0] == pytest.approx(600) and s[1] == pytest.approx(620) and s[2] < s[0]


def test_final_candidate_follows_sequence_decision():
    assert calibrate.final_candidate({"decision": "KEEP"}) == ("blend", "pd_blend")
    assert calibrate.final_candidate({"decision": "DROP"}) == ("lightgbm", "pd")
