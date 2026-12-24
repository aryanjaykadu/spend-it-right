"""Point-in-time features. Nothing here may read a result younger than RESULT_LAG days at time t."""
import re, warnings, zlib
import numpy as np
from joblib import Parallel, delayed
from .config import *

WORD = re.compile(r"[a-z0-9']+")
K = 50
HIST = ["log_usual", "n_hist", "rel1", "rel2", "rel3", "mean3", "mean5", "mean10", "mean20", "mean50", "med3", "med5", "med20", "med50",
        "sd10", "sd30", "q10_30", "q90_30", "slope10", "slope30", "ewma", "days_since", "span10", "n7", "n28", "n90", "gap_med",
        "like_rate10", "like_rate_chg", "dur_med"]
WEEKLY = ["log_subs", "usual_minus_subs", "subs_g4", "subs_g12", "dv4_minus_usual", "dv_g4", "dv_minus_subs"]
POST = ["dur", "dur_rel", "dur_sim_rel", "title_sim_rel", "title_sim_max", "title_len", "title_words", "caps", "digits", "excl", "quest",
        "hash", "pipe", "episode", "dow", "month"]
PLAN = HIST + WEEKLY + ["month", "cat"]
FULL = HIST + WEEKLY + POST + ["cat", "text_score"]


def words(s):
    return WORD.findall(s.lower())


def signature(title):
    """256-bit hashed bag of words, so title overlap can be computed in bulk."""
    sig = np.zeros(4, np.uint64)
    for w in set(words(title)):
        if len(w) > 2:
            h = zlib.crc32(w.encode()) & 255
            sig[h >> 6] |= np.uint64(1) << np.uint64(h & 63)
    return sig


def title_stats(t):
    letters = sum(c.isalpha() for c in t)
    return (len(t), len(t.split()), sum(c.isupper() for c in t) / max(letters, 1), sum(c.isdigit() for c in t), t.count("!"),
            t.count("?"), t.count("#"), t.count("|") + t.count("-"), float(bool(re.search(r"(?i)\b(ep|episode|part|pt|day|#)\W?\d+", t))))


def _nan(f, *a, **k):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return f(*a, **k)


def history(day, views, likes, dur, t, k=K):
    """History features at times t (sorted or not) for one creator. Returns (features, usual, index matrix, relative results)."""
    lv = np.log1p(views)
    end = np.searchsorted(day, t - RESULT_LAG, side="right")          # posts at least 7 days old
    idx = end[:, None] - 1 - np.arange(k)[None, :]
    ok = idx >= 0
    j = np.where(ok, idx, 0)
    V = np.where(ok, views[j] if len(day) else 0.0, np.nan)
    usual = _nan(np.nanmedian, V[:, :USUAL_N], axis=1)
    u = np.log1p(usual)
    R = np.where(ok, lv[j], np.nan) - u[:, None]                       # newest first
    D = np.where(ok, day[j].astype(float), np.nan)
    n = ok.sum(1)
    x = np.arange(k, dtype=float)

    def slope(m):
        m = min(m, k)
        r, w = R[:, :m], ok[:, :m]
        xm = np.where(w, -x[:m], np.nan)
        xc = xm - _nan(np.nanmean, xm, axis=1)[:, None]
        return _nan(np.nansum, xc * r, axis=1) / np.maximum(np.nansum(xc ** 2, axis=1), 1e-9)

    w = np.exp(-x / 6)[None, :] * ok
    seen = np.searchsorted(day, t, side="left")                        # existence of a post is known at once
    since = lambda a: seen - np.searchsorted(day, t - a, side="left")
    LR = np.where(ok, np.log((likes[j] + 1) / (views[j] + 10)), np.nan)
    m = lambda a: _nan(np.nanmean, R[:, :a], axis=1)
    md = lambda a: _nan(np.nanmedian, R[:, :a], axis=1)
    gaps = -np.diff(D[:, :21], axis=1)
    F = np.column_stack([
        u, n, R[:, 0], R[:, 1] if k > 1 else np.nan * u, R[:, 2] if k > 2 else np.nan * u, m(3), m(5), m(10), m(20), m(50), md(3), md(5), md(20), md(50),
        _nan(np.nanstd, R[:, :10], axis=1), _nan(np.nanstd, R[:, :30], axis=1), _nan(np.nanquantile, R[:, :30], .1, axis=1), _nan(np.nanquantile, R[:, :30], .9, axis=1),
        slope(10), slope(30), np.nansum(np.where(ok, R, 0) * w, axis=1) / np.maximum(w.sum(1), 1e-9),
        t - D[:, 0], D[:, 0] - _nan(np.nanmin, D[:, :10], axis=1), since(7), since(28), since(90), _nan(np.nanmedian, gaps, axis=1),
        _nan(np.nanmean, LR[:, :10], axis=1), _nan(np.nanmean, LR[:, :3], axis=1) - _nan(np.nanmean, LR[:, 3:20], axis=1) if k > 3 else np.nan * u,
        _nan(np.nanmedian, np.where(ok, np.log1p(dur[j]), np.nan)[:, :20], axis=1)])
    if k < 10:                                                         # three-post test: hide cadence beyond those posts
        for c in ("n7", "n28", "n90"):
            F[:, HIST.index(c)] = np.nan
    return F, usual, j, ok, R


def weekly(w, t, u):
    """Subscriber and channel-view growth from weekly snapshots taken at least 7 days before t."""
    out = np.full((len(t), len(WEEKLY)), np.nan)
    if w is None:
        return out
    d, v, s = w
    i = np.searchsorted(d, t - RESULT_LAG, side="right") - 1
    ok = i >= 0
    stale = ok & (t - d[np.maximum(i, 0)] > 45)
    ok &= ~stale

    def at(a, back):
        jj = np.searchsorted(d, t - RESULT_LAG - back, side="right") - 1
        return np.where(ok & (jj >= 0), a[np.maximum(jj, 0)], np.nan)

    s0, v0, v4, v8 = at(s, 0), at(v, 0), at(v, 28), at(v, 56)
    g = lambda a, b: np.log1p(np.maximum(a, 0)) - np.log1p(np.maximum(b, 0))
    dv, dv_prev = np.maximum(v0 - v4, 0), np.maximum(v4 - v8, 0)
    ls = np.log1p(s0)
    return np.column_stack([ls, u - ls, g(s0, at(s, 28)), g(s0, at(s, 84)), np.log1p(dv) - u, g(dv, dv_prev), np.log1p(dv) - ls])


def month_of(t):
    return (np.asarray(t, "datetime64[D]").astype("datetime64[M]").astype(int) % 12 + 1).astype(float)


def post_features(day, dur, sigs, stats, i, t, j, ok, R):
    ld = np.log1p(np.nan_to_num(dur))
    base = _nan(np.nanmedian, np.where(ok, ld[j], np.nan)[:, :20], axis=1)
    wd = np.exp(-np.abs(ld[j] - ld[i][:, None]) * 3) * ok * np.exp(-np.arange(j.shape[1]) / 25)
    r = np.where(ok, R, 0)
    dur_sim = (wd * r).sum(1) / (wd.sum(1) + .3)
    a, b = sigs[i][:, None, :], sigs[j]
    inter = np.bitwise_count(a & b).sum(-1).astype(float)
    sim = inter / np.maximum(np.bitwise_count(a | b).sum(-1), 1) * ok
    wt = sim ** 2 * np.exp(-np.arange(j.shape[1]) / 25)
    title_sim = (wt * r).sum(1) / (wt.sum(1) + .05)
    dow = (t + 3) % 7
    return np.column_stack([ld[i], ld[i] - base, dur_sim, title_sim, sim.max(1), stats[i], dow, month_of(t)])


def _posts_one(day, views, likes, dur, titles, w, cat, lo, hi, k):
    i = np.flatnonzero((day >= lo) & (day <= hi))
    if not len(i):
        return None
    t = day[i]
    F, usual, j, ok, R = history(day, views, likes, dur, t, k)
    keep = np.searchsorted(day, t - RESULT_LAG, side="right") >= USUAL_N       # rule 6
    i, t, F, usual, j, ok, R = i[keep], t[keep], F[keep], usual[keep], j[keep], ok[keep], R[keep]
    if not len(i):
        return None
    sigs = np.array([signature(x) for x in titles])
    stats = np.array([title_stats(x) for x in titles], float)
    P = post_features(day, dur, sigs, stats, i, t, j, ok, R)
    W = weekly(None if k < 10 else w, t, F[:, 0])
    true_usual = usual if k >= USUAL_N else history(day, views, likes, dur, t, USUAL_N)[1]
    X = np.column_stack([F, W, P, np.full(len(i), cat)]).astype(np.float32)
    return i, t, X, usual, true_usual, views[i]


def post_table(store, cids, lo, hi, k=K, jobs=8):
    """One row per scorable post published in [lo, hi]."""
    def args(c):
        s = store.before(c, hi + 1)
        return (store.day[s], store.views[s], store.likes[s], store.duration[s], store.title[s], store.w.get(c), CATEGORIES.index(store.C[c]["category"]), lo, hi, k)
    res = Parallel(jobs, batch_size=32)(delayed(_posts_one)(*args(c)) for c in cids)
    rows = [(c, r) for c, r in zip(cids, res) if r is not None]
    cat = lambda n: np.concatenate([r[n] for _, r in rows])
    return dict(cid=np.concatenate([np.full(len(r[0]), c) for c, r in rows]), row=np.concatenate([store.start[c] + r[0] for c, r in rows]),
                t=cat(1), X=np.vstack([r[2] for _, r in rows]), usual=cat(3), true_usual=cat(4), views=cat(5),
                cols=HIST + WEEKLY + POST + ["cat"])


def _plans_one(day, views, likes, dur, w, cat, dates, horizon_known):
    t = np.asarray(dates)
    F, usual, *_ = history(day, views, likes, dur, t)
    keep = (np.searchsorted(day, t - RESULT_LAG, side="right") >= USUAL_N) & (F[:, HIST.index("n28")] >= 3)
    if not keep.any():
        return None
    t, F, usual = t[keep], F[keep], usual[keep]
    X = np.column_stack([F, weekly(w, t, F[:, 0]), month_of(t), np.full(len(t), cat)]).astype(np.float32)
    nxt = np.full((len(t), 3), np.nan)
    if horizon_known:                                                   # what the next three posts within 28 days earned
        a, b = np.searchsorted(day, t), np.searchsorted(day, t + 28)
        for q in range(3):
            pub = a + q < b
            nxt[:, q] = np.where(pub, views[np.minimum(a + q, len(day) - 1)], -1)   # -1 = never published
    return t, X, usual, nxt


def plan_table(store, cids, dates, outcomes, jobs=8):
    """One row per creator and plan date (creators with 3+ posts in the previous 28 days)."""
    last = max(dates) + (28 if outcomes else 0)
    def args(c):
        s = store.before(c, last)
        return (store.day[s], store.views[s], store.likes[s], store.duration[s], store.w.get(c), CATEGORIES.index(store.C[c]["category"]), dates, outcomes)
    res = Parallel(jobs, batch_size=32)(delayed(_plans_one)(*args(c)) for c in cids)
    rows = [(c, r) for c, r in zip(cids, res) if r is not None]
    if not rows:
        return dict(cid=np.zeros(0, int), t=np.zeros(0, int), X=np.zeros((0, len(PLAN)), np.float32), usual=np.zeros(0), next=np.zeros((0, 3)))
    cat = lambda n: np.concatenate([r[n] for _, r in rows])
    return dict(cid=np.concatenate([np.full(len(r[0]), c) for c, r in rows]), t=cat(0), X=np.vstack([r[1] for _, r in rows]), usual=cat(2), next=np.vstack([r[3] for _, r in rows]))
