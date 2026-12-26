"""Splits the budget. An exact integer programme: how many posts (0-3) to buy from each creator."""
import numpy as np
from scipy.optimize import Bounds, LinearConstraint
from .config import Limits, band, price
from .solver import milp

CAUTION = 0.3      # 0 = only the expected result matters, 1 = only the low estimate matters. Chosen on 105 tuning campaigns.
TOGETHER = 0.2     # correlation between surprises in one creator's posts, measured on earlier campaigns (scripts/plan_study.py)


def blend(expected, low, caution):
    """Risk-adjusted value of a post. Two creators with the same expected result differ if one can fall much lower."""
    return (1 - caution) * expected + caution * np.minimum(low, expected)


def trust(c):
    """The share of a forecast the money is based on: one minus the auditor's chance of a problem. Tests may set it themselves."""
    return c.get("trust", 1 - c.get("doubt", 0))


def worth(c, caution):
    """What the planner thinks one published post is worth. Doubt lowers it gradually; the forecast shown to the manager is not changed."""
    return trust(c) * blend(c["per_post"], c["low"], caution)


def solve(cands, limits=Limits(), caution=CAUTION, caps=None, force=None):
    """cands: list of dicts with cid, followers, per_post, low, publish[3]. Optional caps {cid: max posts}, force {cid: min posts}.

    Returns (list of (index, posts), status text). Every limit is a hard constraint.
    """
    if not cands:
        return [], "No creator fits this brief."
    caps, force = caps or {}, force or {}
    var = []
    for i, c in enumerate(cands):
        p = price(c["followers"])
        top = min(limits.max_posts, 3, caps.get(c["cid"], 3))
        for k in range(1, top + 1):
            if p * k <= limits.cap + 1e-6:
                v = sum(c["publish"][:k]) * worth(c, caution)
                var.append((i, k, p * k, v, band(c["followers"]) == 4))
    if not var:
        return [], "No creator is affordable within these limits. Try a larger budget."
    I, Kp, cost, val, mega = (np.array(x) for x in zip(*var))
    n = len(cands)
    one = np.zeros((n, len(var))); one[I, np.arange(len(var))] = 1
    lo = np.array([1 if force.get(c["cid"]) else 0 for c in cands])
    cons = [LinearConstraint(one, lo, 1), LinearConstraint(cost[None, :], 0, limits.budget), LinearConstraint(np.ones((1, len(var))), limits.min_creators, limits.max_creators or n),
            LinearConstraint(mega[None, :].astype(float), 0, limits.max_mega)]
    r = milp(-val / max(val.max(), 1e-9), constraints=cons, integrality=np.ones(len(var)), bounds=Bounds(0, 1), options=dict(time_limit=20, mip_rel_gap=1e-6))
    if r.x is None and r.late:
        return [], "The planner took too long and was stopped. Please try that again."
    if r.x is None:
        return [], "No plan can satisfy every limit. Try a larger budget, fewer required creators or a wider brief."
    on = np.flatnonzero(r.x > .5)
    return sorted(((int(I[x]), int(Kp[x])) for x in on), key=lambda t: -cands[t[0]]["per_post"] * t[1]), "ok"


def solve_spread(cands, limits=Limits(), weight=.3, caps=None, force=None, futures=120, pool=45, tail=.2, seed=11, seconds=8):
    """Like solve(), but risk is judged for the whole plan, so spreading money over more creators counts as safer.

    Maximises (1 - weight) x average result + weight x average of the worst fifth of simulated futures.
    """
    caps, force = caps or {}, force or {}
    start, status = solve(cands, limits, .3, caps, force)
    if not start or weight <= 0:
        return (start, status) if weight > 0 or not start else solve(cands, limits, 0.0, caps, force)
    # Only creators with a realistic chance are worth simulating: the best value at every price, plus the simple answer.
    rate = np.array([c["publish"][0] * worth(c, .3) / price(c["followers"]) for c in cands])
    b = np.array([band(c["followers"]) for c in cands])
    keep = {i for i, _ in start} | {i for i, c in enumerate(cands) if force.get(c["cid"])}
    for q in range(5):
        at = np.flatnonzero(b == q)
        keep |= set(at[np.argsort(-rate[at])[:pool // 4]].tolist())
    sims = draws(sorted(keep), cands, futures, seed)
    var = []
    for i in sorted(keep):
        c = cands[i]; p = price(c["followers"])
        for k in range(1, min(limits.max_posts, 3, caps.get(c["cid"], 3)) + 1):
            if p * k <= limits.cap + 1e-6:
                ex = trust(c) * c["per_post"] * sum(c["publish"][:k])
                r = sims[i][:, :k].sum(1)
                var.append((i, k, p * k, ex, b[i] == 4, r * (ex / max(r.mean(), 1e-9))))
    I, K, cost, ex, mega = (np.array([v[q] for v in var]) for q in range(5))
    R, n, F = np.array([v[5] for v in var]).T, len(var), futures           # futures x options
    unit = max(ex.max(), 1.0)
    ids = sorted(keep); pos = {i: q for q, i in enumerate(ids)}
    # variables: buy each option (0/1), the worst-fifth threshold, and each future's shortfall below it
    obj = np.r_[-(1 - weight) * ex / unit, -weight, np.full(F, weight / (tail * F))]
    one = np.zeros((len(ids), n + 1 + F)); one[[pos[i] for i in I], np.arange(n)] = 1
    row = lambda v: np.r_[v, np.zeros(1 + F)][None, :]
    need = np.hstack([R / unit, -np.ones((F, 1)), np.eye(F)])
    cons = [LinearConstraint(one, [1 if force.get(cands[i]["cid"]) else 0 for i in ids], 1), LinearConstraint(row(cost), 0, limits.budget), LinearConstraint(row(np.ones(n)), limits.min_creators, limits.max_creators or np.inf),
            LinearConstraint(row(mega.astype(float)), 0, limits.max_mega), LinearConstraint(need, 0, np.inf)]
    r = milp(obj, constraints=cons, integrality=np.r_[np.ones(n), np.zeros(1 + F)], bounds=Bounds(np.zeros(n + 1 + F), np.r_[np.ones(n), np.full(1 + F, np.inf)]), options=dict(time_limit=seconds, mip_rel_gap=.004))
    if r.x is None:
        return start, status
    on = np.flatnonzero(r.x[:n] > .5)
    return sorted(((int(I[x]), int(K[x])) for x in on), key=lambda t: -cands[t[0]]["per_post"] * t[1]), "ok"


def best_plan(cands, limits=Limits(), caution=CAUTION, caps=None, force=None):
    """Up to the default level, each creator's own risk is weighed. Above it, the risk of the whole plan is."""
    if caution > CAUTION:
        plan, status = solve_spread(cands, limits, caution, caps, force)
        base, _ = solve(cands, limits, CAUTION, caps, force)
        bad = lambda p: simulate(p, cands)["low"] if p else -1
        return (base, status) if bad(base) >= bad(plan) else (plan, status)      # keep the balanced plan unless caution truly helps its bad case
    return solve(cands, limits, caution, caps, force)


def check(plan, cands, limits=Limits(), caps=None):
    """Independent check of every rule. Returns a list of broken limits."""
    bad, cost = [], [price(cands[i]["followers"]) * k for i, k in plan]
    if sum(cost) > limits.budget: bad.append("over budget")
    if len(plan) < limits.min_creators: bad.append("too few creators")
    if limits.max_creators and len(plan) > limits.max_creators: bad.append("too many creators")
    if sum(cands[i]["followers"] >= 1_000_000 for i, _ in plan) > limits.max_mega: bad.append("too many creators with 1,000,000+ followers")
    if any(k > limits.max_posts for _, k in plan): bad.append("too many posts from one creator")
    if any(c > limits.cap + 1e-6 for c in cost): bad.append("one creator gets too much of the budget")
    if any(k > (caps or {}).get(cands[i]["cid"], 3) for i, k in plan): bad.append("a creator got more posts than was decided")
    if len({i for i, _ in plan}) != len(plan): bad.append("creator listed twice")
    return bad


def most_followed(cands, limits=Limits()):
    """Baseline from the rules: walk down the list by followers, one post each, repeat up to three posts per creator."""
    order = sorted(range(len(cands)), key=lambda i: -cands[i]["followers"])
    got, left, mega = {}, limits.budget, 0
    for _ in range(limits.max_posts):
        for i in order:
            p, m = price(cands[i]["followers"]), cands[i]["followers"] >= 1_000_000
            k = got.get(i, 0)
            if p > left or (k + 1) * p > limits.cap or (m and k == 0 and mega >= limits.max_mega):
                continue
            got[i] = k + 1; left -= p; mega += m and k == 0
    return sorted(got.items())


def draws(who, cands, n=4000, seed=7):
    """Simulated results of up to three posts for each creator in `who`: {index: array[n, 3]}.

    Posts may not appear, and a creator's posts tend to do well or badly together. Each result is spread around the middle of the creator's own
    low and high estimates. The same creator gets the same luck in every plan, so two plans can be compared fairly.
    """
    out = {}
    for i in who:
        c = cands[i]
        rng = np.random.default_rng([seed, c["cid"]])
        lo, hi = np.log1p(max(c["low"], 0)), np.log1p(max(c["high"], c["low"], 1))
        mid, s = (lo + hi) / 2, max((hi - lo) / 2.563, 1e-3)
        z = TOGETHER ** .5 * rng.normal(size=(n, 1)) + (1 - TOGETHER) ** .5 * rng.normal(size=(n, 3))
        out[i] = np.expm1(mid + s * z) * (rng.random((n, 1)) < np.array(c["publish"])[None, :])
    return out


def total(plan, sims):
    return sum(sims[i][:, :k].sum(1) for i, k in plan)


def simulate(plan, cands, n=4000, seed=7):
    """Expected result and 80% range for a whole plan."""
    t = total(plan, draws([i for i, _ in plan], cands, n, seed))
    mean = float(sum(cands[i]["per_post"] * sum(cands[i]["publish"][:k]) for i, k in plan))
    return dict(expected=mean, low=min(float(np.quantile(t, .1)), mean), high=max(float(np.quantile(t, .9)), mean))


def chance_to_beat(plan, other, cands, n=4000, seed=7):
    """Share of simulated futures in which `plan` earns more than `other`."""
    sims = draws({i for i, _ in plan} | {i for i, _ in other}, cands, n, seed)
    return float((total(plan, sims) > total(other, sims)).mean())


def twins(plan, cands, caution):
    """Two creators at the same price with nearly the same expected result, where only the steadier one was chosen."""
    chosen = {i for i, _ in plan}
    ex = lambda c: c["per_post"] * c["publish"][0]
    best = None
    for i in chosen:
        for j, c in enumerate(cands):
            a = cands[i]
            if j in chosen or price(a["followers"]) != price(c["followers"]) or c["doubt"] >= .25 or ex(c) <= 0:
                continue
            near, gap = abs(np.log(ex(a) / ex(c))), (min(a["low"], a["per_post"]) - min(c["low"], c["per_post"])) / ex(a)
            if near < .12 and gap > .08 and (best is None or gap - near > best[0]):
                best = (gap - near, i, j)
    return best and best[1:]
