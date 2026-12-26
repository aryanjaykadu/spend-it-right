"""python -m spendright.policy - how should the auditor's doubt and our caution affect the money? Compared on tuning campaigns only.

Each policy is scored on honest campaigns and on campaigns where 20% of creators were tampered with. Unseen creators take no part.
"""
import time
import numpy as np
from joblib import Parallel, delayed
from .brief import expand
from .campaigns import PRODUCTS
from .config import *
from .engine import LIMIT, REJECT, Engine
from .evaluate import altered_store, out
from .planner import CAUTION, most_followed, solve
from .store import load
from .engine import earned

# most one post from, no money from, caution, whether doubt also lowers the value of every post
POLICIES = {"no auditor": (9, 9, CAUTION, False), "act early (25% and 50%)": (.25, .5, CAUTION, False), "steps at 50% and 80%": (.5, .8, CAUTION, False), "steps at 80% and 95%": (.8, .95, CAUTION, False), "chosen (value falls with doubt)": (LIMIT, REJECT, CAUTION, True),
            "chosen, caution 0": (LIMIT, REJECT, 0.0, True), "chosen, caution 0.15": (LIMIT, REJECT, .15, True), "chosen, caution 0.6": (LIMIT, REJECT, .6, True)}


def job(h):
    res = []
    for lim, rej, ca, soft in POLICIES.values():
        caps = {c["cid"]: (0 if c["doubt"] >= rej else 1) for c in h["full"] if c["doubt"] >= lim}
        p = solve(h["full"] if soft else [dict(c, trust=1) for c in h["full"]], caution=ca, caps=caps)[0]
        res.append((earned(p, h["full"]), sum(h["full"][i]["price"] * k for i, k in p if h["full"][i].get("bad"))))
    return res


def main():
    t, eng, rng = time.time(), Engine(load(), DEV), np.random.default_rng(11)
    new = lambda c: eng.store.C[int(c)]["unseen"]
    honest, fake = [], []
    for q, (n, b) in enumerate(PRODUCTS.items()):
        terms = expand(b, eng.text)
        for z, d in enumerate(DEV.tune_plan_dates):
            ids = eng.eligible(*terms, d); keep = np.array([not new(c) for c in ids[0]]); ids = tuple(x[keep] for x in ids)
            full = eng.candidates(b, d, terms=terms, cids=ids)
            if len(full) < 10: continue
            base = eng.candidates(b, d, use=(), terms=terms, cids=ids)
            honest.append(dict(brief=n, full=full, own=earned(solve(base)[0], base)))
            if z == q % 5:
                sub, bad = altered_store(eng, full, d, rng)
                at = {int(c): i for i, c in enumerate(ids[0])}; sel = np.array([at[c["cid"]] for c in full]); same = tuple(x[sel] for x in ids)
                cs, truth = eng.candidates(b, d, terms=terms, cids=same, said=eng.opinions(d, same[0], store=sub)), {c["cid"]: c["actual"] for c in full}
                for c in cs: c["bad"] = c["cid"] in bad; c["actual"] = [0.0] * 3 if c["bad"] else truth[c["cid"]]
                fake.append(dict(brief=n, full=cs))
    A, B = (np.array(Parallel(4)(delayed(job)(h) for h in H)) for H in (honest, fake))
    own, res = np.array([h["own"] for h in honest]), {}
    for i, k in enumerate(POLICIES):
        g = np.log((A[:, i, 0] + 1) / (own + 1)); f = np.log((B[:, i, 0] + 1) / (B[:, 0, 0] + 1))
        res[k] = dict(honest_typical=float(np.exp(g.mean()) - 1), honest_median=float(np.exp(np.median(g)) - 1), honest_total=float(A[:, i, 0].sum() / own.sum()), tampered_typical=float(np.exp(f.mean()) - 1), wasted=float(B[:, i, 1].mean()))
        print(f"{k:26s} honest {res[k]['honest_typical']:+.1%} (total x{res[k]['honest_total']:.3f}) | tampered {res[k]['tampered_typical']:+.1%}, wasted ₹{res[k]['wasted']:,.0f} a campaign")
    out(DEV, "policy", dict(campaigns=len(honest), tampered=len(fake), policies=res)); print(f"{time.time() - t:.0f}s")


if __name__ == "__main__":
    main()
