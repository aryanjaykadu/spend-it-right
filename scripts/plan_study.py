"""How should forecasts be turned into money, and how wide should a plan's range be? Studied on earlier campaigns only.

python scripts/plan_study.py cache e1 e2 e3 dev-tune      saves every candidate table to a small file (needs the models of those splits: python -m spendright.train e1)
python scripts/plan_study.py choose                       compares a few policies on four earlier periods and writes reports/plan_study.json

The four periods do not overlap: tuning weeks of e3, then the test weeks of e3, e2 and e1, 415 campaigns from October 2018 to June 2019. Unseen creators take no part. DEV's plan dates are saved only when asked for by name (dev-test), after every choice is made.
"""
import json, sys, time
from pathlib import Path
import joblib
import numpy as np
from joblib import Parallel, delayed
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from spendright.brief import expand
from spendright.campaigns import PRODUCTS
from spendright.config import *
from spendright.engine import LIMIT, REJECT, Engine, earned
from spendright.evaluate import altered_store
from spendright.planner import blend, check, most_followed, simulate, solve
from spendright.store import load

STUDY = WORK / "study"


def earlier_answers(split, back=56):
    """The language model has already read most of these creators' titles for the period 8 weeks before. For studies those older answers will do: they
    use nothing newer. They go to a file of their own, never to the published answers. Creators it has not read yet are still read now."""
    from spendright import suits
    suits._load(); suits.FILE = STUDY / f"answers_{split.name}.json"; STUDY.mkdir(exist_ok=True)
    now, old = iso(split.test_start), iso(split.test_start - back)
    if suits.FILE.exists(): suits._known.update(json.loads(suits.FILE.read_text(encoding="utf8")))
    for k, v in list(suits._known.items()):
        if k.startswith(old): suits._known.setdefault(now + k[len(old):], v)


def cache(split, part):
    """part: 'tune' or 'test'. One record per product and date, plus what the agents said about every creator that day."""
    f = STUDY / f"{split.name}_{part}.joblib"
    if f.exists(): return
    t, eng = time.time(), Engine(load(), split)
    dates = split.tune_plan_dates if part == "tune" else split.plan_dates
    new = lambda c: eng.store.C[int(c)]["unseen"]
    allowed = lambda ids: ids if part == "test" and split.name == "dev" else tuple(x[[not new(c) for c in ids[0]]] for x in ids)
    camps, days = [], {}
    for d in dates:
        said = eng.day_view(d); eng._days.clear()
        P = said["P"]
        ok = np.array([not new(c) and not eng.store.C[int(c)]["company"] for c in P["cid"]])
        days[d] = dict({k: v[ok] for k, v in P.items()}, next=said["next"][ok], doubt=said["prob"][ok], z=said["z"][ok], n28=said["n28"][ok],
                       followers=np.array([eng.store.C[int(c)]["followers"] for c in P["cid"][ok]]), category=np.array([eng.store.C[int(c)]["category"] for c in P["cid"][ok]]))
        for n, b in PRODUCTS.items():
            terms = expand(b, eng.text)
            for _ in range(8):
                ids = eng.eligible(*terms, d)
                if not eng.unread: break
                print("  waiting for the language model", eng.unread, flush=True); time.sleep(62)
            assert not eng.unread, "the language model did not answer"
            ids = allowed(ids)
            full = eng.candidates(b, d, terms=terms, cids=ids, said=said)
            if len(full) < 10: continue
            keep = ("cid", "followers", "category", "usual", "per_post", "low", "high", "publish", "doubt", "trend", "ratio", "posts28", "actual", "price", "unseen")
            camps.append(dict(split=split.name, part=part, brief=n, date=d, cands=[{k: c[k] for k in keep} for c in full]))
        print(f"{time.time() - t:5.0f}s {split.name} {part} {iso(d)}: {len(camps)} campaigns", flush=True)
    STUDY.mkdir(exist_ok=True)
    joblib.dump(dict(camps=camps, days=days, base_range=eng.intel.base_range, scale=eng.fusion.scale, beta=eng.fusion.beta), f, compress=3)


def cache_altered(split, n=1800):
    """One day on which a fifth of 1,800 creators are tampered with in the three planted ways. Altered creators are worth nothing."""
    f = STUDY / f"{split.name}_altered.joblib"
    if f.exists(): return
    eng = Engine(load(), split); C = eng.store.C; d = (split.tune_plan_dates if split.name == "dev" else split.plan_dates)[2]
    real, rng = eng.day_view(d), np.random.default_rng(3)
    ids = [int(c) for c in real["P"]["cid"] if not C[int(c)]["unseen"] and not C[int(c)]["company"]]
    ids = sorted(rng.choice(ids, n, replace=False).tolist())
    sub, bad = altered_store(eng, [dict(cid=c) for c in ids], d, rng)
    said = eng.opinions(d, ids, store=sub); P = said["P"]
    fake = np.isin(P["cid"], list(bad)); nxt = np.where(fake[:, None], 0.0, real["next"][[real["at"][int(c)] for c in P["cid"]]])
    v = dict(P, next=nxt, doubt=said["prob"], z=said["z"], bad=fake, followers=np.array([C[int(c)]["followers"] for c in P["cid"]]), category=np.array([C[int(c)]["category"] for c in P["cid"]]))
    STUDY.mkdir(exist_ok=True)
    joblib.dump(dict(days={d: v}, base_range=eng.intel.base_range, scale=eng.fusion.scale, beta=eng.fusion.beta), f, compress=3)


def pools(d, name, size=100, repeats=1):
    """Stand-in campaigns: random groups of about 100 creators of one category. Many more of them than products, so small effects can be seen."""
    out = []
    for t, v in d["days"].items():
        move = np.exp(d["beta"] * v["z"])
        for again in range(repeats):
            rng = np.random.default_rng([5, t, again])
            for cat in np.unique(v["category"]):
                i = np.flatnonzero(v["category"] == cat)
                if len(i) < 40: continue
                for q in np.array_split(rng.permutation(i), max(1, round(len(i) / size))):
                    out.append(dict(split=name.split("_")[0], part=name.split("_")[1], brief=str(cat), date=t, cands=[dict(
                        cid=int(v["cid"][j]), followers=int(v["followers"][j]), usual=float(v["usual"][j]), per_post=float(v["per_post"][j] * d["scale"] * move[j]), low=float(max(v["low"][j], 0) * move[j]), high=float(v["high"][j] * move[j]),
                        publish=[float(x) for x in v["publish"][j]], doubt=float(v["doubt"][j]), price=price(v["followers"][j]), bad=bool(v["bad"][j]) if "bad" in v else False, actual=[float(max(x, 0)) for x in v["next"][j]]) for j in q]))
    return out


PERIODS = ("e3_tune", "e3_test", "e2_test", "e1_test")
ALTERED = ("e3_altered", "e2_altered", "e1_altered")


def caps(cands, one, none):
    """At most one post from this much doubt, none from that much."""
    return {c["cid"]: 0 if c["doubt"] >= none else 1 for c in cands if c["doubt"] >= one}


def shrink(c, k):
    """Pull the forecast towards the usual result (k < 1) or push it away (k > 1)."""
    return (c["usual"] + 1) * ((c["per_post"] + 1) / (c["usual"] + 1)) ** k


risk = lambda c, w=.3: blend(c["per_post"], c["low"], w)
# name: (value of one published post, posts allowed). Every other rule is the same.
CHOSEN = "chosen: value x (1 - doubt), limit at 50%, reject at 80%"
POLICIES = {
    "old: limit at 50% doubt, reject at 80%": (risk, (.5, .8)),
    "limit at 80%, reject at 95%": (risk, (.8, .95)),
    CHOSEN: (lambda c: risk(c) * (1 - c["doubt"]), (LIMIT, REJECT)),
    "value x (1 - doubt), limit at 80%, reject at 95%": (lambda c: risk(c) * (1 - c["doubt"]), (.8, .95)),
    "no auditor": (risk, (9, 9)),
    "no auditor, caution 0": (lambda c: c["per_post"], (9, 9)),
    "no auditor, caution 0.5": (lambda c: risk(c, .5), (9, 9)),
    "no auditor, half way to the usual result": (lambda c: shrink(c, .5), (9, 9)),
    "no auditor, quarter way to the usual result": (lambda c: shrink(c, .75), (9, 9)),
    "no auditor, forecast stretched by a quarter": (lambda c: shrink(c, 1.25), (9, 9)),
}


def buy(cands, policy):
    value, levels = POLICIES[policy]
    c2 = [dict(c, per_post=float(value(c)), low=float(value(c)), trust=1) for c in cands]
    plan, _ = solve(c2, caution=0, caps=caps(cands, *levels))
    assert not check(plan, cands, caps=caps(cands, *levels))
    return plan


def settle(cands, policy):
    """The app's own loop with written rules at these levels: disagreements raised, and those where money was held back."""
    value, (one, none) = POLICIES[policy]
    rule = lambda c, why: dict(action="reject" if c["doubt"] >= none else "limit" if c["doubt"] >= one else "back", reason="")
    c2 = [dict(c, trust=1 - c["doubt"] if "(1 - doubt)" in policy else 1, name="", trend=c.get("trend", 0.0), ratio=c["per_post"] / max(c["usual"], 1)) for c in cands]
    r = Engine.plan(Engine, None, None, cands=c2, arbiter=rule)
    return [len(r["decisions"]), sum(d["action"] != "back" for d in r["decisions"])]


def rivals(cands, base_range):
    lo, hi = base_range
    base = [dict(c, per_post=c["usual"], low=(c["usual"] + 1) * np.exp(lo) - 1, high=(c["usual"] + 1) * np.exp(hi) - 1, publish=[1.0] * 3, doubt=0.0) for c in cands]
    return dict(own=earned(solve(base)[0], base), most=earned(most_followed(base), base))


def old_range(plan, cands, n=4000, seed=7):
    """The range as it was: correlation .36, and every creator's results scaled so that their mean is the forecast."""
    t = np.zeros(n)
    for i, k in plan:
        c = cands[i]; rng = np.random.default_rng([seed, c["cid"]])
        lo, hi = np.log1p(max(c["low"], 0)), np.log1p(max(c["high"], c["low"], 1)); mid, s = (lo + hi) / 2, max((hi - lo) / 2.563, 1e-3)
        z = .6 * rng.normal(size=(n, 1)) + .8 * rng.normal(size=(n, 3))
        x = np.expm1(mid + s * z) * (c["per_post"] / max(np.expm1(mid + s * s / 2), 1))
        t += (x * (rng.random((n, 1)) < np.array(c["publish"])[None, :]))[:, :k].sum(1)
    return [float(np.quantile(t, .1)), float(np.quantile(t, .9))]


def judge(job):
    c, base_range = job; C = c["cands"]
    r = dict(period=f"{c['split']}_{c['part']}", brief=c["brief"], date=c["date"], **rivals(C, base_range))
    for j, n in enumerate(POLICIES):
        if j < 4: r["settled " + n] = settle(C, n)
        p = buy(C, n); r[n] = earned(p, C)
        r["paid " + n] = sum(C[i]["price"] * k for i, k in p if C[i].get("bad"))
        s = simulate(p, C); r["new " + n] = [s["low"], s["high"]]; r["was " + n] = old_range(p, C)
    return r


def gain(rows, a, b, seed=SEED):
    """Typical gain of a over b, with an interval that resamples whole products and whole dates."""
    g = np.array([np.log((r[a] + 1) / (r[b] + 1)) for r in rows]); at = lambda k: np.unique([r[k] for r in rows], return_inverse=True)[1]
    M, N = np.zeros((2, at("brief").max() + 1, at("date").max() + 1)); np.add.at(M, (at("brief"), at("date")), g); np.add.at(N, (at("brief"), at("date")), 1)
    rng = np.random.default_rng(seed); pick = lambda n: rng.integers(0, n, n)
    bs = [M[i][:, j].sum() / N[i][:, j].sum() for i, j in ((pick(len(M)), pick(M.shape[1])) for _ in range(2000))]
    return dict(gain=round(float(np.exp(g.mean()) - 1), 4), low=round(float(np.exp(np.quantile(bs, .025)) - 1), 4), high=round(float(np.exp(np.quantile(bs, .975)) - 1), 4), total=round(sum(r[a] for r in rows) / sum(r[b] for r in rows), 4))


def cover(rows, n, kind):
    a, lo, hi = np.array([(r[n], *r[f"{kind} {n}"]) for r in rows]).T
    return dict(inside=round(float(((a >= lo) & (a <= hi)).mean()), 3), below=round(float((a < lo).mean()), 3), above=round(float((a > hi).mean()), 3), width=round(float(np.exp(np.log(hi / lo).mean())), 2))


def table(rows):
    return {n: dict(against_own=gain(rows, n, "own"), against_most_followed=gain(rows, n, "most"), range_old=cover(rows, n, "was"), range_new=cover(rows, n, "new")) for n in POLICIES}


def load_rows(names, groups=0):
    """Real products, or with groups the stand-in campaigns."""
    jobs = []
    for n in names:
        d = joblib.load(STUDY / f"{n}.joblib"); jobs += [(c, d["base_range"]) for c in (pools(d, n, repeats=groups) if groups else d["camps"])]
    return Parallel(6)(delayed(judge)(j) for j in jobs)


def main_choose():
    rows, many, fake = load_rows(PERIODS), load_rows(PERIODS, 1), load_rows(ALTERED, 3)
    old = next(iter(POLICIES)); others = [n for n in POLICIES if n != old]
    res = dict(campaigns=len(rows), stand_ins=len(many), tampered_stand_ins=len(fake), periods={p: [iso(min(r["date"] for r in rows if r["period"] == p)), sum(r["period"] == p for r in rows)] for p in PERIODS}, surprises=together(PERIODS),
               pooled=table(rows), per_period={p: table([r for r in rows if r["period"] == p]) for p in PERIODS}, stand_in=table(many), stand_in_per_period={p: {n: gain([r for r in many if r["period"] == p], n, "own")["gain"] for n in POLICIES} for p in PERIODS},
               against_old={n: dict(products=gain(rows, n, old), stand_ins=gain(many, n, old)) for n in others},
               tampered={n: dict(against_own=gain(fake, n, "own"), against_old=gain(fake, n, old), paid_to_tampered=round(float(np.mean([r["paid " + n] for r in fake])))) for n in POLICIES})
    res["disagreements_per_campaign"] = {n: {k: dict(zip(("raised", "money_held_back"), np.mean([r["settled " + n] for r in q], 0).round(2).tolist())) for k, q in (("products", rows), ("tampered", fake))} for n in list(POLICIES)[:4]}
    write(res, "plan_study")
    show = lambda g: f"{g['gain']:+.1%} [{g['low']:+.1%}, {g['high']:+.1%}] x{g['total']:.3f}"
    for n in POLICIES:
        g, m, t = res["pooled"][n], res["stand_in"][n], res["tampered"][n]
        print(n); print("   products: vs own", show(g["against_own"]), "|", *(f"{res['per_period'][p][n]['against_own']['gain']:+.1%}" for p in PERIODS), "| vs most", show(g["against_most_followed"]))
        print("   stand-ins: vs own", show(m["against_own"]), "|", *(f"{res['stand_in_per_period'][p][n]:+.1%}" for p in PERIODS), "| tampered vs own", show(t["against_own"]), "paid", t["paid_to_tampered"])
        if n != old: print("   vs old: products", show(res["against_old"][n]["products"]), "| stand-ins", show(res["against_old"][n]["stand_ins"]), "| tampered", show(t["against_old"]))
        print("   range old", g["range_old"], "new", g["range_new"], "| stand-ins", m["range_old"], m["range_new"])
    print("disagreements", res["disagreements_per_campaign"])
    print("surprises", res["surprises"])


def together(names):
    """Correlations of surprises (in units of each forecast's own spread): two posts of one creator, two creators of one category, and all creators from date to date."""
    same, cat, dates = [], [], []
    for n in names:
        for v in joblib.load(STUDY / f"{n}.joblib")["days"].values():
            lo, hi = np.log1p(v["low"]), np.log1p(np.maximum(v["high"], 1)); mid, s = (lo + hi) / 2, np.maximum((hi - lo) / 2.563, 1e-3)
            z = (np.log1p(np.maximum(v["next"], 0)) - mid[:, None]) / s[:, None]; ok = (v["next"] >= 0).all(1); z, c = np.clip(z[ok], -6, 6), v["category"][ok]
            R = np.corrcoef(z.T); same.append(R[np.triu_indices(3, 1)].mean()); m = z.mean(1); dates.append(z.mean())
            big = [m[c == x] for x in np.unique(c) if (c == x).sum() > 60]
            cat.append(max(np.var([b.mean() for b in big], ddof=1) - np.mean([b.var(ddof=1) / len(b) for b in big]), 0) / z.var())
    return dict(posts_of_one_creator=round(float(np.mean(same)), 3), creators_of_one_category=round(float(np.mean(cat)), 4), all_creators_on_one_date=round(float(np.var(dates, ddof=1)), 4))


def write(d, name):
    REPORTS.mkdir(exist_ok=True); (REPORTS / f"{name}.json").write_text(json.dumps(d, indent=1), encoding="utf8", newline="\n")


if __name__ == "__main__":
    if sys.argv[1] == "cache":
        for a in sys.argv[2:]:
            if a.endswith("+earlier"): a = a[:-8]; earlier_answers(SPLITS[a.partition("-")[0]])
            name, _, part = a.partition("-")
            for p in ([part] if part else ["test", "tune", "altered"]): cache_altered(SPLITS[name]) if p == "altered" else cache(SPLITS[name], p)
    if sys.argv[1] == "choose": main_choose()
