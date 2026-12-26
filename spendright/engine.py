"""Puts the three agents and the planner together for one brief and one plan date."""
import numpy as np
from .auditor import Auditor, alter, centroids, snapshot, unrelated_donor
from .brief import CLOSEST, ON_TOPIC, expand, fit_scores, fits, recent_posts
from .config import *
from .features import HIST, plan_table
from .intel import Intel
from .planner import CAUTION, best_plan, check
from .store import from_histories
from .suits import suits
from .text import TextIndex
from .trends import TrendScout, growth

# Auditor probabilities: worth discussing / more likely than not, so the manager is warned / buy at most one post / do not pay, whatever anyone says.
# Before any of these levels, doubt already lowers what a post is worth to the planner (planner.worth). The gradual part was chosen on 415 earlier campaigns and on tampered ones (scripts/plan_study.py). Later levels gained a little more there, but not provably, and hid disagreements from the manager.
DISCUSS, DOUBT, LIMIT, REJECT = 0.25, 0.50, 0.50, 0.80
CERTAIN = 0.95    # above this nobody can overrule a rejection
RELATED = 0.30     # a trend topic at least this close in meaning to the brief counts as related


class Fusion:
    """How much a creator's exposure to growing topics should move the forecast. Size and direction are learned on tuning dates.

    It is small and negative on the rehearsal window (more posts on a topic, slightly fewer views each) and zero on the final
    window, so Trend Scout mostly acts by raising disagreements, not by moving forecasts.
    """
    beta = 0.0
    scale = 1.0        # corrects the plan head's average level

    def fit(self, eng, split):
        zs, res, w, a, p = [], [], [], [], []
        seen = [int(c) for c in eng.store.cids if not eng.store.C[int(c)]["unseen"]]
        for d in split.tune_plan_dates:
            T = plan_table(eng.store, seen, [d], True)
            P = eng.intel.predict_plan(T)
            z, _ = eng.trend_exposure(T["cid"], d)
            got = T["next"][:, 0] >= 0
            zs.append(z[got]); res.append(np.log((T["next"][got, 0] + 1) / (T["usual"][got] + 1)) - np.log(np.maximum(P["ratio"][got], .05)))
            cap = np.minimum(np.where(T["next"] >= 0, T["next"], 0), 15 * (T["usual"][:, None] + 1)) / (T["usual"][:, None] + 1)
            a.append(cap.sum()); p.append((P["ratio"][:, None] * P["publish"]).sum())
        z, r = np.concatenate(zs), np.concatenate(res)
        r = np.clip(r - r.mean(), -3, 3)
        slope = (z * r).sum() / ((z * z).sum() + 1e-9)
        se = np.sqrt((r - slope * z).var() / ((z * z).sum() + 1e-9))
        self.beta, self.beta_se = float(np.sign(slope) * max(0.0, abs(slope) - se)), float(se)      # keep only the part we are fairly sure of
        self.scale = float(np.sum(a) / np.sum(p))
        return self


class Engine:
    def __init__(self, store, split, models=None):
        self.store, self.split = store, split
        if models:
            self.text, self.intel, self.trends, self.auditor, self.fusion = models
        else:
            import joblib
            self.text, self.intel, self.trends, self.auditor = (TextIndex.load(split, store), *(c.load(split) for c in (Intel, TrendScout, Auditor)))
            self.fusion = joblib.load(WORK / "models" / f"fusion_{split.name}.joblib")
        self._trend, self._days, self._posts = {}, {}, {}
        self.people = np.array([c for c in store.cids if not store.C[int(c)]["company"]])

    def models(self):
        return self.text, self.intel, self.trends, self.auditor, self.fusion

    def trend_table(self, d):
        if d not in self._trend:
            C, tot = self.trends.counts(self.store, self.text, d)
            self._trend[d] = self.trends.forecast(C, tot, d)
        return self._trend[d]

    def trend_exposure(self, cids, d):
        """Average predicted growth of the topics in each creator's last 30 posts, standardised, plus their main topics."""
        f = self.trend_table(d)
        g = np.log(f["growth"]); g = np.where(f["ok"], g - np.median(g[f["ok"]]), 0)
        rows, who = [], []
        for n, c in enumerate(cids):
            s = self.store.before(int(c), d)
            r = np.arange(max(s.start, s.stop - 30), s.stop)
            rows.append(r); who.append(np.full(len(r), n))
        rows, who = np.concatenate(rows), np.concatenate(who)
        M = self.text.M[self.store.src[rows]][:, self.trends.topic_ids]
        import scipy.sparse as sp
        T = sp.csr_matrix((np.ones(len(rows)), (who, np.arange(len(rows)))), shape=(len(cids), len(rows))) @ M
        tot = np.asarray(T.sum(1)).ravel()
        x = np.asarray(T @ g).ravel() / (tot + 5)
        return np.clip(x / 0.05, -3, 3), T.tocsr()

    def eligible(self, on, off, ask_for, d, note=lambda s: None, meter=None):
        """The one fixed rule for who fits a brief, used by every plan and every baseline.

        Not a company channel; at least half of recent posts on a topic; few touching something to avoid; among the closest creators;
        and their titles, read by the language model, really are about the topic. Titles come from before the first date of the period.
        """
        if d not in self._posts:
            while len(self._posts) >= 6: self._posts.pop(next(iter(self._posts)))
            self._posts[d] = recent_posts(self.store, self.text, d, self.people)
        q = self._posts[d]
        a, b = fit_scores(self.store, self.text, on, off, d, self.people, q)
        keep = np.flatnonzero(fits(a, b) & (q["n"] >= 3))
        if len(keep) > CLOSEST:
            near = np.bincount(q["who"], (q["V"] @ np.array(list(on.values()), np.float32).T).max(1), len(self.people)) / q["n"]
            keep = np.sort(keep[np.argsort(-near[keep])[:CLOSEST]])
        yes, self.unread = suits(self.store, ask_for, self.people[keep], self.split.test_start if d >= self.split.test_start else self.split.tune_start, note, meter)
        self.matched = len(keep)
        keep = keep[yes]
        return self.people[keep], a[keep], b[keep]

    def topic_split(self, cids, on, d, share=.2):
        """Topics that none of these creators posts about regularly (at least one recent post in five)."""
        q, names = self._posts[d], list(on); D = np.array(list(on.values()), np.float32).T
        part = [(q["V"][q["who"] == int(np.searchsorted(self.people, c))] @ D >= ON_TOPIC).mean(0) for c in cids]
        return [t for i, t in enumerate(names) if max(p[i] for p in part) < share]

    def proof(self, on, cid, d, n=3):
        """The creator's recent titles that match the brief best, so the manager can judge the fit."""
        q = self._posts[d]; i = int(np.searchsorted(self.people, cid)); r = np.flatnonzero(q["who"] == i)
        s = (q["V"][r] @ np.array(list(on.values()), np.float32).T).max(1)
        return [self.store.title[int(q["rows"][r[j]])][:90] for j in np.argsort(-s)[:n]]

    def opinions(self, d, cids, store=None, outcomes=False):
        """Everything the three agents say about these creators on day d. The slow part, so callers can reuse it."""
        st = store or self.store
        T = plan_table(st, [int(c) for c in cids], [d], outcomes, jobs=1 if len(cids) < 200 else 8)
        P = self.intel.predict_plan(T)
        z, topics = self.trend_exposure(P["cid"], d)
        g = self.trend_table(d)["growth"]
        top = []
        for i in range(len(P["cid"])):
            r = topics[i]
            top.append([(int(r.indices[q]), round(float(g[r.indices[q]]), 2), int(r.data[q])) for q in np.argsort(-r.data)[:6]])
        prob, kinds = self.auditor.score([snapshot(st, int(c), d) for c in P["cid"]], self.text)
        return dict(P=P, n28=T["X"][:, HIST.index("n28")], next=T["next"], z=z, topics=top, prob=prob, kinds=kinds, outcomes=outcomes, at={int(c): i for i, c in enumerate(P["cid"])})

    def day_view(self, d):
        """Opinions on every creator for day d, saved to disk: after the first time, any brief on that day is a lookup."""
        if d in self._days:
            return self._days[d]
        import hashlib, joblib
        known = d + 27 <= self.store.last_day
        stamp = "".join(f"{f.name}{f.stat().st_size}{int(f.stat().st_mtime)}" for f in sorted((WORK / "models").glob(f"*_{self.split.name}.joblib")))
        f = WORK / "cache" / f"day2_{self.split.name}_{iso(d)}_{'seen' if known else 'ahead'}_{hashlib.sha1(stamp.encode()).hexdigest()[:10]}.joblib"
        if f.exists():
            v = joblib.load(f)
        else:
            v = self.opinions(d, self.store.cids, outcomes=known)
            f.parent.mkdir(exist_ok=True)
            joblib.dump(v, f)
        self._days[d] = v
        return v

    def candidates(self, brief, d, use=("intel", "trend", "auditor"), terms=None, cids=None, said=None):
        """Every eligible creator with what each agent says about them. Leave an agent out of `use` to see the plan without it."""
        on, off, asked = terms or expand(brief, self.text)
        cids, fa, fb = cids if cids is not None else self.eligible(on, off, asked, d)
        said = said or self.day_view(d)
        keep = [(i, said["at"][int(c)]) for i, c in enumerate(cids) if int(c) in said["at"]]
        if not keep:
            return []
        w, j = (np.array(x) for x in zip(*keep))
        cids, fa, fb, P, outcomes = cids[w], fa[w], fb[w], {k: v[j] for k, v in said["P"].items()}, said["outcomes"]
        ids = P["cid"]
        if "intel" in use:
            per, low, high, pub = P["per_post"] * self.fusion.scale, P["low"], P["high"], P["publish"]
        else:                                            # the rules' planner baseline: usual result and the baseline range
            lo, hi = self.intel.base_range
            per, low, high, pub = P["usual"], (P["usual"] + 1) * np.exp(lo) - 1, (P["usual"] + 1) * np.exp(hi) - 1, np.ones_like(P["publish"])
        z = said["z"][j] if "trend" in use else np.zeros(len(ids))
        mult = np.exp(self.fusion.beta * z)
        prob, kinds = (said["prob"][j], said["kinds"][j]) if "auditor" in use else (np.zeros(len(ids)), np.zeros((len(ids), 3)))
        n28, nxt = said["n28"][j], said["next"][j]
        near = self.topic_fit(on)                        # how close each trend topic is to this brief
        out = []
        for i, c in enumerate(ids):
            r = self.store.C[int(c)]
            tp = [dict(topic=self.trends.topics[t], growth=g, posts=n, near=float(near[t])) for t, g, n in said["topics"][j[i]]] if "trend" in use else []
            angle = max((t for t in tp if t["posts"] >= 3 and t["near"] >= RELATED), key=lambda t: t["growth"], default=None)
            out.append(dict(cid=int(c), name=r["name"], channel="" if "real" in r else r["channel"], category=r["category"], followers=r["followers"], unseen=r["unseen"], price=price(r["followers"]),
                            usual=float(P["usual"][i]), per_post=float(per[i] * mult[i]), low=float(max(low[i], 0) * mult[i]), high=float(high[i] * mult[i]),
                            ratio=float(per[i] * mult[i] / max(P["usual"][i], 1)), publish=[float(x) for x in pub[i]], posts28=int(n28[i]),
                            trend=float(z[i]), topics=tp[:3], angle=angle, doubt=float(prob[i]), kinds=[float(x) for x in kinds[i]], fit=float(fa[i]), avoid=float(fb[i]),
                            actual=[float(max(x, 0)) for x in nxt[i]] if outcomes else None))
        return out

    def topic_fit(self, on):
        V = self.text.away(self.text.vec[self.trends.topic_ids])
        return (V @ np.array(list(on.values()), np.float32).T).max(1) if on else np.zeros(len(V))

    def rising(self, on, d, n=6):
        """Trend Scout's own answer for this brief: related topics expected to grow most, and what they really did if that is known."""
        f, near = self.trend_table(d), self.topic_fit(on)
        ok = f["ok"] & (near >= RELATED)
        pick = [int(i) for i in np.argsort(-np.where(ok, f["growth"], -np.inf))[:n] if ok[i]]
        real = None
        if d + 27 <= self.store.last_day:
            C, _ = self.trends.counts(self.store, self.text, d + 28)
            w = (d - self.trends.monday0) // 7
            real = growth(C[:, w:w + 4].sum(1), f["last4"])
        return [dict(topic=self.trends.topics[i], predicted=float(f["growth"][i]), last=int(f["last4"][i]), actual=None if real is None else float(real[i])) for i in pick]

    def tamper(self, cid, kind, d, seed=0):
        """Fake one creator's history in one of the three planted ways, and ask the auditor before and after."""
        rng = np.random.default_rng([seed, cid, kind])
        h = snapshot(self.store, cid, d)
        donor = None
        if kind == 2:
            others = np.setdiff1d(rng.choice(self.people, 160, replace=False), [cid])
            others = [int(c) for c in others if (lambda s: s.stop - s.start >= 10)(self.store.before(int(c), d))]
            donor = unrelated_donor(self.store, self.text, cid, d, rng, centroids(self.store, self.text, others + [cid], d))
        g = alter(h, kind, rng, donor, within=150)
        p, k = self.auditor.score([h, g], self.text)
        said = self.opinions(d, [cid], store=from_histories(self.store, [g]))
        show = lambda x: [[int(a), float(b)] for a, b in zip(x["day"][-60:], x["views"][-60:])]
        return dict(before=float(p[0]), after=float(p[1]), kinds=[float(x) for x in k[1]], real=show(h), fake=show(g)), said

    # ---- disagreements ---------------------------------------------------------------------------
    @staticmethod
    def conflicts(cands, plan_ids, extra=6):
        """Creators where the agents pull in different directions and the answer could change the plan."""
        value = lambda c: c["per_post"] * c["publish"][0] / c["price"]
        near = sorted(cands, key=lambda c: -value(c))[:len(plan_ids) + extra]
        look = {c["cid"]: c for c in near} | {c["cid"]: c for c in cands if c["cid"] in plan_ids}
        out = []
        for c in look.values():
            why = None
            if c["doubt"] >= DISCUSS:
                why = "Influencer Intel expects strong results" + (" and Trend Scout sees growing topics" if c["trend"] > .5 else "") + ", but Campaign Auditor doubts the numbers"
            elif c["trend"] > 1 and c["ratio"] < .9:
                why = "Trend Scout sees rising topics, but Influencer Intel expects this creator to do worse than usual"
            elif c["trend"] < -1 and c["ratio"] > 1.3:
                why = "Influencer Intel expects better than usual, but Trend Scout sees the topics fading"
            if why:
                out.append((c, why))
        return out

    @staticmethod
    def rule_arbiter(c, why):
        """The written policy. The language model may depart from it only within limits (see llm.settle)."""
        if c["doubt"] >= REJECT:
            return dict(action="reject", reason="The auditor is fairly sure something is wrong with the numbers, so the money is safer elsewhere.")
        if c["doubt"] >= LIMIT:
            return dict(action="limit", reason="A problem is likely, so buy at most one post.")
        if c["doubt"] >= DOUBT:
            return dict(action="back", reason="A problem is more likely than not, but not certain, so their forecast counts for less than half and the money goes to them only if they are still the best value.")
        if c["doubt"] >= DISCUSS:
            return dict(action="back", reason="There is some doubt, so their forecast counts for less in the plan, but it is too small to leave them out.")
        return dict(action="back", reason="The forecast already includes the topic trend, and the numbers look sound.")

    def plan(self, brief, d, limits=Limits(), caution=CAUTION, arbiter=None, use=("intel", "trend", "auditor"), exclude=(), force=None, cands=None, most=None, **kw):
        """Full plan with a record of how each disagreement was settled."""
        arbiter = arbiter or self.rule_arbiter
        cands = self.candidates(brief, d, use, **kw) if cands is None else cands
        decisions, caps = {}, {**(most or {}), **{c: 0 for c in exclude}}
        for c in cands:                                   # outside any argument: near-certain problems are never backed
            if c["doubt"] >= CERTAIN:
                caps[c["cid"]] = 0
        plan, status = [], ""
        for _ in range(12):
            plan, status = best_plan(cands, limits, caution, caps, force)
            ids = {cands[i]["cid"] for i, _ in plan}
            new = [(c, w) for c, w in self.conflicts(cands, ids) if c["cid"] not in decisions]
            if not new:
                break
            for c, w in new:
                a = arbiter(c, w)
                if c["doubt"] >= CERTAIN and a["action"] != "reject":
                    a = dict(action="reject", reason="Overruled: the auditor is almost certain of a problem, and the system never backs those.")
                decisions[c["cid"]] = dict(a, cid=c["cid"], name=c["name"], conflict=w)
                if a["action"] == "reject": caps[c["cid"]] = 0
                elif a["action"] == "limit": caps[c["cid"]] = min(1, caps.get(c["cid"], 1))
        if plan and check(plan, cands, limits, caps):
            plan, status = best_plan(cands, limits, caution, caps, force)
        if plan:
            assert not check(plan, cands, limits, caps), check(plan, cands, limits, caps)
        return dict(cands=cands, plan=plan, status=status, decisions=list(decisions.values()), caps=caps)


def earned(plan, cands):
    """What the bought posts really went on to earn; a post never published counts as zero."""
    return sum(sum(cands[i]["actual"][:k]) for i, k in plan)
