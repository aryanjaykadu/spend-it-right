"""The Time Machine: play the next 28 days with what really happened, explain it, and carry the lessons into the next plan.

Only dates whose outcomes are already open can be replayed. The final test weeks stay closed until the Day 12 freeze.
"""
import hashlib, json
import numpy as np
from .config import *


def seal(plan):
    """Fingerprint of an approved plan. If anything in the plan changed after approval, this would change too."""
    keep = dict(brief=plan["brief"], limits=plan["limits"], date=plan["date"], lines=[[x["channel"], x["posts"], x["cost"], round(x["low"]), round(x["expected"]), round(x["high"])] for x in plan["lines"]])
    return hashlib.sha256(json.dumps(keep, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def bought(store, cid, k, d):
    """The first k posts the creator really published in the 28 days from day d."""
    s = store.span(cid)
    a, b = s.start + np.searchsorted(store.day[s], [d, d + 28])
    return [dict(day=int(store.day[i] - d), views=float(store.views[i]), title=store.title[i], video=store.video[int(i)] if store.video is not None else None) for i in range(a, min(a + k, b))]


def timeline(posts):
    """Views collected by posts published up to each day, 0 to 27. Each post counts its final views on the day it went out."""
    t = np.zeros(28)
    for p in posts:
        t[p["day"]] += p["views"]
    return np.cumsum(t).tolist()


def verdict(x, got, missing):
    if missing == x["posts"]: return "never posted"
    if got > x["high"]: return "beat the high estimate"
    if got < x["low"]: return "below the low estimate"
    return "inside the range, above expected" if got >= x["expected"] else "inside the range, below expected"


def replay(eng, result, cands, rivals):
    """result: the approved report. rivals: {label: [(index, posts)]} from the same candidate list."""
    d = day(result["date"])
    if d + 27 > eng.store.last_day:
        raise ValueError("What happened after this date is still locked. It opens after the Day 12 freeze.")
    lines, all_posts = [], []
    for x in result["lines"]:
        ps = bought(eng.store, x["cid"], x["posts"], d)
        got, missing = sum(p["views"] for p in ps), x["posts"] - len(ps)
        lines.append(dict(cid=x["cid"], name=x["name"], posts=ps, bought=x["posts"], missing=missing, cost=x["cost"], price=x["price"], got=got, low=x["low"], expected=x["expected"], high=x["high"],
                          verdict=verdict(x, got, missing), inside=bool(x["low"] <= got <= x["high"])))
        all_posts += ps
    total = sum(x["got"] for x in lines)
    race = [dict(label="This plan", total=total, line=timeline(all_posts))]
    for label, plan in rivals.items():
        ps = [p for i, k in plan for p in bought(eng.store, cands[i]["cid"], k, d)]
        race.append(dict(label=label, total=sum(p["views"] for p in ps), line=timeline(ps)))
    t = result["total"]
    out = dict(date=result["date"], end=iso(d + 27), lines=lines, total=total, low=t["low"], expected=t["expected"], high=t["high"], inside=bool(t["low"] <= total <= t["high"]), race=race,
               creators_inside=sum(x["inside"] for x in lines), missing=sum(x["missing"] for x in lines), wasted=sum(x["missing"] * x["price"] for x in lines))
    out["missed"] = best_missed(result, cands)
    return out


def best_missed(result, cands):
    """The creator we left out who turned out to give the most views for the money, among those the plan could have used."""
    chosen = {x["cid"] for x in result["lines"]}
    pool = [c for c in cands if c["cid"] not in chosen and c["actual"] and c["price"] <= result["limits"]["max_share"] * result["limits"]["budget"] and c["price"] >= 40_000]
    if not pool: return None
    c = max(pool, key=lambda c: c["actual"][0] / c["price"])
    return dict(cid=c["cid"], name=c["name"], got=c["actual"][0], expected=c["per_post"] * c["publish"][0], high=c["high"], price=c["price"], doubt=c["doubt"])


def lessons(r, about, inr, careful=None):
    """What to do differently next time, each backed by what happened. careful: {cid: posts} in the most careful plan."""
    careful = careful or {}
    out = []
    L = r["lines"]
    late = [x for x in L if x["missing"]]
    if late:
        names = ", ".join(f"{x['name']} ({x['missing']} of {x['bought']})" for x in late[:4])
        out.append(dict(kind="Pay on publication", text=f"{r['missing']} paid post{'s' * (r['missing'] > 1)} never appeared: {names}. That is ₹{inr(r['wasted'])} for nothing. Next time, pay when the post goes live.", cids=[x["cid"] for x in late]))
    flop = sorted((x for x in L if x["got"] < x["low"] and x["missing"] < x["bought"]), key=lambda x: x["got"] - x["expected"])
    if flop:
        x = flop[0]
        out.append(dict(kind="Trust less", text=f"{x['name']} earned {about(x['got'])} views, under even the low estimate of {about(x['low'])}. The next forecast already learns from it.", cids=[x["cid"] for x in flop]))
    slow = sorted((x for x in L if x["low"] <= x["got"] < .6 * x["expected"]), key=lambda x: x["got"] - x["expected"])
    if slow:
        x = slow[0]
        out.append(dict(kind="The risk was visible", text=f"{x['name']} earned {about(x['got'])} against {about(x['expected'])} expected, but the range started at {about(x['low'])}. " + ("The most careful setting would have bought less from them." if careful.get(x["cid"], 0) < x["bought"] else "Even the most careful setting would have kept them, so this was a fair bet that lost."), cids=[x["cid"] for x in slow]))
    hit = sorted((x for x in L if x["got"] > x["high"]), key=lambda x: x["expected"] - x["got"])
    if hit:
        x = hit[0]
        out.append(dict(kind="Go back to", text=f"{x['name']} earned {about(x['got'])} views, above the high estimate of {about(x['high'])}. The next forecast learns from it, but only partly: most big hits do not repeat.", cids=[x["cid"] for x in hit]))
    m = r["missed"]
    if m and m["got"] > 1.5 * m["expected"]:
        seen = m["got"] <= m["high"]
        out.append(dict(kind="The one that got away", text=f"{m['name']} would have earned {about(m['got'])} views for ₹{inr(m['price'])}. We expected {about(m['expected'])}. " + ("That was inside their range, so it was possible but not likely." if seen else "That was above their high estimate: nothing in their history showed it coming."), cids=[m["cid"]]))
    n = len(L)
    out.append(dict(kind="How honest were the ranges", text=f"{r['creators_inside']} of {n} creators landed inside their range (about 8 in 10 is the aim), and the plan's total landed " + ("inside" if r["inside"] else "above" if r["total"] > r["high"] else "below") + " its range.", cids=[]))
    return out


def compare_plans(old, new, about):
    """Who stays, who goes and who joins in the next campaign, with the change in forecast that explains it."""
    A, B = {x["cid"]: x for x in old["lines"]}, {x["cid"]: x for x in new["lines"]}
    per = lambda x: x["expected"] / x["posts"]
    kept = [dict(cid=c, name=B[c]["name"], text=f"{A[c]['posts']} to {B[c]['posts']} posts" if A[c]["posts"] != B[c]["posts"] else f"{B[c]['posts']} post{'s' * (B[c]['posts'] > 1)} again", was=per(A[c]), now=per(B[c])) for c in B if c in A]
    return dict(kept=kept, dropped=[dict(cid=c, name=A[c]["name"], was=per(A[c])) for c in A if c not in B], added=[dict(cid=c, name=B[c]["name"], now=per(B[c])) for c in B if c not in A])
