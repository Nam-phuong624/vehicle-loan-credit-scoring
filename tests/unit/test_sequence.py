import numpy as np
import pandas as pd
import pytest

torch = pytest.importorskip("torch")

from f88cs.models import sequence  # noqa: E402


def test_to_tensor_orders_oldest_first():
    steps = pd.DataFrame({"SK_ID_CURR": [5, 5, 9], "recency": [1, 2, 1],
                          **{f: [1.0, 2.0, 3.0] for f in sequence.STEP_FEATURES}})
    x, length = sequence.to_tensor(steps, np.array([5, 7, 9]), max_len=4)
    assert list(length) == [2, 0, 1]
    assert list(x[0, :, 0]) == [2.0, 1.0, 0.0, 0.0], "kỳ cũ trước, kỳ gần nhất sau"
    assert x[1].sum() == 0 and x[2, 0, 0] == 3.0


def test_network_ignores_padding():
    torch.manual_seed(0)
    net = sequence.SequenceNet(6).eval()
    x = torch.randn(3, 8, 6)
    length = torch.tensor([3, 8, 1])
    a = net(x, length)
    noisy = x.clone()
    noisy[0, 3:] = 100.0
    noisy[2, 1:] = -100.0
    assert torch.allclose(a, net(noisy, length), atol=1e-6)


def test_learns_late_payment_signal():
    rng = np.random.default_rng(0)
    n = 3000
    y = (rng.random(n) < 0.3).astype(int)
    x = rng.normal(0, 0.1, (n, 10, 6)).astype(np.float32)
    x[y == 1, -3:, 0] += 1.0
    length = torch.full((n,), 10, dtype=torch.int64)
    net, best, _ = sequence.fit_one(torch.from_numpy(x), length, y, np.arange(2000), np.arange(2000, n), seed=1,
                                    max_epochs=4, batch=128)
    assert best > 0.95


def test_blend_and_decision_rule():
    rng = np.random.default_rng(0)
    y = (rng.random(5000) < 0.2).astype(int)
    a = np.clip(0.2 + 0.2 * (y - 0.2) + rng.normal(0, 0.05, 5000), 0.01, 0.99)
    b = np.clip(0.2 + 0.1 * (y - 0.2) + rng.normal(0, 0.05, 5000), 0.01, 0.99)
    p, model = sequence.blend(a, b, np.ones(5000, bool), y, np.arange(5000) < 2500)
    assert ((p > 0) & (p < 1)).all() and model.coef_[0][0] > 0
    assert sequence.decide(0.780, 0.776) == "KEEP" and sequence.decide(0.778, 0.776) == "DROP"
