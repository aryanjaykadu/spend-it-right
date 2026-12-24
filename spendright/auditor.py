"""Campaign Auditor: can we trust this creator's numbers? Looks for bought views, missing history and sudden topic changes."""
from collections import Counter
import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from .config import *
from .features import _nan, history

KINDS = ["inflated results", "missing history", "unrelated recent posts"]
NAMES = ["jump_min", "jump_med", "jump_z", "jump_n", "jump_likes", "bought", "bought_z", "second_jump", "gap_share", "gap_days", "gap_vs_p95", "gap_edge", "gap_second",
         "likes_gap", "likes_gap_each", "likes_gap_views", "likes_gap_rate", "likes_gap_worst", "likes_gap_n", "likes_gap_next", "topic_sim", "topic_sim_z", "topic_min_hist", "cat_match", "level_shift", "dur_shift", "likes_shift", "n", "span", "sd"]


def snapshot(store, cid, before):
    """One creator's history before a day, as plain arrays that a test can alter."""
    s = store.before(cid, before)
    return dict(cid=cid, day=store.day[s].copy(), views=store.views[s].copy(), likes=store.likes[s].copy(), dur=store.duration[s].copy(),
                src=store.src[s].copy(), cat=np.array(store.category[s], object))


def alter(h, kind, rng, donor=None, within=None):
    """The three planted problems from the test rules. within: only inflate a period in the last so many days."""
    h = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in h.items()}
    d = h["day"]
    if kind == 0:                                   # every result x5 in a random two-week period with 2+ posts
        starts = np.arange(d[0], d[-1] - 12)
        n = np.searchsorted(d, starts + 14) - np.searchsorted(d, starts)
        ok = n >= 2
        if within and (ok & (starts >= d[-1] - within)).any():
            ok &= starts >= d[-1] - within
        s = rng.choice(starts[ok])
        m = (d >= s) & (d < s + 14)
        h["views"][m] = h["views"][m] * 5
    elif kind == 1:                                 # delete one continuous stretch covering a third of the history
        L = (d[-1] - d[0]) / 3
        s = rng.uniform(d[0], d[-1] - L)
        m = ~((d >= s) & (d <= s + L))
        h = {k: (v[m] if isinstance(v, np.ndarray) else v) for k, v in h.items()}
    else:                                           # last five posts come from a creator on an unrelated topic
        n = min(5, len(donor["day"]))
        for k in ("views", "likes", "dur", "src", "cat"):
            h[k][-n:] = donor[k][-n:]
    return h


JUMP = np.log(5)


def likes_gap(d, lv, lr, likes, longest=40):
    """Views that jumped without the likes following. Real surges bring likes with them; bought views do not.

    Scores every run of 2+ posts within two weeks by how much better "views x5, likes unchanged" explains it than normal variation.
    """
    n = len(d)
    mid = lambda x: pd.Series(x).rolling(31, center=True, min_periods=5).median().to_numpy()
    ev, el = lv - mid(lv), lr - mid(lr)
    rob = lambda e: 1.4826 * np.median(np.abs(e - np.median(e)))
    vv, vl = max(rob(ev), .3) ** 2, max(rob(el), .15) ** 2 + 1 / (likes + 1)       # few likes = noisy like rate
    L = np.r_[0, np.cumsum((ev * JUMP - JUMP ** 2 / 2) / vv + (-el * JUMP - JUMP ** 2 / 2) / vl)]
    i, m = np.arange(n)[:, None], np.arange(2, longest + 1)[None, :]
    e = i + m
    ok = (e <= n) & (d[np.minimum(e, n) - 1] - d[i] < 14)
    S = np.where(ok, L[np.minimum(e, n)] - L[i], -np.inf)
    if not ok.any():
        return {}
    a, k = np.unravel_index(S.argmax(), S.shape)
    b = a + k + 2
    far = (np.arange(n) + longest < a) | (np.arange(n) > b)
    rest = S[far].max() if far.any() else 0.0
    return dict(likes_gap=S[a, k], likes_gap_each=S[a, k] / (b - a), likes_gap_views=ev[a:b].mean(), likes_gap_rate=el[a:b].mean(), likes_gap_worst=np.minimum(ev[a:b], -el[a:b]).min(),
                likes_gap_n=b - a, likes_gap_next=rest if np.isfinite(rest) else 0.0)


def features(h, P):
    """h: one creator's history. P: meaning vectors of their last 60 posts."""
    d, v, src = h["day"].astype(float), h["views"], h["src"]
    lv, lr = np.log1p(v), np.log((np.nan_to_num(h["likes"]) + 1) / (v + 10))
    n = len(d)
    out = dict.fromkeys(NAMES, np.nan)
    if n < 12:
        return [out[k] for k in NAMES]
    # 1. Two-week windows standing above the posts on both sides
    i = np.arange(n)
    j = np.searchsorted(d, d + 14)                   # window = posts i..j-1
    sd = 1.4826 * np.median(np.abs(np.diff(lv))) / np.sqrt(2) + .15
    # Cheap window averages first; exact medians only for the most suspicious windows.
    cs, cl = np.r_[0, np.cumsum(lv)], np.r_[0, np.cumsum(lr)]
    lo, hi = np.maximum(i - 8, 0), np.minimum(j + 8, n)
    ns = np.maximum((i - lo) + (hi - j), 1)
    avg = lambda c: (c[j] - c[i]) / (j - i) - ((c[i] - c[lo]) + (c[hi] - c[j])) / ns
    up, lk = avg(cs), avg(cl)
    good = np.flatnonzero(((j - i) >= 2) & (ns >= 4))
    look = set(good[np.argsort(-up[good])[:25]]) | set(good[np.argsort(-np.minimum(up, -lk)[good])[:25]])
    best = []
    for a in look:
        b = j[a]
        side, sl = np.r_[lv[lo[a]:a], lv[b:hi[a]]], np.r_[lr[lo[a]:a], lr[b:hi[a]]]
        w, ref = lv[a:b], np.median(side)
        jm, k = np.median(w) - ref, np.median(lr[a:b]) - np.median(sl)
        best.append((np.min(w) - ref, jm, jm / sd, b - a, k, min(jm, -k)))
    if best:
        B = np.array(best)
        k, q = B[:, 1].argmax(), B[:, 5].argmax()
        out.update(jump_min=B[:, 0].max(), jump_med=B[k, 1], jump_z=B[:, 2].max(), jump_n=B[q, 3], jump_likes=B[k, 4], bought=B[q, 5], bought_z=B[q, 5] / (np.std(np.diff(lr)) + .1),
                   second_jump=np.sort(B[:, 5])[-min(len(B), 15)])
    out.update(likes_gap(d, lv, lr, np.nan_to_num(h["likes"])))
    # 2. Silence
    g = np.diff(d); span = max(d[-1] - d[0], 1); o = np.argsort(-g)
    out.update(gap_share=g[o[0]] / span, gap_days=g[o[0]], gap_vs_p95=g[o[0]] / (np.quantile(g, .95) + 1), gap_edge=min(o[0] + 1, n - 1 - o[0]) / n,
               gap_second=g[o[1]] / span if len(g) > 1 else 0)
    # 3. Last five posts against everything before
    last, prev = P[-5:], P[:-5]
    c = prev.mean(0); c /= max(np.linalg.norm(c), 1e-9)
    sims = prev @ c
    blocks = np.array([sims[a:a + 5].mean() for a in range(0, len(sims) - 4, 5)])
    s5 = float((last @ c).mean())
    usual_cat = Counter(h["cat"][:-5]).most_common(1)[0][0]
    out.update(topic_sim=s5, topic_sim_z=(s5 - blocks.mean()) / (blocks.std() + .05), topic_min_hist=blocks.min(), cat_match=np.mean(h["cat"][-5:] == usual_cat),
               level_shift=(np.median(lv[-5:]) - np.median(lv[-25:-5])) / sd, dur_shift=abs(np.median(np.log1p(np.nan_to_num(h["dur"][-5:]))) - np.median(np.log1p(np.nan_to_num(h["dur"][-25:-5])))),
               likes_shift=abs(np.median(lr[-5:]) - np.median(lr[-25:-5])), n=n, span=span, sd=sd)
    return [out[k] for k in NAMES]


def _some(hs, Ps):
    return [features(h, P) for h, P in zip(hs, Ps)]


def feature_table(hists, text, jobs=8, chunk=800):
    """Features for many histories: meaning vectors in bulk, the rest across processes."""
    from joblib import Parallel, delayed
    out = []
    for a in range(0, len(hists), chunk):
        hs = hists[a:a + chunk]
        rows = [h["src"][-60:] for h in hs]
        V = np.split(text.post_vectors(np.concatenate(rows)).astype(np.float32), np.cumsum([len(r) for r in rows])[:-1])
        if len(hs) < 150:
            out += _some(hs, V)
        else:
            for r in Parallel(jobs)(delayed(_some)(hs[i:i + 50], V[i:i + 50]) for i in range(0, len(hs), 50)):
                out += r
    return np.array(out)


def baseline_jump(h):
    """Largest value of min(two posts in a row / usual result)."""
    d, v = h["day"], h["views"]
    F, usual, *_ = history(d, v, h["likes"], np.nan_to_num(h["dur"]), d)
    ok = np.searchsorted(d, d - RESULT_LAG, side="right") >= USUAL_N
    r = np.where(ok, (v + 1) / (usual + 1), 0)
    return float(np.minimum(r[1:], r[:-1]).max()) if len(r) > 1 else 0.0


def unrelated_donor(store, text, cid, before, rng, centroid):
    for _ in range(200):
        o = int(rng.choice(centroid["cids"]))
        if o != cid and centroid["v"][centroid["at"][o]] @ centroid["v"][centroid["at"][cid]] < 0.15:
            return snapshot(store, o, before)
    return snapshot(store, int(centroid["cids"][np.argmin(centroid["v"] @ centroid["v"][centroid["at"][cid]])]), before)      # none clearly unrelated: the least similar


def centroids(store, text, cids, before):
    out = []
    for c in cids:
        s = store.before(int(c), before)
        m = text.post_vectors(store.src[max(s.start, s.stop - 60):s.stop]).mean(0)
        out.append(m / max(np.linalg.norm(m), 1e-9))
    return dict(cids=np.array(cids), v=np.array(out), at={int(c): i for i, c in enumerate(cids)})


class Auditor:
    THRESHOLD = 0.5

    def fit(self, store, text, split, n_creators=4500, jobs=8):
        """Learn from creators we alter ourselves. These creators are never used in the auditor's test draws."""
        rng = np.random.default_rng(SEED + 1)
        seen = np.array([c for c in store.cids if not store.C[int(c)]["unseen"]])
        self.build_cids = np.sort(rng.choice(seen, min(n_creators, int(len(seen) * .65)), replace=False))
        cut = split.tune_start
        cen = centroids(store, text, self.build_cids, cut)
        H, y = [], []
        for c in self.build_cids:
            h = snapshot(store, int(c), cut)
            if len(h["day"]) < 40:
                continue
            H.append(h); y.append(0)
            for k in (0, 0, 0, 1, 2):                     # inflated results are the hardest to spot, so they get more examples
                try:
                    H.append(alter(h, k, rng, unrelated_donor(store, text, int(c), cut, rng, cen) if k == 2 else None)); y.append(k + 1)
                except (ValueError, RuntimeError):
                    pass
        X = feature_table(H, text); y = np.array(y)
        w = np.where(y == 0, 1.0, np.array([1, .1, .3, .4])[y] * .25)          # 20% of creators altered, in the test's proportions
        p = dict(objective="multiclass", num_class=4, verbosity=-1, learning_rate=.04, num_leaves=23, min_data_in_leaf=30, feature_fraction=.7, bagging_fraction=.8,
                 bagging_freq=1, lambda_l2=5, seed=SEED, deterministic=True, num_threads=8)
        self.model = lgb.train(p, lgb.Dataset(X, y, weight=w), 400)
        return self

    def score(self, hists, text):
        """Probability of any problem, and of each kind."""
        P = self.model.predict(feature_table(hists, text))
        return 1 - P[:, 0], P[:, 1:]

    def test(self, store, text, before, draws=20, seed=SEED + 99):
        """The rules' test: 50 creators, 10 altered (3/3/4), flag the 10 least trusted; averaged over 20 draws."""
        rng = np.random.default_rng(seed)
        pool = np.array([c for c in np.setdiff1d(store.cids, self.build_cids) if (lambda s: s.stop - s.start >= 40)(store.before(int(c), before))])
        cen = centroids(store, text, pool, before)
        rows = []
        for _ in range(draws):
            pick = rng.choice(pool, 50, replace=False)
            hs = [snapshot(store, int(c), before) for c in pick]
            kinds = [0] * 3 + [1] * 3 + [2] * 4
            for i, k in enumerate(kinds):
                hs[i] = alter(hs[i], k, rng, unrelated_donor(store, text, int(pick[i]), before, rng, cen) if k == 2 else None)
            ours = set(np.argsort(-self.score(hs, text)[0])[:10]); base = set(np.argsort([-baseline_jump(h) for h in hs])[:10])
            rows.append([sum(i in s for i in r) for s in (ours, base) for r in (range(10), range(3), range(3, 6), range(6, 10))])
        m = np.mean(rows, 0)
        return dict(ours=dict(total=m[0], inflated=m[1], missing=m[2], unrelated=m[3]), baseline=dict(total=m[4], inflated=m[5], missing=m[6], unrelated=m[7]), draws=draws)

    def save(self, split):
        joblib.dump(self, WORK / "models" / f"auditor_{split.name}.joblib")

    @staticmethod
    def load(split):
        return joblib.load(WORK / "models" / f"auditor_{split.name}.joblib")
