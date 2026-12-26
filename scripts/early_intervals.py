"""Research only. Fit 80% campaign intervals on four earlier periods.

Run python scripts/early_intervals.py /path/to/data-plan/work
after building the earlier caches with scripts/plan_study.py. Does not
read rehearsal weeks, forecast for unseen channels, or save a model.
"""
from pathlib import Path
import json
import sys

import joblib
import numpy as np
import polars as pl
from sklearn.linear_model import QuantileRegressor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.plan_study import CHOSEN, buy
from spendright.config import DEV, RESULT_LAG, iso
from spendright.engine import earned
from spendright.planner import simulate


BLOCKS = ("e3_tune", "e3_test", "e2_test", "e1_test")
WINDOW = 28
ALPHA = 0.2
SIM_SEED = 7
METHODS = ("current", "pooled", "conditional")


def campaigns(work):
    """Recreate the fixed policy once per campaign, stripping outcomes before solving."""
    creators = pl.read_parquet(work / "creators.parquet", columns=["cid", "channel", "unseen"])
    held = set((ROOT / "docs/unseen_creators.txt").read_text().split())
    assert len(held) == 800 and held == set(creators.filter(pl.col("unseen"))["channel"])
    seen = set(creators.filter(~pl.col("unseen"))["cid"])
    rows = []
    for block in BLOCKS:
        data = joblib.load(work / "study" / f"{block}.joblib")
        for c in data["camps"]:
            assert c["split"] + "_" + c["part"] == block
            start = c["date"]
            assert start + WINDOW <= DEV.test_start
            original = c["cands"]
            assert all(not row["unseen"] and row["cid"] in seen for row in original)
            pool = [{k: v for k, v in row.items() if k != "actual"} for row in original]
            selected = buy(pool, CHOSEN)
            assert selected
            s = simulate(selected, pool, seed=SIM_SEED)
            weights = np.array([pool[i]["per_post"] * sum(pool[i]["publish"][:k])
                                for i, k in selected]) / s["expected"]
            assert np.isclose(weights.sum(), 1)
            # Estimated concentration and uncertainty of future publication are
            # known before any results from the campaign become observable.
            missing = sum(w * (1 - sum(pool[i]["publish"][:k]) / k)
                          for w, (i, k) in zip(weights, selected))
            rows.append(dict(block=block, brief=c["brief"], start=start,
                             ready=start + WINDOW - 1 + RESULT_LAG,
                             hhi=float(weights @ weights), missing=float(missing),
                             actual=earned(selected, original), **s))
    return rows


def arrays(rows):
    get = lambda key: np.array([r[key] for r in rows], dtype=float)
    # Logarithms make corrections comparable between large and small campaigns.
    centre = np.log1p(get("expected"))
    lo, hi = np.log1p(get("low")) - centre, np.log1p(get("high")) - centre
    x = np.column_stack([hi-lo, hi+lo, get("hhi"), get("missing")])
    return x, centre, lo, hi


def predict(past, future):
    """Learn corrections to each simulated endpoint on mature data only."""
    x, centre, lo, hi = arrays(past)
    target = np.log1p([r["actual"] for r in past]) - centre
    z, m, left, right = arrays(future)
    point = np.array([r["expected"] for r in future])
    scale = np.maximum(x.std(0), 1e-6)
    z, x = (z-x.mean(0))/scale, (x-x.mean(0))/scale
    estimates = {key: [] for key in METHODS}
    for q, base, new in ((ALPHA/2, lo, left), (1-ALPHA/2, hi, right)):
        residual = target-base
        reg = QuantileRegressor(quantile=q, alpha=.02, solver="highs").fit(x, residual)
        for key, correction in (("current", 0), ("pooled", np.quantile(residual, q)),
                                ("conditional", reg.predict(z))):
            # The app always keeps the point forecast inside the reported interval.
            offset = (np.minimum if q < .5 else np.maximum)(new + correction, 0)
            bounds = np.maximum(0, np.expm1(m + offset))
            estimates[key].append(np.where(offset == 0, point, bounds))
    # Preserve original values exactly, including a result equal to a bound.
    estimates["current"] = [[r[k] for r in future] for k in ("low", "high")]
    return estimates


def metrics(rows):
    out = {}
    for key in METHODS:
        lower, upper, actual, expected = np.array([
            (*r[key], r["actual"], r["expected"]) for r in rows]).T
        assert (lower <= expected).all() and (expected <= upper).all()
        width = upper-lower
        penalty = (2/ALPHA) * (np.maximum(lower-actual, 0) + np.maximum(actual-upper, 0))
        inside = (lower <= actual) & (actual <= upper)
        out[key] = dict(inside=int(inside.sum()), coverage=float(inside.mean()),
                        below=int((actual < lower).sum()), above=int((actual > upper).sum()),
                        width_views=float(width.mean()), score_views=float((width+penalty).mean()),
                        width_scaled=float(np.mean(width/expected)),
                        score_scaled=float(np.mean((width+penalty)/expected)))
    return out


def study(rows, blocks=BLOCKS):
    """Rolling origin, with one fixed model for each full five-date block."""
    scored, folds = [], {}
    rows = [r for r in rows if r["block"] in blocks]
    for block in blocks[1:]:
        test = [r for r in rows if r["block"] == block]
        first = min(r["start"] for r in test)
        train = [r for r in rows if r["ready"] <= first]
        assert train and all(r["start"] + WINDOW - 1 <= first - RESULT_LAG for r in train)
        assert all(BLOCKS.index(r["block"]) < BLOCKS.index(block) for r in train)
        # Never pass a held-out outcome to the fitting or prediction routines.
        inputs = [{k: r[k] for k in ("expected", "low", "high", "hhi", "missing")} for r in test]
        estimates = predict(train, inputs)
        test = [r.copy() for r in test]
        for i, r in enumerate(test):
            for key, (low, high) in estimates.items():
                r[key] = (low[i], high[i])
        folds[block] = dict(train=len(train), last_train_outcome=iso(max(r["start"] for r in train)+WINDOW-1),
                            first_test_start=iso(first), last_test_outcome=iso(max(r["start"] for r in test)+WINDOW-1),
                            test=len(test), metrics=metrics(test))
        scored.extend(test)
    return dict(earlier_campaigns=len(rows), policy=CHOSEN, simulation_seed=SIM_SEED, horizon_days=WINDOW,
                result_lag_days=RESULT_LAG, target_coverage=1-ALPHA,
                evaluation_campaigns=len(scored), folds=folds, pooled=metrics(scored))


if __name__ == "__main__":
    examples = campaigns(Path(sys.argv[1]))
    result = study(examples)
    result["sensitivity_without_tuning_block"] = study(examples, BLOCKS[1:])
    text = json.dumps(result, indent=2, allow_nan=False)
    (ROOT / "reports/early_intervals.json").write_text(text + "\n", encoding="utf8", newline="\n")
    print(text)
