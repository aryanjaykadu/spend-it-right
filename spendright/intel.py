"""Influencer Intel: trained by us (LightGBM + a ridge model on titles).

Post head  - predicts log((result+1)/(usual+1)) for one post, with an 80% range.
Plan head  - before captions exist: chance of publishing 1/2/3 posts in 28 days, and what they earn.
"""
import time
import joblib
import lightgbm as lgb
import numpy as np
from joblib import Parallel, delayed
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.linear_model import Ridge
from .config import *
from .features import FULL, K, PLAN, plan_table, post_table

BASE = dict(verbosity=-1, num_threads=5, learning_rate=0.07, num_leaves=127, min_data_in_leaf=200, feature_fraction=0.5,
            bagging_fraction=0.6, bagging_freq=1, lambda_l2=5.0, seed=SEED, deterministic=True, force_col_wise=True, max_bin=127)
VEC = HashingVectorizer(n_features=2 ** 18, ngram_range=(1, 2), alternate_sign=False, norm="l2", lowercase=True, dtype=np.float32)
CLIP = 4.0          # training targets are winsorised at +-4 log units
MEAN_CAP = 15.0     # and expected-value targets at 15x the usual result


def target(tab):
    return np.log((tab["views"] + 1) / (tab["true_usual"] + 1))


COPIES = {.5: 3, .1: 2, .9: 2}      # models averaged for the median, low and high; they differ only in their random draws


def fit_quantiles(X, y, Xv, yv, weight, rounds=500):
    """Every copy of every quantile, three at a time on one shared table, which keeps memory low."""
    p = dict(BASE, learning_rate=0.1, objective="quantile", metric="quantile")
    tr = lgb.Dataset(X, y, weight=weight, params=p).construct()
    va = lgb.Dataset(Xv, yv, reference=tr, params=p).construct()
    todo = [(q, n) for q, k in COPIES.items() for n in range(k)]
    fit = lambda q, n: lgb.train(dict(p, alpha=q, seed=SEED + n), tr, rounds, valid_sets=[va], callbacks=[lgb.early_stopping(30, verbose=False)])
    done = Parallel(3, prefer="threads")(delayed(fit)(*x) for x in todo)
    return {q: [m for (a, _), m in zip(todo, done) if a == q] for q in COPIES}


def text_scores(titles, y, groups, folds=4):
    """Out-of-fold title scores for training rows, plus the model fitted on everything."""
    T = VEC.transform(titles)
    fold = groups % folds
    fit = lambda m: Ridge(alpha=30.0, solver="sparse_cg", tol=1e-3).fit(T[m], y[m])
    models = Parallel(5, prefer="threads")(delayed(fit)(m) for m in [fold != f for f in range(folds)] + [np.ones(len(y), bool)])
    out = np.zeros(len(y), np.float32)
    for f in range(folds):
        out[fold == f] = models[f].predict(T[fold == f])
    return out, models[-1]


def with_text(store, tab, ridge):
    return np.column_stack([tab["X"], ridge.predict(VEC.transform([store.title[i] for i in tab["row"]])).astype(np.float32)])


def code_mark():
    """Changes whenever the feature code changes, so an old table is never reused by mistake."""
    import hashlib
    from pathlib import Path
    here = Path(__file__).parent
    return hashlib.sha1(b"".join((here / n).read_bytes().replace(b"\r\n", b"\n") for n in ("features.py", "config.py"))).hexdigest()[:8]


def training_data(store, split, seen, max_rows, log):
    """Training and tuning rows, cached because they take a minute to prepare."""
    f = WORK / "cache" / f"intel_{split.name}_{code_mark()}.joblib"
    if f.exists():
        return joblib.load(f)
    rng = np.random.default_rng(SEED)
    tr = post_table(store, seen, TRAIN_START, split.tune_start - 1)
    y_all = np.clip(target(tr), -CLIP, CLIP)
    base = (float(np.quantile(y_all, .1)), float(np.quantile(y_all, .9)))      # the rules' baseline range uses every training value
    log(f"  all training posts {len(y_all):,}; baseline range {base[0]:.2f} to {base[1]:.2f}")
    tr["title"] = np.array([store.title[i] for i in tr["row"]], object)
    if len(tr["t"]) > max_rows:
        pick = np.sort(rng.choice(len(tr["t"]), max_rows, replace=False))
        tr = {k: (v[pick] if isinstance(v, np.ndarray) else v) for k, v in tr.items()}
    tu = post_table(store, seen, split.tune_start, split.test_start - 1)
    # Extra rows that show only three earlier posts teach the model to cope with little history.
    short_c = [int(c) for c in rng.choice(seen, max(1, len(seen) // 5), replace=False)]
    sh = post_table(store, short_c, split.tune_start - 200, split.tune_start - 1, k=3)
    y, yt = np.clip(target(tr), -CLIP, CLIP), np.clip(target(tu), -CLIP, CLIP)
    ys = np.clip(np.log((sh["views"] + 1) / (sh["usual"] + 1)), -CLIP, CLIP)
    oof, ridge = text_scores(tr["title"].tolist(), y - y.mean(), tr["cid"])
    log("  title model fitted")
    D = dict(X=np.vstack([np.column_stack([tr["X"], oof]), with_text(store, sh, ridge)]).astype(np.float32), y=np.concatenate([y, ys]), ridge=ridge, base_range=base,
             w=np.concatenate([np.exp((tr["t"] - split.tune_start) / 365), np.full(len(ys), .5)]), Xt=with_text(store, tu, ridge), yt=yt, cid_t=tu["cid"])
    f.parent.mkdir(exist_ok=True)
    joblib.dump(D, f)
    return D


class Intel:
    def fit(self, store, split, log=print, max_rows=900_000):
        t0 = time.time()
        seen = [int(c) for c in store.cids if not store.C[c]["unseen"]]
        D = training_data(store, split, seen, max_rows, log)
        self.ridge = D["ridge"]
        XX, yy, w, Xt, yt = (D[k] for k in ("X", "y", "w", "Xt", "yt"))
        log(f"  training rows {len(yy):,}, tuning rows {len(yt):,} ({time.time() - t0:.0f}s)")
        self.q = fit_quantiles(XX, yy, Xt, yt, w)
        log(f"  post models trained, rounds {[m.best_iteration for ms in self.q.values() for m in ms]} ({time.time() - t0:.0f}s)")
        # Conformal step on tuning posts so the 80% range really holds about 80%.
        lo, hi = self._raw(Xt)[1:]
        self.widen = float(np.quantile(np.maximum(lo - yt, yt - hi), .80))
        self.base_range = D["base_range"]
        log(f"  post head trained, widen {self.widen:+.3f}, tune MAE {np.abs(self._raw(Xt)[0] - yt).mean():.4f} vs usual {np.abs(yt).mean():.4f} ({time.time() - t0:.0f}s)")
        self._fit_plan(store, split, seen, log)
        log(f"  plan head trained ({time.time() - t0:.0f}s)")
        return self

    def _full(self, store, tab):
        return with_text(store, tab, self.ridge)

    def _raw(self, X):
        m, a, b = (np.mean([f.predict(X) for f in self.q[q]], 0) for q in (.5, .1, .9))
        return m, np.minimum(a, m), np.maximum(b, m)

    def predict_posts(self, store, tab):
        """Prediction and range on the rules' scale: log((result+1)/(usual+1))."""
        m, a, b = self._raw(self._full(store, tab))
        shift = np.log((tab["usual"] + 1) / (tab["true_usual"] + 1))        # non-zero only in the three-post test
        return m + shift, a - self.widen + shift, b + self.widen + shift

    # ---- plan head -------------------------------------------------------------------------------
    def _fit_plan(self, store, split, seen, log):
        dates = list(range(TRAIN_START, split.tune_start - 28 + 1, 14))
        P, V = plan_table(store, seen, dates, True), plan_table(store, seen, split.tune_plan_dates, True)
        w = np.exp((P["t"] - split.tune_start) / 365)
        small = dict(BASE, num_leaves=31, min_data_in_leaf=400)
        stop = lambda: [lgb.early_stopping(30, verbose=False)]
        thr = Parallel(3, prefer="threads")
        self.pub = thr(delayed(lgb.train)(dict(small, objective="binary"), lgb.Dataset(P["X"], P["next"][:, k] >= 0, weight=w), 400,
                                          valid_sets=[lgb.Dataset(V["X"], V["next"][:, k] >= 0)], callbacks=stop()) for k in range(3))
        flat = lambda T: (np.repeat(T["X"], 3, 0), np.repeat(T["usual"], 3), T["next"].ravel())
        X, u, r = flat(P); Xv, uv, rv = flat(V)
        ok, okv = r >= 0, rv >= 0
        ratio, ratiov = np.minimum((r[ok] + 1) / (u[ok] + 1), MEAN_CAP), np.minimum((rv[okv] + 1) / (uv[okv] + 1), MEAN_CAP)
        W = np.repeat(w, 3)[ok]
        jobs = {"mean": (dict(objective="tweedie", tweedie_variance_power=1.5), ratio, ratiov)} | {q: (dict(objective="quantile", alpha=q), np.log(ratio), np.log(ratiov)) for q in (.1, .9)}
        fit = dict(zip(jobs, thr(delayed(lgb.train)(dict(small, **o), lgb.Dataset(X[ok], a, weight=W), 400, valid_sets=[lgb.Dataset(Xv[okv], b)], callbacks=stop()) for o, a, b in jobs.values())))
        self.mean, self.pq = fit.pop("mean"), fit
        lv, l, h = np.log(ratiov), self.pq[.1].predict(Xv[okv]), self.pq[.9].predict(Xv[okv])
        self.plan_widen = float(np.quantile(np.maximum(l - lv, lv - h), .80))
        self.mean_ratio_baseline = float(np.average(ratio, weights=W))

    def predict_plan(self, tab):
        """Per creator: expected results of the next 1, 2 and 3 posts, with a low and high estimate per published post."""
        X, u = tab["X"], tab["usual"][:, None]
        pub = np.column_stack([m.predict(X) for m in self.pub])
        pub = np.minimum.accumulate(pub, axis=1)
        mean = self.mean.predict(X)[:, None]
        low = np.exp(self.pq[.1].predict(X) - self.plan_widen)[:, None] * (u + 1) - 1
        high = np.exp(self.pq[.9].predict(X) + self.plan_widen)[:, None] * (u + 1) - 1
        return dict(cid=tab["cid"], t=tab["t"], usual=tab["usual"], publish=pub, per_post=(mean * (u + 1) - 1)[:, 0], low=np.maximum(low[:, 0], 0),
                    high=high[:, 0], ratio=mean[:, 0])

    def save(self, split):
        (WORK / "models").mkdir(exist_ok=True)
        joblib.dump(self, WORK / "models" / f"intel_{split.name}.joblib", compress=3)

    @staticmethod
    def load(split):
        return joblib.load(WORK / "models" / f"intel_{split.name}.joblib")
