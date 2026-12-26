"""python -m spendright.evaluate dev|final [intel trends auditor plan llm] - the appendix's test rules, one JSON per part.

'dev' rehearses on the 8 weeks before the real test. 'final' refuses to run until scripts/freeze.py has recorded a commit.
"""
import json, sys, time
import numpy as np
from .brief import SAMPLES, SCORED, expand
from .config import *
from .engine import Engine, earned
from .features import post_table
from .intel import Intel, target
from .planner import most_followed, solve
from .store import from_histories, load

OFFICIAL = "camera"        # the one brief whose spending plan is scored
BRIEFS = {**SAMPLES, OFFICIAL: SCORED}
PARTS = ("intel", "trends", "auditor", "plan", "llm")


def boot(cid, gain, n=1000, seed=SEED):
    """95% interval for the average gain, resampling creators."""
    ids, inv = np.unique(cid, return_inverse=True)
    s, c = np.bincount(inv, gain), np.bincount(inv)
    r = np.random.default_rng(seed).integers(0, len(ids), (n, len(ids)))
    m = s[r].sum(1) / c[r].sum(1)
    return [float(gain.mean()), float(np.quantile(m, .025)), float(np.quantile(m, .975))]


def out(split, part, d):
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / f"{split.name}_{part}.json").write_text(json.dumps(d, indent=1, default=float), encoding="utf8")
    return d


def intel_tables(st, split):
    seen = [int(c) for c in st.cids if not st.C[int(c)]["unseen"]]
    new = [int(c) for c in st.cids if st.C[int(c)]["unseen"]]
    return {"later posts": post_table(st, seen, split.test_start, split.test_end), "unseen creators": post_table(st, new, split.test_start, split.test_end),
            "unseen, three posts only": post_table(st, new, split.test_start, split.test_end, k=3)}


def intel(split, st):
    m, res = Intel.load(split), {}
    for name, T in intel_tables(st, split).items():
        y = target(T); p, lo, hi = m.predict_posts(st, T)
        e, b = np.abs(y - p), np.abs(y)
        g = boot(T["cid"], b - e)
        a, z = m.base_range
        res[name] = dict(posts=len(y), creators=len(np.unique(T["cid"])), error=e.mean(), usual_error=b.mean(), gain=g, better_by=1 - e.mean() / b.mean(), clear_win=g[1] > 0,
                         inside=((y >= lo) & (y <= hi)).mean(), width=(hi - lo).mean(), baseline_width=z - a, baseline_inside=((y >= a) & (y <= z)).mean())
        if name == "later posts":
            f = np.array([band(st.C[c]["followers"]) for c in T["cid"]]); cat = np.array([st.C[c]["category"] for c in T["cid"]])
            grp = lambda k: {str(v): dict(posts=int((k == v).sum()), error=e[k == v].mean(), usual_error=b[k == v].mean(), inside=((y >= lo) & (y <= hi))[k == v].mean()) for v in np.unique(k)}
            worst = np.argsort(-e)[:12]
            res["errors"] = dict(by_band={BANDS[int(k)]: v for k, v in grp(f).items()}, by_category=grp(cat),
                                 by_outcome={n: dict(share=q.mean(), error=e[q].mean()) for n, q in (("flop (under half of usual)", y < -.69), ("normal", np.abs(y) <= .69), ("hit (over twice usual)", y > .69))},
                                 worst=[dict(title=st.title[T["row"][i]], usual=T["true_usual"][i], got=T["views"][i], predicted=float(np.exp(p[i]) * (T["true_usual"][i] + 1))) for i in worst])
    return out(split, "intel", res)


def trends(split, st):
    from .text import TextIndex
    from .trends import TrendScout
    r = TrendScout.load(split).test(st, TextIndex.load(split, st), split.plan_dates, split.test_end + 1)
    avg = {k: float(np.mean([x[k] for x in r])) for k in ("hits", "last_month", "random")}
    return out(split, "trends", dict(average=avg, dates=r))


def auditor(split, st):
    from .auditor import Auditor
    from .text import TextIndex
    return out(split, "auditor", Auditor.load(split).test(st, TextIndex.load(split, st), split.test_end + 1))


def altered_store(eng, cands, d, rng):
    """Alter 20% of the eligible creators in the three planted ways, changing only posts before the plan date."""
    from .auditor import alter, centroids, snapshot, unrelated_donor
    st, ids = eng.store, [c["cid"] for c in cands]
    n = round(.2 * len(ids))
    bad = rng.choice(ids, n, replace=False)
    cen = centroids(st, eng.text, np.unique(np.r_[rng.choice(st.cids, 600, replace=False), bad]), d)
    kinds = {int(c): (0, 0, 0, 1, 1, 1, 2, 2, 2, 2)[i % 10] for i, c in enumerate(bad)}
    hists = []
    for c in ids:
        h = snapshot(st, int(c), d)
        k = kinds.get(int(c))
        hists.append(h if k is None else alter(h, k, rng, unrelated_donor(st, eng.text, int(c), d, rng, cen) if k == 2 else None))
    return from_histories(st, hists), set(kinds)


class Judge:
    """The app's own arbiter (language model), with a meter to report its cost."""
    def __init__(self):
        from .llm import Meter
        self.meter = Meter()

    def __call__(self, c, why):
        from .llm import settle
        return settle(c, why, self.meter)


def plan_dates(eng, brief, dates, arbiter=None, ablate=True, seed=SEED):
    """Every plan the rules ask for, on each date, from the same candidate list."""
    rows, rng = [], np.random.default_rng(seed)
    terms = expand(brief, eng.text)
    for d in dates:
        ids = eng.eligible(*terms, d)
        full = eng.candidates(brief, d, terms=terms, cids=ids)
        if len(full) < 4:
            rows.append(dict(date=iso(d), candidates=len(full))); continue
        base = eng.candidates(brief, d, use=(), terms=terms, cids=ids)
        r = eng.plan(brief, d, cands=full, arbiter=arbiter)
        row = dict(date=iso(d), candidates=len(full), ours=earned(r["plan"], full), written_rule_only=earned(eng.plan(brief, d, cands=full)["plan"], full), most_followed=earned(most_followed(base), base), own_planner=earned(solve(base)[0], base),
                   creators=len(r["plan"]), spent=sum(full[i]["price"] * k for i, k in r["plan"]), expected=sum(full[i]["per_post"] * sum(full[i]["publish"][:k]) for i, k in r["plan"]),
                   settled=len(r["decisions"]), decisions=[{k: v for k, v in d.items() if k != "name"} for d in r["decisions"]])          # a doubt is not proof, so real people are not named in published results
        if ablate:
            row["best_possible"] = earned(solve([dict(c, per_post=1, low=1, publish=c["actual"], doubt=0) for c in full])[0], full)
            for name, use in (("without_intel", ("trend", "auditor")), ("without_trend", ("intel", "auditor")), ("without_auditor", ("intel", "trend"))):
                cs = eng.candidates(brief, d, use=use, terms=terms, cids=ids)
                row[name] = earned(eng.plan(brief, d, cands=cs, use=use, arbiter=arbiter)["plan"], cs)
            sub, bad = altered_store(eng, full, d, rng)
            at = {int(c): n for n, c in enumerate(ids[0])}
            sel = np.array([at[c["cid"]] for c in full])                      # the same eligible list as every other plan on this date
            same = tuple(x[sel] for x in ids)
            told = eng.opinions(d, same[0], store=sub)
            truth = {c["cid"]: [0.0] * 3 if c["cid"] in bad else c["actual"] for c in full}
            for name, use in (("altered_with_auditor", ("intel", "trend", "auditor")), ("altered_without_auditor", ("intel", "trend"))):
                cs = eng.candidates(brief, d, use=use, terms=terms, cids=same, said=told)
                for c in cs: c["actual"] = truth[c["cid"]]
                pl_ = eng.plan(brief, d, cands=cs, use=use, arbiter=arbiter)["plan"]
                row[name] = earned(pl_, cs); row[name + "_wasted"] = sum(cs[i]["price"] * k for i, k in pl_ if cs[i]["cid"] in bad)
        rows.append(row)
        print(f"  {brief.brand}, {row['date']}: ours {row['ours']:,.0f}, own planner {row['own_planner']:,.0f}, most followed {row['most_followed']:,.0f}", flush=True)
    keys = [k for k in rows[0] if isinstance(rows[0][k], (int, float)) and k != "candidates"] if rows else []
    return dict(dates=rows, total={k: float(sum(r.get(k, 0) for r in rows)) for k in keys})


def plan(split, st, briefs=None):
    eng, judge = Engine(st, split), Judge()
    names = briefs or [OFFICIAL] + [b for b in BRIEFS if b != OFFICIAL]
    res = {b: plan_dates(eng, BRIEFS[b], split.plan_dates, judge) for b in names}
    return out(split, "plan", dict(official=OFFICIAL, trend_effect=dict(beta=eng.fusion.beta, se=eng.fusion.beta_se), arbiter=judge.meter.cost(), briefs=res))


def llm_posts(split, st, m):
    """The 200 random test posts: 100 from creators used in training and 100 from unseen creators."""
    T = intel_tables(st, split); rng = np.random.default_rng(SEED + 5); rows = []
    for name in ("later posts", "unseen creators"):
        t = T[name]; y = target(t); p = m.predict_posts(st, t)[0]
        for i in rng.choice(len(y), 100, replace=False):
            s = st.before(int(t["cid"][i]), int(t["t"][i]) - RESULT_LAG + 1)
            rows.append(dict(group=name, cid=int(t["cid"][i]), title=st.title[t["row"][i]], date=iso(t["t"][i]), earlier=[int(v) for v in st.views[s][-10:][::-1]],
                             usual=float(t["true_usual"][i]), actual=float(y[i]), views=float(t["views"][i]), ours=float(p[i])))
    return rows


def llm(split, st):
    from .llm import baseline_predictions
    rows = llm_posts(split, st, Intel.load(split))
    name, prompt, ans, cost = baseline_predictions(rows)
    res = dict(model=name, prompt=prompt, usage=cost)
    for r, a in zip(rows, ans):
        r["answer"] = a
        r["llm"] = float(np.log((max(a, 0) + 1) / (r["usual"] + 1))) if a is not None else 0.0      # no answer = usual result
    for g in ("later posts", "unseen creators"):
        q = [r for r in rows if r["group"] == g]
        y, o, l = (np.array([r[k] for r in q]) for k in ("actual", "ours", "llm"))
        gain = boot(np.array([r["cid"] for r in q]), np.abs(y - l) - np.abs(y - o))
        res[g] = dict(ours=np.abs(y - o).mean(), llm=np.abs(y - l).mean(), usual=np.abs(y).mean(), gain=gain, clear_win=gain[1] > 0, no_answer=sum(r["answer"] is None for r in q))
    return out(split, "llm", dict(res, answers=rows))


def points(split):
    """Points table from the appendix, for whatever parts have been run."""
    R = {p: json.loads((REPORTS / f"{split.name}_{p}.json").read_text(encoding="utf8")) for p in PARTS if (REPORTS / f"{split.name}_{p}.json").exists()}
    half = lambda full, a, b: full if a and b else full / 2 if a or b else 0
    pts = {}
    if "intel" in R and "llm" in R:
        for n, k, f in (("Error on later posts", "later posts", 12), ("Error on unseen creators", "unseen creators", 6)):
            pts[n] = (half(f, R["intel"][k]["clear_win"], R["llm"][k]["clear_win"]), f)
    if "intel" in R:
        a = R["intel"]["later posts"]; ok = .75 <= a["inside"] <= .85
        pts["Ranges"] = (4 if ok and a["width"] < a["baseline_width"] else 2 if ok else 0, 4)
    if "trends" in R:
        a = R["trends"]["average"]; pts["Trend Scout"] = (half(4, a["hits"] > a["last_month"], a["hits"] > a["random"]), 4)
    if "auditor" in R:
        a, b = R["auditor"]["ours"]["total"], R["auditor"]["baseline"]["total"]; pts["Campaign Auditor"] = (4 if a > b and a >= 6 else 2 if a > b else 0, 4)
    if "plan" in R:
        t = R["plan"]["briefs"][R["plan"]["official"]]["total"]; pts["Spending plan result"] = (half(10, t["ours"] > t["most_followed"], t["ours"] > t["own_planner"]), 10)
    return pts


def main():
    split = SPLITS[sys.argv[1]]
    st = load(include_final_test=split.name == "final")
    for p in sys.argv[2:] or PARTS:
        t = time.time(); r = globals()[p](split, st)
        r = {k: v for k, v in r.items() if k not in ("answers", "prompt", "errors")}
        if p == "plan": r = {b: v["total"] for b, v in r["briefs"].items()}
        print(f"== {p} ({time.time() - t:.0f}s)\n" + json.dumps(r, indent=1, default=float), flush=True)
    print("points so far:", points(split))


if __name__ == "__main__":
    main()
