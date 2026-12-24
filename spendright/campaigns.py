"""python -m spendright.campaigns - a much larger backtest than the rules ask for: 20 products x 10 past dates.

The rules score one brief on five dates, where a single viral post can decide the result. This shows how often the system wins.
Settings are chosen on the first five dates (tuning) and reported on the last five.
"""
import json, sys, time
import numpy as np
from .brief import SAMPLES, SCORED, Brief, expand
from .config import *
from .engine import Engine, earned
from .evaluate import OFFICIAL, out
from .planner import CAUTION, most_followed, simulate, solve
from .store import load

B = lambda brand, *topics: Brief(brand, "", "", list(topics), [])
PRODUCTS = {**SAMPLES,
    "phone": B("Budget smartphone", "smartphone", "tech reviews"), "shoes": B("Running shoes", "running", "fitness"), "knife": B("Kitchen knife set", "cooking", "baking"),
    "lipstick": B("Long-wear lipstick", "makeup", "lipstick"), "backpack": B("Travel backpack", "travel", "hiking", "camping"), "dogfood": B("Dog food", "dogs", "puppy"),
    "carwax": B("Car care kit", "cars", "car"), "course": B("Online science course", "science", "physics", "math"), "tools": B("Home toolkit", "diy", "woodworking"),
    "paints": B("Acrylic paint set", "painting", "drawing"), "mobilegame": B("Mobile strategy game", "mobile game", "strategy", "gameplay"), "hairoil": B("Hair oil", "natural hair", "hairstyles"),
    "stroller": B("Baby stroller", "pregnancy", "toddler", "mom"), "boots": B("Football boots", "football", "soccer"), "camera": SCORED,
    "yogamat": B("Yoga mat", "yoga", "meditation"), "fashion": B("Fashion app", "fashion", "outfits"), "crafts": B("Craft supplies box", "crafts", "diy crafts")}


def run(eng, dates, cautions, names=PRODUCTS):
    rows = []
    tuning = max(dates) < eng.split.test_start        # unseen creators take no part in any run that settings are chosen from
    drop = (lambda ids: tuple(x[[not eng.store.C[int(c)]["unseen"] for c in ids[0]]] for x in ids)) if tuning else (lambda ids: ids)
    for n in names:
        terms = expand(PRODUCTS[n], eng.text)
        for d in dates:
            ids = drop(eng.eligible(*terms, d))
            full = eng.candidates(PRODUCTS[n], d, terms=terms, cids=ids)
            if len(full) < 10:
                continue
            base = eng.candidates(PRODUCTS[n], d, use=(), terms=terms, cids=ids)
            r = dict(brief=n, date=iso(d), candidates=len(full), own=earned(solve(base)[0], base), most=earned(most_followed(base), base))
            for c in cautions:
                p = eng.plan(PRODUCTS[n], d, cands=full, caution=c)["plan"]
                s = simulate(p, full)
                r[f"ours_{c}"] = earned(p, full); r[f"range_{c}"] = [s["low"], s["expected"], s["high"]]
            rows.append(r)
    return rows


def compare(rows, key, seed=SEED):
    """Average gain in log terms (so one viral brief cannot dominate), win rates, and an interval that resamples whole briefs."""
    names = sorted({r["brief"] for r in rows})
    res = dict(campaigns=len(rows), briefs=len(names), inside=float(np.mean([r["range_" + key][0] <= r["ours_" + key] <= r["range_" + key][2] for r in rows])),
               above_low=float(np.mean([r["ours_" + key] >= r["range_" + key][0] for r in rows])))
    for other in ("own", "most"):
        g = np.array([np.log((r["ours_" + key] + 1) / (r[other] + 1)) for r in rows])
        by = [g[[r["brief"] == n for r in rows]] for n in names]
        rng = np.random.default_rng(seed)
        bs = [np.concatenate([by[i] for i in rng.integers(0, len(by), len(by))]).mean() for _ in range(2000)]
        per = [sum(r["ours_" + key] for r in rows if r["brief"] == n) > sum(r[other] for r in rows if r["brief"] == n) for n in names]
        res[other] = dict(median_gain=float(np.exp(np.median(g)) - 1), ties=float((np.abs(g) < 1e-9).mean()), typical_gain=float(np.exp(g.mean()) - 1), low=float(np.exp(np.quantile(bs, .025)) - 1), high=float(np.exp(np.quantile(bs, .975)) - 1), wins=float((g > 0).mean()), briefs_won=int(sum(per)),
                          total_ratio=float(sum(r["ours_" + key] for r in rows) / sum(r[other] for r in rows)))
    return res


def main():
    t = time.time()
    eng = Engine(load(), DEV)
    if "prepare" in sys.argv:
        for d in DEV.tune_plan_dates + DEV.plan_dates + [x + 28 for x in DEV.plan_dates]:
            eng.day_view(d); eng._days.clear()
            print(f"{time.time() - t:5.0f}s prepared {iso(d)}", flush=True)
        return
    key = str(CAUTION)
    res = {}
    for name, dates in (("tuning", DEV.tune_plan_dates), ("rehearsal", DEV.plan_dates)):
        rows = run(eng, dates, [CAUTION])
        per = {n: {k: float(sum(r[f] for r in rows if r["brief"] == n)) for k, f in (("ours", "ours_" + key), ("own", "own"), ("most", "most"))} for n in PRODUCTS if any(r["brief"] == n for r in rows)}
        res[name] = dict(compare(rows, key), per_brief=per, rows=[{k: v for k, v in r.items()} for r in rows])
        x = res[name]
        print(f"{name}: {x['campaigns']} campaigns, total inside range {x['inside']:.0%}")
        for o in ("own", "most"):
            y = x[o]
            print(f"  vs {o}: typical {y['typical_gain']:+.1%} [{y['low']:+.1%}, {y['high']:+.1%}], wins {y['wins']:.0%}, briefs {y['briefs_won']}/{x['briefs']}, total x{y['total_ratio']:.3f}", flush=True)
    out(DEV, "campaigns", res)
    print(f"{time.time() - t:.0f}s")


if __name__ == "__main__":
    main()
