"""Checks on the rules themselves. None of these needs the dataset."""
import numpy as np
import polars as pl
import pytest
import phrases
from spendright import config as cf
from spendright.auditor import alter, baseline_jump
from spendright.config import Limits, price
from spendright.features import HIST, _plans_one, _posts_one, history, weekly
from spendright import llm
from spendright.llm import rupees, stray_digits
from spendright.engine import REJECT
from spendright.understand import understand
from spendright.planner import best_plan, blend, check, most_followed, solve


def series(n=80, seed=0, gap=3):
    r = np.random.default_rng(seed)
    day = 17000 + np.cumsum(r.integers(1, gap + 1, n))
    return day.astype(np.int64), np.exp(r.normal(8, .6, n)).round(), np.exp(r.normal(4, .5, n)).round(), r.uniform(60, 900, n)


def test_dates_match_the_brief():
    assert (cf.iso(cf.FINAL.test_start), cf.iso(cf.END)) == ("2019-08-05", "2019-09-29")
    for s in cf.SPLITS.values():
        assert s.test_end - s.test_start + 1 == 56 and s.test_start - s.tune_start == 56
        assert max(s.plan_dates) + 27 <= s.test_end          # every 28-day window ends inside the test weeks
    assert cf.DEV.test_end < cf.FINAL.test_start             # rehearsal never touches the final test
    order = [cf.SPLITS[n] for n in ("e3", "e2", "e1", "dev")]
    assert all(a.test_end < b.test_start for a, b in zip(order, order[1:]))          # settings are chosen on periods that end before the rehearsal starts
    assert cf.FIRST_CRAWL - cf.END == 30


def test_rate_card():
    assert [price(f) for f in (9_999, 10_000, 49_999, 50_000, 249_999, 250_000, 999_999, 1_000_000)] == [5000, 12000, 12000, 40000, 40000, 120000, 120000, 300000]


def test_usual_result_is_median_of_latest_ten_allowed_posts():
    day, v, l, d = series()
    t = np.array([day[40]])
    allowed = np.flatnonzero(day <= t[0] - 7)[-10:]
    assert history(day, v, l, d, t)[1][0] == np.median(v[allowed])


def test_no_feature_reads_the_future():
    """Scrambling everything after the allowed date must not change a single feature."""
    day, v, l, d = series(120)
    r = np.random.default_rng(1)
    t = day[70]
    late = day > t - 7
    v2, l2 = v.copy(), l.copy()
    v2[late], l2[late] = r.integers(1, 1e7, late.sum()), r.integers(1, 1e5, late.sum())
    titles = [f"video number {i}" for i in range(120)]
    wk = (np.arange(17000, 17400, 7), np.cumsum(r.uniform(1, 9, 58)) * 1e4, np.cumsum(r.uniform(1, 9, 58)) * 1e3)
    wk2 = (wk[0], np.where(wk[0] > t - 7, 1e12, wk[1]), np.where(wk[0] > t - 7, 1e12, wk[2]))
    for k in (50, 3):
        a, b = _posts_one(day, v, l, d, titles, wk, 0, t, t, k), _posts_one(day, v2, l2, d, titles, wk2, 0, t, t, k)
        np.testing.assert_array_equal(a[2], b[2])
        assert a[3] == b[3]
    a, b = _plans_one(day, v, l, d, wk, 0, [t], False), _plans_one(day, v2, l2, d, wk2, 0, [t], False)
    np.testing.assert_array_equal(a[1], b[1])


def test_three_post_view_really_sees_three_posts():
    day, v, l, d = series(120)
    t = np.array([day[100]])
    old = np.flatnonzero(day <= t[0] - 7)[:-3]
    v2 = v.copy(); v2[old] = 1
    np.testing.assert_array_equal(history(day, v, l, d, t, 3)[0], history(day, v2, l, d, t, 3)[0])
    titles = [f"video {i % 4} part {i}" for i in range(120)]
    for x, y in zip(_posts_one(day, v, l, d, titles, None, 0, t[0], t[0], 3)[2:4], _posts_one(day, v2, l, d, titles, None, 0, t[0], t[0], 3)[2:4]):
        np.testing.assert_array_equal(x, y)


def test_unpublished_posts_count_as_zero():
    day, v, l, d = series(60)
    t = day[-1] + 1 - 0
    _, _, _, nxt = _plans_one(day, v, l, d, None, 0, [t], True)
    assert (nxt == -1).all()
    t = day[-2]
    _, _, _, nxt = _plans_one(day, v, l, d, None, 0, [t], True)
    assert list(nxt[0]) == [v[-2], v[-1], -1]


def cands(n=60, seed=0):
    r = np.random.default_rng(seed)
    out = []
    for i in range(n):
        f = int(np.exp(r.uniform(np.log(5e3), np.log(6e6))))
        p = f * r.uniform(.01, .5)
        out.append(dict(cid=i, followers=f, per_post=p, low=p * r.uniform(.1, .7), high=p * 3, publish=[.95, .9, .8]))
    return out


@pytest.mark.parametrize("seed", range(12))
@pytest.mark.parametrize("budget", [150_000, 600_000, 1_000_000])
def test_every_plan_respects_every_limit(seed, budget):
    c, L = cands(seed=seed), Limits(budget=budget)
    plan, status = solve(c, L)
    assert status == "ok" and check(plan, c, L) == []
    assert check(most_followed(c), c) in ([], ["too few creators"])


def test_impossible_limits_are_reported_not_broken():
    plan, status = solve(cands(3), Limits())
    assert plan == [] and "No plan can satisfy" in status


def test_same_expected_result_prefers_lower_risk():
    a = dict(cid=0, followers=60_000, per_post=1000, low=700, high=1500, publish=[1, 1, 1])
    b = dict(a, cid=1, low=100, high=4000)
    assert blend(1000, 700, .3) > blend(1000, 100, .3)
    rest = [dict(cid=i, followers=20_000, per_post=1, low=1, high=2, publish=[1, 1, 1]) for i in range(2, 6)]
    plan, _ = solve([b, a] + rest, Limits(budget=40_000 + 3 * 12_000 + 1000, max_share=1))
    assert 1 in [i for i, _ in plan] and 0 not in [i for i, _ in plan]          # index 1 is the safer creator


def test_whole_plan_range_holds_what_it_says():
    """If creators' results really are spread as forecast, about 80% of plan totals must fall inside the range."""
    from spendright.planner import TOGETHER, draws, simulate, total
    c = cands(40, 3)
    for x in c: x["low"], x["high"] = x["per_post"] * .3, x["per_post"] * 2.5
    plan = [(i, 1 + i % 3) for i in range(8)]
    s = simulate(plan, c)
    real = total(plan, draws([i for i, _ in plan], c, seed=99))              # other luck than the range was made with
    assert .76 < ((real >= s["low"]) & (real <= s["high"])).mean() < .84 and s["low"] <= s["expected"] <= s["high"]
    one = draws([0], [dict(c[0], publish=[1, 1, 1])], n=20000)[0]
    assert abs(np.corrcoef(np.log1p(one).T)[0, 1] - TOGETHER) < .05
    np.testing.assert_array_equal(draws([1], c)[1], draws([0, 1], c)[1])       # the same creator has the same luck in every plan


def test_doubt_acts_at_the_written_levels():
    from spendright.engine import DISCUSS, DOUBT, LIMIT, REJECT as NEVER, Engine
    act = lambda d: Engine.rule_arbiter(dict(doubt=d), "")["action"]
    assert [act(d) for d in (.1, .3, .49, .5, .79, .8, .95, 1.0)] == ["back"] * 3 + ["limit"] * 2 + ["reject"] * 3
    assert (llm.DISCUSS, llm.DOUBT, llm.LIMIT, llm.REJECT) == (DISCUSS, DOUBT, LIMIT, NEVER)
    c = cands(60, 1)
    for x in c: x.update(name=str(x["cid"]), doubt=0.0, trend=0.0, ratio=1.0, price=price(x["followers"]))
    best = solve(c)[0][0][0]; got = {}
    for d in (.6, .85, .97):
        w = [dict(x, doubt=d if i == best else 0.0) for i, x in enumerate(c)]
        r = Engine.plan(Engine, None, None, cands=w); got[d] = dict(r["plan"]).get(best, 0)
        assert check(r["plan"], w, caps=r["caps"]) == []
    assert got[.85] <= 1 and got[.97] == 0


def test_doubt_lowers_value_gradually():
    """The more the auditor doubts a creator, the less the planner pays them, with no jump; what the manager is shown stays the forecast."""
    from spendright.planner import simulate, worth
    c = cands(60, 1); best = solve(c)[0][0][0]
    with_doubt = lambda d: [dict(x, doubt=d if i == best else 0.0) for i, x in enumerate(c)]
    assert [round(worth(with_doubt(d)[best], .3) / worth(c[best], .3), 6) for d in (0, .25, .5, 1)] == [1, .75, .5, 0]
    posts = [dict(solve(with_doubt(d))[0]).get(best, 0) for d in np.linspace(0, 1, 11)]
    assert posts == sorted(posts, reverse=True) and posts[0] > 0 and posts[-1] == 0
    assert simulate([(best, 1)], with_doubt(.9)) == simulate([(best, 1)], c)
    for caution in (.3, .75):
        plan, _ = best_plan(with_doubt(.99), caution=caution)
        assert check(plan, c) == [] and best not in dict(plan)


def test_planted_problems():
    day, v, l, d = series(100)
    h = dict(cid=0, day=day, views=v, likes=l, dur=d, src=np.arange(100), cat=np.array(["Gaming"] * 100, object))
    donor = dict(h, views=np.full(100, 7.0), cat=np.array(["Howto & Style"] * 100, object))
    r = np.random.default_rng(0)
    x5 = alter(h, 0, r)
    m = x5["views"] != v
    assert m.sum() >= 2 and np.allclose(x5["views"][m], v[m] * 5) and day[m].max() - day[m].min() < 14
    gone = alter(h, 1, r)
    assert len(gone["day"]) < 100 and np.diff(gone["day"]).max() >= (day[-1] - day[0]) / 3
    swap = alter(h, 2, r, donor)
    assert (swap["views"][-5:] == 7).all() and (swap["views"][:-5] == v[:-5]).all() and (swap["day"] == day).all()
    assert (h["views"] == v).all()                       # the original is never modified
    assert baseline_jump(dict(h, views=np.where(m, v * 50, v))) > baseline_jump(h)


def test_money_is_read_correctly():
    for s, n in {"Cut the budget to ₹6,00,000": 600_000, "make it 6 lakh": 600_000, "Rs 600k": 600_000, "1.5 crore": 15_000_000, "use 5 creators": None, "ages 18 to 30": None}.items():
        assert rupees(s) == n, s


def test_language_model_only_points_at_facts(monkeypatch):
    assert stray_digits("They reach 2,00,000 views, a 35% gain.") == ["2,00,000", "35"]
    assert stray_digits("Studio 24 was left out for weaker value.", ["Studio 24"]) == []
    say = lambda **d: monkeypatch.setattr(llm, "ask", lambda *a, **k: d)
    say(answered=True, facts=[2, 9, 2, 0, 1]); assert llm.pick("why?", ["a", "b", "c"]) == [1, 0]          # facts that do not exist are ignored
    say(answered=False, facts=[1]); assert llm.pick("why?", ["a"]) == []


def test_model_slips_are_corrected(monkeypatch):
    empty = dict(kind="change", creators=[], min_creators=None, max_posts_per_creator=None, max_big_creators=None, max_percent_per_creator=None, risk="same", remove=[], include=[], add_topics=[], remove_topics=[], add_avoid=[])
    reply = {}
    monkeypatch.setattr(llm, "ask", lambda *a, **k: dict(empty, **reply))
    reply.update(risk="safer", min_creators=7, add_topics=["cheaper plan"])
    r = llm.route("Give me a cheaper plan with ₹6,00,000", [])
    assert (r["budget"], r["risk"], r["min_creators"], r["add_topics"]) == (None, "same", None, [])         # nothing the manager did not ask for, and never money
    monkeypatch.setattr(llm, "ask", lambda *a, **k: dict(brand="headset", goal="", audience="", topics=["gaming", "students", "student life", "young adults", "cricket"], avoid=["politics"]))
    b = llm.read_brief("A headset for students who like gaming")
    assert b["topics"] == ["gaming"] and b["avoid"] == []


@pytest.mark.parametrize("text,want", phrases.BUILT + phrases.HELD_OUT + phrases.REVIEW)
def test_messages_are_understood(text, want):
    r, _ = understand(text, phrases.K, Limits(), ["beauty", "skincare"], strict={"Soup", "Ward"}, current=9)
    got = {k: v for k, v in r.items() if v not in (None, [], "same") and k not in ("kind", "creators")}
    assert got == {k: v for k, v in want.items() if k not in ("kind", "creators")}
    for k in ("kind", "creators"):
        if k in want: assert r[k] == want[k]


def test_every_limit_in_the_rules_can_be_changed_in_its_own_words():
    for text, want in {"back at least five creators": ("min_creators", 5), "back no more than one creator with 1,000,000 or more followers": ("max_big_creators", 1),
                       "buy no more than two posts from any creator": ("max_posts_per_creator", 2), "spend no more than 20% of the budget on any creator": ("max_percent_per_creator", 20)}.items():
        r, sure = understand(text, [], Limits())
        assert sure and {k: v for k, v in r.items() if v not in (None, [], "same") and k not in ("kind", "creators")} == {want[0]: want[1]}, text


def test_level_of_doubt_limits_the_language_model(monkeypatch):
    c = dict(ratio=1.4, trend=0, topics=[], fit=.9, kinds=[.9, 0, 0], doubt=REJECT + .05)
    seen = {}
    monkeypatch.setattr(llm, "ask", lambda s, u, schema, *a: seen.update(schema) or {"reason": "Looks fine to me.", "action": "back"})
    out = llm.settle(c, "")
    assert "back" not in seen["properties"]["action"]["enum"]
    assert out["action"] == "reject" and "written rule" in out["by"]        # a forbidden answer falls back to the rule


def test_final_weeks_are_locked(tmp_path, monkeypatch):
    from spendright import store
    if not (cf.WORK / "creators.parquet").exists():
        pytest.skip("dataset not built")
    monkeypatch.setattr(store, "LOCK", tmp_path / "none.json")
    store.load.cache_clear()
    with pytest.raises(store.FinalTestLocked):
        store.load(True)
    assert store.load().day.max() < cf.FINAL.test_start
    store.load.cache_clear()


def test_briefs_can_be_read_without_the_language_model():
    from spendright.brief import SEEDS
    from spendright.understand import brief_by_rules
    known = list(SEEDS) + [w for v in SEEDS.values() for w in v]
    b = brief_by_rules("We are launching trekking shoes for beginners. Reach them through hiking and travel channels. Avoid politics. Budget 8 lakh.", known, ["shoes", "travel"])
    assert (b["topics"], b["avoid"], b["budget"], b["brand"]) == (["hiking", "travel"], ["politics"], 800_000, "trekking shoes")
    b = brief_by_rules("Sunscreen for daily use. Goal: reach first-time buyers. Audience: ages 18 to 30, interested in skincare, beauty, outdoor life. Avoid medical claims.", known, [])
    assert b["topics"] == ["skincare", "beauty", "outdoor life"] and b["avoid"] == ["medical claims"]


def test_text_index_follows_the_posts_when_later_weeks_are_added():
    """The final test loads more posts than the index was built on. Every post must still find its own words."""
    from spendright.store import Store
    from spendright.text import TextIndex, terms
    def store(days):
        rows = [(c, d, f"alpha{c} beta{d}") for c in range(3) for d in range(days)]
        P = pl.DataFrame(dict(cid=[r[0] for r in rows], day=[r[1] for r in rows], views=[1.0] * len(rows), likes=[1.0] * len(rows), duration=[1.0] * len(rows), title=[r[2] for r in rows], tags=[""] * len(rows), category=["Gaming"] * len(rows)))
        C = pl.DataFrame(dict(cid=[0, 1, 2], channel=list("abc"), name=list("abc"), followers=[1, 1, 1], category=["Gaming"] * 3, unseen=[False] * 3))
        return Store(C, P, pl.DataFrame(dict(cid=[0], day=[0], views=[1.0], subs=[1.0])))
    short, full = store(4), store(7)
    t = TextIndex()
    t.vocab = {w: i for i, w in enumerate(sorted({w for x in full.title for w in terms(x, "")}))}
    t.extend(short, jobs=1, cuts=[0, len(short.title)])
    t.cover(full)
    assert t.M.shape[0] == len(full.title)
    names = list(t.vocab)
    for i, x in enumerate(full.title): assert {names[j] for j in t.M[full.src[i]].indices} == terms(x, "")


@pytest.mark.parametrize("text,want,budget", phrases.BRIEFS)
def test_limits_in_a_brief(text, want, budget):
    from spendright.llm import rupees
    from spendright.understand import LIMITS, brief_limits
    got, rest = brief_limits(text)
    assert {k: got[k] for k in LIMITS if got[k] is not None} == want and rupees(rest) == budget


def test_impossible_sums():
    from spendright.understand import bad_sum
    assert all(bad_sum(x) for x in ("budget 0", "Gaming mouse. Budget ₹0", "budget -3 lakh", "Gaming mouse. Budget -5 lakh", "budget 10", "budget is 8"))
    assert not any(bad_sum(x) for x in ("budget 8 lakh", "budget 7,50,000", "budget 50k", "at least 5-6 creators", "budget 800000", "cut the budget by 3 lakh", "ages 18-30", "budget 1.2 crore", "from 10-12 lakh"))


def test_a_runaway_solver_is_stopped_and_replaced():
    """The app once froze because the optimiser ignored its time limit."""
    import time
    from scipy.optimize import Bounds, LinearConstraint
    from scipy.optimize import milp as direct
    from spendright import solver
    rng = np.random.default_rng(1)
    k = dict(constraints=[LinearConstraint(rng.random((3, 12)), 0, 2)], integrality=np.ones(12), bounds=Bounds(0, 1), options=dict(time_limit=5))
    c = -rng.random(12)
    want = direct(c, **k).x
    assert np.array_equal(solver.milp(c, **k).x, want)
    # a hard problem whose helper gets no time at all stands in for a run that never ends
    hard = dict(constraints=[LinearConstraint(rng.integers(1, 10 ** 6, (12, 300)).astype(float), 0, 6 * 10 ** 7)], integrality=np.ones(300), bounds=Bounds(0, 1), options=dict(time_limit=30, mip_rel_gap=0))
    grace, solver.GRACE = solver.GRACE, -29
    try:
        t = time.time(); r = solver.milp(-rng.random(300), **hard)
        assert r.late and r.x is None and time.time() - t < 10
    finally: solver.GRACE = grace
    assert np.array_equal(solver.milp(c, **k).x, want)          # a new helper takes over


@pytest.mark.parametrize("text,want", [
    ("remove alcohol from the avoid list", dict(remove_avoid=["alcohol"])), ("stop avoiding pranks", dict(remove_avoid=["pranks"])), ("we no longer need to avoid politics", dict(remove_avoid=["politics"])), ("allow alcohol again", dict(remove_avoid=["alcohol"])),
    ("remove gambling from the avoid list and also avoid pranks", dict(remove_avoid=["gambling"], add_avoid=["pranks"])), ("avoid politics", dict(add_avoid=["politics"])),
    ("dont spend more than 90k on anyone", dict(max_rupees_per_creator=90000)), ("kisi ko bhi 50k se zyada mat do", dict(max_rupees_per_creator=50000)), ("never give any one more than 80k", dict(max_rupees_per_creator=80000)),
    ("add baking and drop vegetables, and keep it under 60 thousand", dict(add_topics=["baking"], remove_topics=["vegetables"], budget=60000)), ("take out DJack Survival and give the money to Bushradical", dict(remove=["DJack Survival"], include=["Bushradical"])),
])
def test_what_the_strict_judge_typed(text, want):
    r, _ = understand(text, known=["DJack Survival", "Bushradical"], limits=Limits(), topics=["camping", "vegetables"], current=7, avoids=["alcohol", "gambling", "politics", "pranks"])
    assert {k: v for k, v in r.items() if v not in (None, [], "same") and k not in ("kind", "creators")} == want


def test_follower_limits():
    from spendright.understand import follower_limit
    assert [follower_limit(x)[0] for x in ("only creators under 5 lakh followers", "5 lakh followers se kam", "nobody above a million followers", "at most 2 creators with 10,00,000 or more followers", "budget 5 lakh", "max 50k subscribers")] == [500000, 500000, None, None, None, 50000]


def test_second_round_of_the_strict_judge():
    from spendright.understand import brief_limits, named_topics, not_applied
    kw = dict(known=["Matilda"], limits=Limits(), topics=["tech"], current=17)
    want = {"this is taking 3 creators too many, make it 3 only": dict(max_creators=3), "bas 3 creators rakho": dict(max_creators=3), "add PewDiePie": dict(include=["PewDiePie"]), "crypto wale mat lena aur 2 naye creators add karo": dict(add_avoid=["crypto"], min_creators=19)}
    for q, w in want.items():
        r, _ = understand(q, **kw)
        assert {k: v for k, v in r.items() if v not in (None, [], "same") and k not in ("kind", "creators")} == w, q
        assert not not_applied(q, r, **kw), q
    assert named_topics("Electric scooters for office commuters. Tech and automobile reviewers.") == ["tech", "automobile"]
    assert named_topics("Life insurance for new parents. Personal finance and parenting voices.") == ["personal finance", "parenting"]
    assert named_topics("Protein bar. No gaming channels. At least 5 creators.") == []
    assert brief_limits("Scooters. Not more than 2 lakh to any one of them. Budget 15 lakh.")[0]["max_rupees_per_creator"] == 200000


@pytest.mark.parametrize("text,want", [
    ("We are launching a budget wireless earbud at Rs 1,999 for college students in India", None), ("Our Rs 1,999 wireless earbuds, priced at Rs 1,999", None), ("A phone at Rs 15,000 for students. Tech reviewers.", None), ("Lipstick for ₹799. Budget 8 lakh.", 800000),
    ("Phone priced at Rs 15,000, total budget is ₹12,00,000", 1200000), ("Protein bar, 8 lakh, fitness creators", 800000), ("Travel backpack, 12 lakh in total, keep about 1 lakh aside as a reserve", 1200000), ("A drone for ₹45,000. We can spend up to 15 lakh.", 1500000)])
def test_a_product_price_is_not_the_budget(text, want):
    from spendright.understand import brief_budget
    assert brief_budget(text)[0] == want


def test_what_the_final_judge_typed():
    from spendright.understand import named_topics, set_aside
    kw = dict(known=["BCpov", "Nitin Yadav", "GizmoSlip"], limits=Limits(), topics=["tech"], current=8)
    for q, w in {"Remove BCpov and don't spend more than 10 lakh in total": dict(remove=["BCpov"], budget=1000000), "Swap out Nitin Yadav for someone else, and give nobody more than 3 lakh": dict(remove=["Nitin Yadav"], max_rupees_per_creator=300000), "GizmoSlip feels too risky, take them out please": dict(remove=["GizmoSlip"]),
                 "Nobody should get more than a quarter of a lakh... sorry, I mean more than 2.5 lakh": dict(max_rupees_per_creator=250000)}.items():
        assert {k: v for k, v in understand(q, **kw)[0].items() if v not in (None, [], "same") and k not in ("kind", "creators")} == w, q
    assert named_topics("We would like travel vlog and outdoor adventure creators to carry it on a real trip.") == ["travel", "outdoor adventure"]
    assert set_aside("and keep about 1 lakh aside as a reserve") == 100000
