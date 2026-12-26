"""The debate says nothing that is not in the plan. Runs on made-up creators; when the data is there, also on thousands of real ones, from the small file of saved opinions."""
import json, re
from dataclasses import replace
from types import SimpleNamespace as NS
import numpy as np
import pytest
from spendright.config import WORK, Limits, band, price
from spendright.debate import AUDITOR, INTEL, PLANNER, SCOUT, SIGNS, chance, choose, debate, spoken
from spendright.engine import DISCUSS, Engine
from spendright.replay import replay
from spendright.service import LEVELS, Brief, Session, about, inr, pct, plain

D = 18050
NUM = re.compile(r"\d+(?:,\d+)*(?:\.\d+)?%?")
SHAPES = dict(  # doubt, ratio, trend: the arguments that can happen
    sound=(.02, 1.0, 0), rising=(.05, 1.3, 1.5), fading=(.08, 1.6, -1.6), weak=(.03, .7, 1.4), hint=(.35, 1.5, .8), doubted=(.62, 1.7, .2), bad=(.88, 2.0, .6), hopeless=(.97, 2.2, 0))


def made_up(seed, n=40):
    r, out, shapes = np.random.default_rng(seed), [], list(SHAPES.values())
    for i in range(n):
        f = int(np.exp(r.uniform(np.log(5e3), np.log(3e6)))); doubt, ratio, z = shapes[i % len(shapes)]
        usual = f * r.uniform(.05, .6); per = usual * ratio * r.uniform(.97, 1.03)
        topics = [dict(topic=t, growth=round(float(np.exp(r.normal(.1 * np.sign(z), .15))), 2), posts=int(r.integers(1, 15)), near=.5) for t in r.permutation(["skincare", "camping", "apple", "yoga"])[:int(r.integers(0, 4))]]
        out.append(dict(cid=i + 1, name=f"Creator {'ABCDEFGH'[i % 8]}{'xyz'[i % 3] * (i // 8)}", channel=f"c{i}", category="Gaming", followers=f, unseen=False, price=price(f), usual=usual, per_post=per, low=per * r.uniform(.1, .7), high=per * r.uniform(1.5, 4), ratio=per / usual,
                        publish=[.6, .4, .2] if i % 9 == 8 else [.97, .9, .8], posts28=int(r.integers(3, 20)), trend=z, topics=topics, angle=None, doubt=doubt, kinds=[float(x) for x in r.dirichlet([1, 1, 1])], fit=float(r.uniform(.5, 1)), avoid=0.0,
                        actual=[float(x) for x in per * r.uniform(0, 5, 3) * (r.random(3) < .85)]))
    return out


def session(cands, limits=Limits(), exclude=(), force=()):
    """A real Session with a real plan; only the data behind it is replaced."""
    rows = [(c["cid"], D + 3 * k, v) for c in cands for k, v in enumerate(x for x in c["actual"] if x > 0)]
    where = {c["cid"]: [i for i, r in enumerate(rows) if r[0] == c["cid"]] for c in cands}
    span = lambda cid: slice(where[cid][0], where[cid][-1] + 1) if where[cid] else slice(0, 0)
    eng = Engine.__new__(Engine)
    eng.store = NS(C={c["cid"]: dict(name=c["name"], followers=c["followers"], company=False) for c in cands}, last_day=D + 60, day=np.array([r[1] for r in rows]), views=np.array([r[2] for r in rows]), title=["t"] * len(rows), video=None, span=span, before=lambda cid, d: slice(0, 0))
    eng.text, eng.people = NS(vocab={}), np.array([c["cid"] for c in cands])
    eng.rising, eng.proof, eng.topic_split = lambda *a: [], lambda *a: [], lambda *a: []
    s = Session(eng, D, use_llm=False)
    s.brief, s.limits, s.exclude, s.force = Brief("Test", "", "", ["skincare"], []), limits, set(exclude), {c: 1 for c in force}
    s.cache = (json.dumps([["skincare"], []]), ({"skincare": 1}, {}, {}), cands, [])
    s.build()
    return s


def allowed(s, c):
    """Every figure each agent may say about this creator, worked out here from the plan and not from the debate."""
    R = s.result; x = next((x for x in R["lines"] if x["cid"] == c["cid"]), None); d = next((d for d in R["decisions"] if d["cid"] == c["cid"]), None)
    at = {q["cid"]: q for q in s.cache[2]}; k = x["posts"] if x else 1
    worth = lambda q, k: (1 - q["doubt"]) * sum(q["publish"][:k]) * ((1 - s.caution) * q["per_post"] + s.caution * min(q["low"], q["per_post"]))
    planner = {inr(c["price"]), "1,000", about(worth(c, k) / (k * c["price"]) * 1000), about(sum(worth(at[q["cid"]], q["posts"]) for q in R["lines"]) / sum(q["cost"] for q in R["lines"]) * 1000)}
    if x: planner |= {str(x["posts"]), inr(x["cost"]), about(x["expected"])} | ({pct(max(x["cushion"], .01))} if x["cushion"] is not None else set())
    else: planner |= {inr(s.limits.cap)}
    if d: planner |= {chance(c["doubt"])} | set(NUM.findall(d.get("stake", ""))) | set(NUM.findall(d["reason"]))
    if s.replayed:
        y = next((y for y in s.replayed["lines"] if y["cid"] == c["cid"]), None)
        planner |= {"28"} | ({about(y["got"]), about(y["low"]), about(y["high"]), about(y["expected"]), str(y["missing"]), str(y["bought"])} if y else {about(c["actual"][0]), about(c["per_post"])})
    intel = {about(c["per_post"]), about(c["usual"]), f"{c['ratio']:.1f}", "80%", about(min(c["low"], c["per_post"])), about(max(c["high"], c["per_post"])), "28", chance(c["publish"][0])}
    scout = {pct(c["fit"])} | {f"{t['growth']:.2f}" for t in c["topics"]} | {str(t["posts"]) for t in c["topics"]}
    clean = lambda v: {n for q in v for n in NUM.findall(str(q))}
    return {PLANNER: clean(planner), INTEL: clean(intel), SCOUT: clean(scout), AUDITOR: clean({chance(c["doubt"])})}


def judge(s, cid):
    c = next(c for c in s.cache[2] if c["cid"] == cid); r = debate(s, cid); ok = allowed(s, c); T = r["turns"]
    assert r == debate(s, cid) and r["name"] == c["name"] and r["decision"] and 5 <= len(T) <= 8, T
    assert {t["agent"] for t in T} == {SCOUT, INTEL, AUDITOR, PLANNER} and T[0]["agent"] == PLANNER and T[-1]["agent"] == PLANNER
    for t in T:
        bare = re.sub(r"“[^”]*”", "“”", t["text"].replace(c["name"], "NAME"))
        for q in s.result["lines"] + s.result["rejected"]: bare = bare.replace(q["name"], "NAME")
        assert set(NUM.findall(bare)) <= ok[t["agent"]], (t, ok[t["agent"]])
        assert re.fullmatch(r"[^\s].*[^.!?][.!?]", bare) and not re.search(r"[.!?]\s", bare), t["text"]          # one sentence each
        assert not re.search(r"\b(?:nan|inf|None|[Ff]ake\w*|[Ff]raud\w*|[Cc]heat\w*|[Bb]ots?|[Ss]cam\w*)\b", bare), t["text"]
        assert len(t["text"]) < 420 and t["stance"] in ("for", "against", "neutral", "opens", "decides", "result")
    by = lambda a: " ".join(t["text"] for t in T if t["agent"] == a)
    assert about(c["per_post"]) in by(INTEL) and about(c["usual"]) in by(INTEL) and chance(c["doubt"]) in by(AUDITOR)
    doubted = c["doubt"] >= DISCUSS
    assert ("not proof" in by(AUDITOR)) == doubted and [t["stance"] for t in T if t["agent"] == AUDITOR] == ["against" if doubted else "for"]
    if doubted: assert SIGNS[int(np.argmax(c["kinds"]))] in by(AUDITOR)
    for t in c["topics"]:                                             # whatever is said about a topic belongs to that topic
        if f"“{t['topic']}”" in by(SCOUT): assert f"{t['growth']:.2f} times" in by(SCOUT) and f"{t['posts']} recent post" in by(SCOUT)
    x = next((x for x in s.result["lines"] if x["cid"] == cid), None)
    assert r["decision"].startswith("In" if x else "Out")
    if x: assert f"₹{inr(x['cost'])}" in by(PLANNER) and f"{x['posts']} post" in by(PLANNER)
    if s.replayed and x:
        y = next(y for y in s.replayed["lines"] if y["cid"] == cid)
        assert T[-1]["stance"] == "result" and ("none published" if y["missing"] == y["bought"] else about(y["got"])) in T[-1]["text"]
        for word, true in (("above my high", y["got"] > y["high"]), ("better than my high", y["got"] > y["high"]), ("low estimate", y["got"] < y["low"]), ("inside the range", y["low"] <= y["got"] <= y["high"])):
            if word in T[-1]["text"]: assert true
    return r


def every(s):
    out = [judge(s, c["cid"]) for c in s.cache[2]]
    judge(s, debate(s)["cid"])
    s.replayed = replay(s.eng, s.result, s.cache[2], {})
    return out + [judge(s, c["cid"]) for c in s.cache[2]]


@pytest.mark.parametrize("seed", range(4))
def test_every_figure_matches_the_plan(seed):
    s = session(made_up(seed)); out = every(s)
    assert len({r["turns"][2]["text"][:12] for r in out}) > 5         # it does not sound canned


def test_the_managers_own_wishes_are_named():
    c = made_up(9); s = session(c); inn, out = s.result["lines"][0]["cid"], next(x["cid"] for x in c if x["doubt"] < .1 and x["cid"] not in {y["cid"] for y in s.result["lines"]} and x["price"] <= 40_000)
    s = session(c, exclude=[inn], force=[out]); every(s)
    assert "You asked me to leave" in debate(session(c, exclude=[inn], force=[out]), inn)["turns"][-1]["text"] and "You asked for" in debate(session(c, exclude=[inn], force=[out]), out)["turns"][-1]["text"]
    s = session(c, limits=replace(Limits(), max_rupees=50_000)); every(s)


def test_the_most_interesting_creator_is_chosen():
    s = session(made_up(1)); D_ = s.result["decisions"]; got = choose(s); assert got in {d["cid"] for d in D_}
    if any(d.get("stake", "").startswith("Without") for d in D_): assert next(d for d in D_ if d["cid"] == got)["stake"].startswith("Without")
    calm = [dict(c, doubt=.02, trend=0) for c in made_up(2)]; s = session(calm); assert not s.result["decisions"]
    x = next(x for x in s.result["lines"] if x["cid"] == choose(s)); assert x["cushion"] == min(y["cushion"] for y in s.result["lines"] if y["cushion"] is not None)


def test_a_reason_that_accuses_is_not_read_aloud():
    s = session(made_up(1)); d = next(d for d in s.result["decisions"] if d["action"] != "back"); d["reason"] = "The views may have been bought. They look fake."
    t = " ".join(t["text"] for t in debate(s, d["cid"])["turns"]); assert "bought. " not in t and "fake" not in t and chance(next(c["doubt"] for c in s.cache[2] if c["cid"] == d["cid"])) in t


def test_no_plan_or_unknown_creator_is_explained():
    s = session(made_up(0))
    with pytest.raises(ValueError, match="fit this brief"): debate(s, 999)
    s.result = dict(s.result, ok=False)
    with pytest.raises(ValueError, match="no plan"): debate(s)


def test_a_spoken_message_can_never_seal_the_plan(monkeypatch):
    s = session(made_up(3)); real = []
    monkeypatch.setattr(Session, "approve", lambda self: real.append(1) or dict(reply="sealed", plan=None, checked=""))
    for m in ("approve", "looks good, approve it", "ok go ahead", "theek hai, final kar do", "lock it in"):
        r = spoken(s, m); assert r["confirm"] and not real and not s.approved and "approved" not in r
    assert spoken(s, "budget 8 lakh")["plan"]["limits"]["budget"] == 800_000 and not real
    assert s.say("approve")["reply"] == "sealed" and real == [1]          # typing it still works as before


def saved():
    f = sorted((WORK / "cache").glob("day2_dev_*_seen_*.joblib"), key=lambda f: f.stat().st_mtime) if (WORK / "cache").exists() else []
    return f[-1] if f and (WORK / "creators.parquet").exists() and (WORK / "models" / "trends_dev.joblib").exists() else None


@pytest.mark.skipif(not saved(), reason="the data is not on this computer")
def test_on_real_creators():
    """Real forecasts, doubts and topics; only how well each creator fits the brief is made up."""
    import joblib, polars as pl
    v, names, topics = joblib.load(saved()), joblib.load(WORK / "models" / "trends_dev.joblib").topics, {}
    C = {r["cid"]: r for r in pl.read_parquet(WORK / "creators.parquet").iter_rows(named=True)}; P, r = v["P"], np.random.default_rng(0)
    pool = []
    for i, cid in enumerate(P["cid"]):
        c, per = C[int(cid)], float(P["per_post"][i])
        pool.append(dict(cid=int(cid), name=c["name"], channel=c["channel"], category=c["category"], followers=c["followers"], unseen=False, price=price(c["followers"]), usual=float(P["usual"][i]), per_post=per, low=float(max(P["low"][i], 0)), high=float(P["high"][i]), ratio=per / max(float(P["usual"][i]), 1),
                         publish=[float(x) for x in P["publish"][i]], posts28=int(v["n28"][i]), trend=float(v["z"][i]), topics=[dict(topic=names[t], growth=g, posts=n, near=.5) for t, g, n in v["topics"][i][:3]], angle=None, doubt=float(v["prob"][i]), kinds=[float(x) for x in v["kinds"][i]], fit=float(r.uniform(.5, 1)), avoid=0.0, actual=[float(max(x, 0)) for x in v["next"][i]]))
    cats, n, seen = {}, 0, set()
    for c in pool: cats.setdefault(c["category"], []).append(c)
    for k in sorted(cats):
        for part in range(0, min(len(cats[k]), 300), 100):
            if len(cats[k][part:part + 100]) < 30: continue
            for out in every(session(cats[k][part:part + 100])): n += 1; seen |= {t["text"] for t in out["turns"]}
    print(n, "debates,", len(seen), "different sentences"); assert n > 1000
