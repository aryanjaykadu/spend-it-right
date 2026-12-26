"""Point-in-time features. Nothing here may read a result younger than RESULT_LAG days at time t."""
import re, warnings, zlib
import numpy as np
import scipy.sparse as sp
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
MORE = ["gap_now", "lev30", "lev90", "hit10", "hit30", "flop30", "since_hit", "med7_30", "med150", "q75_150", "dow_rel", "lagcorr", "best3",
        "dv1_minus_usual", "dv1_over4", "subs_g1", "dv12_minus_usual", "like_rate_chg30"]
TITLE = ["like_title", "like_title_n", "like_title_long", "like_title_long_n", "like_title_dur", "like_title_dur_n", "like_title_sd", "like_title_q20", "like_title_q80",
         "nearest", "nearest_rel", "series", "series_n", "word_best", "word_worst", "word_mean", "word_new", "same_start", "same_end", "same_cat", "same_cat_share",
         "same_dur", "prev_sim", "episode_no", "number", "len_rel", "caps_rel", "words_rel"]
PLAN = HIST + WEEKLY + ["month", "cat"]
FULL = HIST + WEEKLY + POST + ["cat"] + MORE + TITLE + ["text_score"]
WIDE, LONG = 150, 400      # how many earlier posts the wider history and the title comparison look back on
EPISODE = re.compile(r"(?i)\b(?:ep|episode|part|pt|day|chapter|vlog|week|#)\W{0,2}(\d{1,4})")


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


def window(day, t, k):
    """The latest k posts that were at least 7 days old at each time t, newest first."""
    end = np.searchsorted(day, t - RESULT_LAG, side="right")
    idx = end[:, None] - 1 - np.arange(k)[None, :]
    return end, np.where(idx >= 0, idx, 0), idx >= 0


def more_history(day, views, likes, t, u, w, k):
    """Wider history: levels by age, hits and flops, weekday habits, the latest week's channel views. u = log(usual + 1)."""
    lv = np.log1p(views)
    _, j, ok = window(day, t, WIDE if k >= USUAL_N else k)
    R = np.where(ok, lv[j], np.nan) - u[:, None]
    r, age = np.where(ok, R, 0), np.where(ok, (t[:, None] - day[j]).astype(float), 1e9)
    level = lambda h: (r * np.exp(-age / h)).sum(1) / (np.exp(-age / h).sum(1) + .3)
    share = lambda m, a: _nan(np.nanmean, np.where(ok[:, :a], m[:, :a], np.nan), axis=1)
    hit = ok & (r > .69)
    since = np.where(hit.any(1), age[np.arange(len(t)), hit.argmax(1)], np.nan)
    seen = np.searchsorted(day, t, side="left")
    gap = np.where((seen > 0) & (k >= USUAL_N), t - day[np.maximum(seen - 1, 0)], np.nan)
    same = ((day[j] - t[:, None]) % 7 == 0) & ok
    d = np.where(ok, R - _nan(np.nanmean, R[:, :30], axis=1)[:, None], 0)[:, :30]
    LR = np.where(ok, np.log((likes[j] + 1) / (views[j] + 10)), np.nan)
    wk = np.full((len(t), 4), np.nan)
    if w is not None and k >= USUAL_N:
        wd, v, s = w
        i = np.searchsorted(wd, t - RESULT_LAG, side="right") - 1
        good = (i >= 0) & (t - wd[np.maximum(i, 0)] <= 45)

        def at(a, back):
            q = np.searchsorted(wd, t - RESULT_LAG - back, side="right") - 1
            return np.where(good & (q >= 0), a[np.maximum(q, 0)], np.nan)
        v0, v1, v4, v12 = (at(v, b) for b in (0, 7, 28, 84))
        ln = lambda x: np.log1p(np.maximum(x, 0))
        wk = np.column_stack([ln(v0 - v1) - u, ln(v0 - v1) - ln((v0 - v4) / 4), ln(at(s, 0)) - ln(at(s, 7)), ln((v0 - v12) / 3) - u])
    return np.column_stack([
        gap, level(30), level(90), share(r > .69, 10), share(r > .69, 30), share(r < -.69, 30), since, _nan(np.nanmedian, np.where(age <= 30, R, np.nan), axis=1),
        _nan(np.nanmedian, R, axis=1), _nan(np.nanquantile, R, .75, axis=1), (r * same).sum(1) / (same.sum(1) + 2), (d[:, 1:] * d[:, :-1]).sum(1) / ((d ** 2).sum(1) + .5),
        _nan(np.nanmax, R[:, :3], axis=1), wk, _nan(np.nanmean, LR[:, :3], axis=1) - _nan(np.nanmedian, LR[:, :30], axis=1)])


def title_history(day, views, dur, titles, kind, i, t, k):
    """How the creator's own earlier posts did when they shared words, opening, ending, length or category with post i.

    Results are taken against the creator's level when each was published, so an old hit on a small channel still counts as a hit.
    """
    n, lv = len(day), np.log1p(views)
    look = k if k < USUAL_N else min(LONG, max(int(np.searchsorted(day, t.max())), 1))
    end, j, ok = window(day, t, look)
    z = lv
    if k >= USUAL_N:
        e, q, seen = window(day, day, USUAL_N)
        z = np.where(e >= 3, np.clip(lv - np.nan_to_num(np.log1p(_nan(np.nanmedian, np.where(seen, views[q], np.nan), axis=1))), -4, 4), 0)
    z = np.round(z * 2 ** 20) / 2 ** 20                                     # on a grid, so running totals are exact and cannot carry a trace of later results
    known = np.maximum(ok[:, :WIDE].sum(1), 1)
    base = np.where(ok, z[j], 0)[:, :WIDE].sum(1) / known
    Z = np.where(ok, z[j] - base[:, None], 0)
    # words: how rare each is for this creator, and how posts using it did
    W = [sorted({x for x in words(s) if len(x) > 1}) for s in titles]
    vocab = {}
    row, col = np.repeat(np.arange(n), [len(x) for x in W]), np.array([vocab.setdefault(x, len(vocab)) for s in W for x in s], np.int64)
    order = np.lexsort((row, col))
    key, total = col[order] * (n + 1) + row[order], np.r_[0, np.cumsum(z[row[order]])]
    B = sp.csr_matrix((np.ones(len(row), np.float32), (row, col)), shape=(n, max(len(vocab), 1)))
    a, wc = np.repeat(np.arange(len(i)), [len(W[x]) for x in i]), np.array([vocab[x] for q in i for x in W[q]], np.int64)
    beg = np.maximum(end - look, 0)
    hi, lo = np.searchsorted(key, wc * (n + 1) + end[a]), np.searchsorted(key, wc * (n + 1) + beg[a])
    used = hi - lo
    rare = np.maximum(np.log(((end - beg)[a] + 1) / (used + .5)), .02)
    effect = (total[hi] - total[lo] - used * base[a]) / (used + 3)
    size = np.bincount(a, rare, len(i)) + 1e-9
    best, worst = np.zeros(len(i)), np.zeros(len(i))
    np.maximum.at(best, a, effect); np.minimum.at(worst, a, effect)
    out = np.full((len(i), len(TITLE)), np.nan)
    put = lambda b, **f: [out.__setitem__((b, TITLE.index(c)), x) for c, x in f.items()]
    put(slice(None), word_best=best, word_worst=worst, word_mean=np.bincount(a, effect * rare, len(i)) / size, word_new=np.bincount(a, rare * (used == 0), len(i)) / size)
    ld, old = np.log1p(np.nan_to_num(dur)), np.arange(look)[None]
    near, far = np.exp(-old / 40), np.exp(-old / 200)
    code = lambda x: np.array([zlib.crc32(" ".join(q).encode()) for q in x])
    W2 = [words(s) for s in titles]
    first, last = code([x[:2] for x in W2]), code([x[-2:] for x in W2])
    ratio = lambda w, r, s: (w * r).sum(1) / (w.sum(1) + s)
    for p in range(0, len(i), 800):
        b = slice(p, min(p + 800, len(i)))
        s, q, m, r, ii = (a >= b.start) & (a < b.stop), j[b], ok[b], Z[b], i[b]
        S = np.asarray((sp.csr_matrix((rare[s].astype(np.float32), (a[s] - b.start, wc[s])), shape=(len(ii), B.shape[1])) @ B.T).todense())
        sim = np.take_along_axis(S, q, 1) / size[b][:, None] * m             # share of this title's rare words found in each earlier title
        gap = np.abs(ld[q] - ld[ii][:, None])
        w, wl, wd = sim ** 2 * near, sim ** 3 * far, sim * np.exp(-3 * gap) * m * near
        mid, top = ratio(w, r, 1e-9), sim.argmax(1)
        ten = np.argsort(-(w + 1e-9 * m), 1, kind="stable")[:, :10]
        q20, q80 = _nan(np.nanquantile, np.where(np.take_along_axis(m, ten, 1), np.take_along_axis(r, ten, 1), np.nan), [.2, .8], axis=1)
        ser = sim > .5
        five = ser & (np.cumsum(ser, 1) <= 5)
        alike = lambda c: (lambda x: np.where(x.any(1), ratio(x * near, r, .5), np.nan))((c[q] == c[ii][:, None]) & m)
        cat = (kind[q] == kind[ii][:, None]) & m
        prev = np.searchsorted(day, t[b]) - 1
        put(b, like_title=ratio(w, r, .15), like_title_n=w.sum(1), like_title_long=ratio(wl, r, .1), like_title_long_n=wl.sum(1), like_title_dur=ratio(wd, r, .15), like_title_dur_n=wd.sum(1),
            like_title_sd=np.where(w.sum(1) > .3, np.sqrt(ratio(w, (r - mid[:, None]) ** 2, 1e-9)), np.nan), like_title_q20=q20, like_title_q80=q80,
            nearest=sim.max(1), nearest_rel=np.where(sim.max(1) > 0, r[np.arange(len(ii)), top], np.nan), series=np.where(five.any(1), ratio(five, r, 1e-9), np.nan), series_n=ser.sum(1),
            same_start=alike(first), same_end=alike(last), same_cat=ratio(cat * near, r, 1), same_cat_share=cat.sum(1) / np.maximum(m.sum(1), 1), same_dur=ratio(np.exp(-(gap / .15) ** 2) * m * near, r, .5))
        if k >= USUAL_N:
            put(b, prev_sim=np.where(prev >= 0, S[np.arange(len(ii)), np.maximum(prev, 0)] / size[b], np.nan))
    E, look30 = [EPISODE.search(titles[x]) for x in i], np.maximum(ok[:, :30].sum(1), 1)
    shape = np.array([(len(s), sum(c.isupper() for c in s) / max(sum(c.isalpha() for c in s), 1), len(s.split())) for s in titles], float)
    rel = shape[i] - np.where(ok[:, :30, None], shape[j[:, :30]], 0).sum(1) / look30[:, None]
    put(slice(None), episode_no=[float(m.group(1)) if m else np.nan for m in E], number=[max((min(float(x), 1e6) for x in re.findall(r"[0-9]+", titles[x])), default=np.nan) for x in i],
        len_rel=rel[:, 0], caps_rel=rel[:, 1], words_rel=rel[:, 2])
    return out


def _posts_one(day, views, likes, dur, titles, w, cat, lo, hi, k, kind=None):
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
    kind = np.zeros(len(day)) if kind is None else kind
    M, T = more_history(day, views, likes, t, F[:, 0], w, k), title_history(day, views, dur, titles, kind, i, t, k)
    X = np.column_stack([F, W, P, np.full(len(i), cat), M, T]).astype(np.float32)
    return i, t, X, usual, true_usual, views[i]


def post_table(store, cids, lo, hi, k=K, jobs=8):
    """One row per scorable post published in [lo, hi]."""
    codes = np.unique(store.category, return_inverse=True)[1]
    def args(c):
        s = store.before(c, hi + 1)
        return (store.day[s], store.views[s], store.likes[s], store.duration[s], store.title[s], store.w.get(c), CATEGORIES.index(store.C[c]["category"]), lo, hi, k, codes[s])
    res = Parallel(jobs, batch_size=32)(delayed(_posts_one)(*args(c)) for c in cids)
    rows = [(c, r) for c, r in zip(cids, res) if r is not None]
    cat = lambda n: np.concatenate([r[n] for _, r in rows])
    return dict(cid=np.concatenate([np.full(len(r[0]), c) for c, r in rows]), row=np.concatenate([store.start[c] + r[0] for c, r in rows]),
                t=cat(1), X=np.vstack([r[2] for _, r in rows]), usual=cat(3), true_usual=cat(4), views=cat(5),
                cols=FULL[:-1])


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
