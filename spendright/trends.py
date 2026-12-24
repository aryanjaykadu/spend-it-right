"""Trend Scout: which topics will grow over the next four weeks?"""
import joblib
import lightgbm as lgb
import numpy as np
import scipy.sparse as sp
from .config import *

N_TOPICS = 400


def growth(nxt, last):
    return (nxt + 5) / (last + 5)


class TrendScout:
    def choose_topics(self, store, text, split):
        """Topics are fixed from posts before the test period: words creators themselves use as tags."""
        seen = np.array([not store.C[int(c)]["unseen"] for c in store.cids])
        self.seen_cids = store.cids[seen]
        rows = np.flatnonzero(np.isin(store.cid, self.seen_cids) & (store.day < split.test_start) & (store.day >= split.test_start - 365))
        M = text.M[rows]
        posts = np.asarray(M.sum(0)).ravel()
        cand = np.flatnonzero((text.tag_creators >= 25) & (posts >= 150))
        cand = cand[np.argsort(-text.tag_creators[cand])][:1500]
        A = M[:, cand].tocsc()
        inter = (A.T @ A).toarray()
        n = np.diag(inter)
        J = inter / (n[:, None] + n[None, :] - inter)
        chosen = []
        for i in range(len(cand)):                       # drop near-duplicates such as "make up" / "makeup tutorial"
            if len(chosen) < N_TOPICS and (not chosen or J[i, chosen].max() < 0.45):
                chosen.append(i)
        self.topic_ids = cand[chosen]
        self.topics = [text.names[i] for i in self.topic_ids]
        return self

    def counts(self, store, text, upto):
        """Posts per topic per week. Week w covers days [monday0 + 7w, +6]."""
        self.monday0 = HISTORY_START + (4 - HISTORY_START) % 7        # first Monday
        rows = np.flatnonzero(np.isin(store.cid, self.seen_cids) & (store.day >= self.monday0) & (store.day < upto))
        wk = (store.day[rows] - self.monday0) // 7
        W = sp.csr_matrix((np.ones(len(rows)), (wk, np.arange(len(rows)))), shape=(int((upto - self.monday0) // 7), len(rows)))
        A = text.M[store.src[rows]]
        return np.asarray((W @ A[:, self.topic_ids]).todense()).T, np.asarray(W.sum(1)).ravel()

    def features(self, C, tot, d):
        w = (d - self.monday0) // 7
        s = lambda a, b: C[:, max(a, 0):max(b, 0)].sum(1)
        T = lambda a, b: tot[max(a, 0):max(b, 0)].sum()
        lg = lambda a, b: np.log((a + 5) / (b + 5))
        c1, c4, p4, c8 = s(w - 1, w), s(w - 4, w), s(w - 8, w - 4), s(w - 8, w)
        yr, yr2 = w - 52, w - 104
        ly = lg(s(yr, yr + 4), s(yr - 4, yr)) if yr >= 4 else np.full(len(C), np.nan)       # same weeks one year ago
        ly2 = lg(s(yr2, yr2 + 4), s(yr2 - 4, yr2)) if yr2 >= 4 else np.full(len(C), np.nan)
        ly_wide = lg(s(yr - 1, yr + 5) / 1.5, s(yr - 6, yr) / 1.5) if yr >= 6 else np.full(len(C), np.nan)
        lvl = lg(c4, s(w - 26, w) / 6.5)
        yoy = lg(c4, s(yr - 4, yr)) if yr >= 4 else np.full(len(C), np.nan)
        r = np.log1p(C[:, max(w - 12, 0):w])
        base = np.log((T(w - 4, w) + 5) / (T(w - 8, w - 4) + 5))
        woy = 2 * np.pi * ((d + 3) % 365.25) / 365.25
        o = np.ones(len(C))
        X = np.column_stack([np.log1p(c1), np.log1p(c4), np.log1p(c8), lg(c4, p4) - base, lg(c1 * 4, c4), lvl, ly, ly2, ly_wide, yoy, r.std(1),
                             np.polyfit(np.arange(r.shape[1]), r.T, 1)[0], np.sin(woy) * o, np.cos(woy) * o])
        return X, c4, p4, c8 >= 10

    def dataset(self, C, tot, dates):
        Xs, ys, gs = [], [], []
        for d in dates:
            X, c4, _, ok = self.features(C, tot, d)
            w = (d - self.monday0) // 7
            g = growth(C[:, w:w + 4].sum(1), c4)[ok]
            Xs.append(X[ok]); gs.append(np.log(g)); ys.append((np.argsort(np.argsort(-g)) < .2 * len(g)).astype(float))
        return np.vstack(Xs), np.concatenate(ys), np.concatenate(gs)

    def fit(self, store, text, split):
        self.choose_topics(store, text, split)
        C, tot = self.counts(store, text, split.test_start)
        first = self.monday0 + 7 * 60
        train = list(range(first, split.tune_start - 27, 7))
        X, y, g = self.dataset(C, tot, train)
        p = dict(verbosity=-1, learning_rate=.03, num_leaves=15, min_data_in_leaf=80, feature_fraction=.7, bagging_fraction=.7, bagging_freq=1,
                 lambda_l2=10, seed=SEED, deterministic=True, num_threads=8)
        self.clf = lgb.train(dict(p, objective="binary"), lgb.Dataset(X, y), 250)
        self.reg = lgb.train(dict(p, objective="regression"), lgb.Dataset(X, np.clip(g, -2, 2)), 250)
        return self

    def forecast(self, C, tot, d):
        """Score and predicted growth for every eligible topic on day d, using only earlier weeks."""
        X, c4, p4, ok = self.features(C, tot, d)
        rank = lambda v: np.argsort(np.argsort(v)) / max(len(v) - 1, 1)
        chance, g = self.clf.predict(X), np.exp(self.reg.predict(X))
        score = np.full(len(X), -np.inf)
        score[ok] = rank(chance[ok]) + rank(g[ok])
        return dict(score=score, growth=g, chance=chance, last4=c4, past=np.where(ok, growth(c4, p4), -np.inf), ok=ok)

    def test(self, store, text, dates, upto):
        """Hits out of 10: how many of the top 10 land in the fastest-growing 20%."""
        C, tot = self.counts(store, text, upto)
        out = []
        for d in dates:
            f = self.forecast(C, tot, d)
            w = (d - self.monday0) // 7
            g = np.where(f["ok"], growth(C[:, w:w + 4].sum(1), f["last4"]), -np.inf)
            n = int(f["ok"].sum())
            top = set(np.argsort(-g)[:int(round(.2 * n))])
            pick = np.argsort(-f["score"])[:10]
            out.append(dict(date=iso(d), topics=n, hits=len(top & set(pick)), last_month=len(top & set(np.argsort(-f["past"])[:10])), random=2.0,
                            picks=[self.topics[i] for i in pick]))
        return out

    def save(self, split):
        joblib.dump(self, WORK / "models" / f"trends_{split.name}.joblib")

    @staticmethod
    def load(split):
        return joblib.load(WORK / "models" / f"trends_{split.name}.joblib")
