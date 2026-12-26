"""Forward-only experiment on cached, earlier forecasts. No production model writes.

Run with python scripts/early_residuals.py PATH_TO_FORECAST_WORK
Fit on e3, predict e2, then refit on e3 + e2, predict e1. Each creator's
rolling error updates only when results are at least seven days old.
"""
from pathlib import Path
import sys, json
import joblib
import polars as pl
import numpy as np
from lightgbm import LGBMRegressor

ROOT = Path(__file__).resolve().parents[1]


def history(cid, t, residual):
    # Keep the last ten available errors. Equal-day ties cannot depend on
    # the order of videos in a batch for results less than a week old.
    order = np.lexsort((t, cid))
    dates = t[order]
    errors = np.clip(residual[order], -2, 2)
    blocks = np.r_[0, 1 + np.flatnonzero(np.diff(cid[order])), len(cid)]
    output = np.zeros((len(t), 3))
    for a, b in zip(blocks[:-1], blocks[1:]):
        end = np.searchsorted(dates[a:b], dates[a:b] - 7, side="right")
        first = np.maximum(0, end - 10)
        count = end - first
        e = errors[a:b]
        for j, z in enumerate((e, np.abs(e))):
            cumulative = np.r_[0., np.cumsum(z)]
            output[order[a:b], j] = (cumulative[end] - cumulative[first]) / (count + 4)
        output[order[a:b], 2] = count
    return output


def main(work):
    creators = pl.read_parquet(work / "creators.parquet")
    held = set((ROOT / "docs/unseen_creators.txt").read_text().split())
    assert len(held) == 800 and set(creators.filter(pl.col("unseen"))["channel"]) == held
    eligible = creators.filter(~pl.col("unseen"))["cid"].to_numpy()
    past, results = [], {}
    for name in ("e3", "e2", "e1"):
        z = joblib.load(work / "cache" / f"full_forecast_{name}.joblib")["later"]
        d, cid, y, p = [z[k] for k in ("t", "cid", "y", "p")]
        assert d.max() < (np.datetime64("2019-06-10") - np.datetime64("1970-01-01")).astype(int)
        assert np.isin(cid, eligible).all()
        r = y - p
        x = np.column_stack((p, p-z["lo"], z["hi"]-p, z["n"], z["sd"], history(cid, d, r)))
        if past:
            X, Y, T = [np.concatenate(a) for a in zip(*past)]
            train = T <= d.min()-7
            model = LGBMRegressor(objective="mae", n_estimators=80, learning_rate=.045,
                num_leaves=12, min_child_samples=500, n_jobs=4, verbosity=-1, random_state=2027)
            model.fit(X[train],Y[train])
            change = model.predict(x)
            before, after = np.abs(r), np.abs(r-change)
            _, index = np.unique(cid, return_inverse=True)
            sums = np.bincount(index, weights=before-after)
            counts = np.bincount(index)
            rng = np.random.default_rng(2027)
            draws = rng.integers(0, len(sums), (1000, len(sums)))
            ci = np.quantile(sums[draws].sum(1) / counts[draws].sum(1), [.025,.975])
            results[name] = dict(train_rows=int(train.sum()), posts=len(r), creators=len(sums),
                before=float(before.mean()), after=float(after.mean()), relative_gain=float(1-after.mean()/before.mean()),
                absolute_gain_ci95=ci.tolist())
        past.append((x, r, d))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
