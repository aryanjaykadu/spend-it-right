"""Term index over titles and tags, plus topic vectors learned from how creators use words together."""
from collections import Counter
import joblib
import numpy as np
import scipy.sparse as sp
from joblib import Parallel, delayed
from sklearn.decomposition import TruncatedSVD
from .config import *
from .features import words

GENERIC = set("""a an the and or of to in on for with at by from is are was be my your our you i we me he she it this that these those how what why when who
do does did not no yes new best top video videos youtube channel subscribe official full hd 4k live 2015 2016 2017 2018 2019 2020 vs part episode ep day week
year first last get got make making made can will all more most very just like so up out about into over after before off one two three funny amazing awesome
free good great big real time tv show vlogs vlog vlogger daily life people us uk usa english review reviews tutorial tips guide watch online viral trending
ft feat if as im dont its thing things way really ever never every world you're i'm don't it's let lets go going back old vs. 1 2 3 4 5 6 7 8 9 10 100 000 s t m
family kids fun challenge reaction try trying trailer update news story stories music song intro clip clips highlights compilation content creator
thank thanks you're hello hey hi welcome gift stuff questions answers q&a ask everything nothing something part1 part2 2k 60fps 1080p 720p
youtuber youtubers sub subs subscribers comment share follow instagram twitter facebook snapchat patreon link giveaway http https www com""".split())


def terms(title, tags):
    out = set()
    for seg in [title] + tags.split(","):
        w = words(seg)
        out.update(w)
        out.update(f"{a} {b}" for a, b in zip(w, w[1:]))
    return out


def _count(titles, tags, cids):
    """Distinct-creator count per term within a chunk whose creators are not split across chunks."""
    per, tagc = {}, {}
    for t, g, c in zip(titles, tags, cids):
        per.setdefault(c, set()).update(terms(t, g))
        tagc.setdefault(c, set()).update(" ".join(words(x)) for x in g.split(","))
    return Counter(x for s in per.values() for x in s), Counter(x for s in tagc.values() for x in s if x)


def _index(titles, tags, vocab):
    ind, ptr = [], [0]
    for t, g in zip(titles, tags):
        ind.extend(vocab[x] for x in terms(t, g) if x in vocab)
        ptr.append(len(ind))
    return np.array(ind, np.int32), np.array(ptr, np.int64)


class TextIndex:
    """M[post, term] = 1 when the title or tags contain the term."""

    def build(self, store, fit_cids, before, min_creators=12, size=30_000, dims=128, jobs=8):
        cuts = [store.start[int(c)] for c in store.cids if int(c) in store.start][::max(1, len(store.cids) // 64)] + [len(store.title)]
        fit = np.isin(store.cid, fit_cids) & (store.day < before)
        chunks = [np.arange(a, b)[fit[a:b]] for a, b in zip(cuts, cuts[1:])]
        res = Parallel(jobs)(delayed(_count)([store.title[i] for i in c], [store.tags[i] for i in c], store.cid[c].tolist()) for c in chunks if len(c))
        n, tagn = Counter(), Counter()
        for a, b in res:
            n.update(a); tagn.update(b)
        good = [t for t, c in sorted(n.items(), key=lambda x: (-x[1], x[0])) if c >= min_creators and not all(w in GENERIC for w in t.split()) and len(t) > 2 and not t.replace(" ", "").isdigit()]
        self.vocab = {t: i for i, t in enumerate(good[:size])}
        self.names = list(self.vocab)
        self.creators_using = np.array([n[t] for t in self.names])
        self.tag_creators = np.array([tagn[t] for t in self.names])
        self.extend(store, jobs, cuts)
        # Topic vectors: creators x terms, weighted, then reduced. Words used by the same creators end up close.
        rows = np.flatnonzero(fit)
        G = sp.csr_matrix((np.ones(len(rows)), (store.cid[rows], np.arange(len(rows)))), shape=(int(store.cid.max()) + 1, len(rows)))
        A = (G @ self.M[rows]).tocsr().astype(np.float64)
        A.data = np.log1p(A.data)
        self.idf = np.log(A.shape[0] / (1 + np.asarray((A > 0).sum(0)).ravel()))
        A = A @ sp.diags(self.idf)
        A = sp.diags(1 / np.maximum(np.sqrt(np.asarray(A.multiply(A).sum(1)).ravel()), 1e-9)) @ A
        svd = TruncatedSVD(dims, random_state=SEED).fit(A)
        V = svd.components_.T * np.sqrt(svd.singular_values_)
        self.vec = (V / np.maximum(np.linalg.norm(V, axis=1, keepdims=True), 1e-9)).astype(np.float32)
        return self

    def extend(self, store, jobs=8, cuts=None):
        cuts = cuts or list(range(0, len(store.title), 25_000)) + [len(store.title)]
        parts = Parallel(jobs)(delayed(_index)(store.title[a:b], store.tags[a:b], self.vocab) for a, b in zip(cuts, cuts[1:]) if b > a)
        ind = np.concatenate([p[0] for p in parts])
        off = np.cumsum([0] + [len(p[0]) for p in parts])
        ptr = np.concatenate([[0]] + [p[1][1:] + o for p, o in zip(parts, off)])
        self.M = sp.csr_matrix((np.ones(len(ind), np.float32), ind, ptr), shape=(len(ptr) - 1, len(self.vocab)))
        self.M.sort_indices()
        return self

    def post_vectors(self, rows):
        X = self.M[rows] @ sp.diags(self.idf.astype(np.float32)) @ self.vec
        return X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-9)

    def lookup(self, phrase):
        """Vector for any phrase: the phrase itself if known, else the average of its known words."""
        p = " ".join(words(phrase))
        if p in self.vocab:
            return self.vec[self.vocab[p]]
        ids = [self.vocab[w] for w in p.split() if w in self.vocab]
        ids += [self.vocab[w[:-1]] for w in p.split() if w not in self.vocab and w.endswith("s") and w[:-1] in self.vocab]
        if not ids:
            return None
        v = (self.vec[ids] * self.idf[ids][:, None]).sum(0)
        return v / max(np.linalg.norm(v), 1e-9)

    def expand(self, phrase, k=30, floor=0.62):
        """Terms that creators use in the same breath as this phrase."""
        v = self.lookup(phrase)
        if v is None:
            return {}
        s = self.vec @ v
        top = np.argsort(-s)[:k]
        out = {self.names[i]: float(s[i]) for i in top if s[i] >= floor}
        p = " ".join(words(phrase))
        if p in self.vocab:
            out[p] = 1.0
        return out

    def save(self, split):
        joblib.dump(self, WORK / "models" / f"text_{split.name}.joblib")

    @staticmethod
    def load(split, store=None):
        """With a store, the index is lined up with exactly its posts. The final test loads more posts than the index was built on."""
        t = joblib.load(WORK / "models" / f"text_{split.name}.joblib")
        if store is not None:
            t.cover(store)
            rows = np.flatnonzero(store.day < split.tune_start)[::50]
            t.mu = t.post_vectors(rows).mean(0)            # the "average video"; without removing it, everything looks a little related
        return t

    def away(self, V):
        """Directions with the average video taken out, so that closeness means a shared subject."""
        V = np.atleast_2d(V) - self.mu
        return (V / np.maximum(np.linalg.norm(V, axis=1, keepdims=True), 1e-9)).astype(np.float32)

    def cover(self, store):
        if self.M.shape[0] != len(store.title):          # built on the open posts, in the same order, unless later weeks were added
            self.extend(store)
        return self
