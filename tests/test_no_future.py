"""Nothing a model sees may depend on what was not known yet. The unknown future is replaced by noise, and no input may change."""
import numpy as np
from spendright import features as F
from spendright.config import RESULT_LAG


def creator(rng, n=160):
    day = np.sort(rng.integers(17_000, 17_700, n)); words = "budget phone review camera test vlog recipe unboxing part tips".split()
    titles = [f"{' '.join(rng.choice(words, 4))} part {i % 9}" for i in range(n)]
    week = np.arange(17_000, 17_700, 7)
    return day, rng.lognormal(9, 1, n), rng.lognormal(5, 1, n), rng.integers(60, 1500, n).astype(float), titles, (week, np.cumsum(rng.lognormal(11, .4, len(week))), np.cumsum(rng.lognormal(5, .4, len(week)))), rng.integers(0, 4, n)


def test_inputs_ignore_everything_not_yet_known():
    rng, changed = np.random.default_rng(3), 0
    for _ in range(6):
        day, v, l, d, T, w, kind = creator(rng)
        run = lambda v, l, T, w: F._posts_one(day, v, l, d, T, w, 0, 17_400, 17_699, F.K, kind)
        a = run(v, l, T, w)
        for q in rng.choice(len(a[1]), 6, replace=False):
            t = a[1][q]; late, wl = day > t - RESULT_LAG, w[0] > t - RESULT_LAG
            noise = lambda x, m: np.where(m, rng.lognormal(12, 3, len(x)), x)
            b = run(noise(v, late), noise(l, late), [x if day[i] <= t else f"future {i}" for i, x in enumerate(T)], (w[0], noise(w[1], wl), noise(w[2], wl)))
            np.testing.assert_array_equal(a[2][q], b[2][q])
            known = np.flatnonzero(day <= t - RESULT_LAG)[-1]; v2 = v.copy(); v2[known] *= 50
            changed += not np.array_equal(a[2][q], run(v2, l, T, w)[2][q], equal_nan=True)
    assert changed == 36                     # and the test can notice: one known result always matters
