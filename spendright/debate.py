"""Hear the agents argue: one creator's case as a short spoken debate.

Every sentence is filled in from figures the agents already recorded for this plan. No language model is asked, and nobody is given a motive.
The wording varies from creator to creator, but the same creator in the same plan always gets the same debate.
"""
import re, zlib
from .engine import CERTAIN, DISCUSS, DOUBT
from .service import MAKERS, about, inr, many, pct, plain

SCOUT, INTEL, AUDITOR, PLANNER = "Trend Scout", "Influencer Intel", "Campaign Auditor", "Planner"
SIGNS = ["views that jump while likes do not follow", "a long silent gap in their history", "recent posts on an unrelated subject"]          # same order as the auditor's kinds
ACCUSES = re.compile(r"\b(?:b[ou]+ght|buy(?:ing)?|fak\w+|fraud\w*|cheat\w*|bots?|scam\w*|dishonest\w*|manipulat\w+|lying|lied)\b", re.I)          # words that are not repeated aloud about a named person


def chance(x): return "over 99%" if x >= .995 else pct(x)


def choose(session):
    """The creator with the most interesting disagreement, else the closest call in the plan."""
    R, at = session.result, {c["cid"]: c for c in session.cache[2]}
    paid = {x["cid"] for x in R["lines"]}

    def weight(d):
        c = at[d["cid"]]
        return (d.get("stake", "").startswith("Without the doubt"), d["action"] != "back", d["cid"] in paid, c["per_post"] * c["publish"][0], -d["cid"])
    if open_ := [d for d in R["decisions"] if d["cid"] in at]: return max(open_, key=weight)["cid"]
    return min(R["lines"], key=lambda x: (x["cushion"] if x.get("cushion") is not None else 9, -x["expected"], x["cid"]))["cid"]


def debate(session, cid=None):
    """Returns dict(cid, name, turns=[dict(agent, key, text, stance)], decision). A stance is "for", "against", "neutral", "opens", "decides" or "result"."""
    R = session.result
    if not R or not R["ok"]: raise ValueError("There is no plan to argue about yet.")
    if cid is None: cid = choose(session)
    c = next((c for c in session.cache[2] if c["cid"] == cid), None)
    if c is None: raise ValueError("The agents only argue about creators who fit this brief.")
    name, line = c["name"], next((x for x in R["lines"] if x["cid"] == cid), None)
    ruling = next((d for d in R["decisions"] if d["cid"] == cid), None)
    say = lambda slot, *ways: ways[zlib.crc32(f"{cid}/{slot}".encode()) % len(ways)]
    turns = []
    turn = lambda agent, stance, text: turns.append(dict(agent=agent, key={SCOUT: "trend", INTEL: "intel", AUDITOR: "auditor", PLANNER: "planner"}[agent], stance=stance, text=text))
    cost, doubted = f"₹{inr(c['price'])}", c["doubt"] >= DISCUSS

    turn(PLANNER, "opens", say("open", f"Next on my table is {name}, at {cost} a post, so make your case.", f"{name} costs {cost} a post, and I want to hear every side before I spend it.",
                               f"Let us settle {name}: {cost} a post, yes or no?", f"One name, one price: {name}, {cost} a post, so who will speak first?"))
    scout = lambda: turn(SCOUT, *_scout(c, say))
    if not doubted: scout()
    turn(INTEL, *_forecast(c, say))
    if doubted: scout()
    turn(AUDITOR, *_audit(c, say))
    turn(INTEL, *_range(c, say, doubted))
    if not session.replayed and not ruling and c["fit"] < .7:          # a weak match is worth a turn; a good one would only slow the scene down
        fit = pct(c["fit"])
        turn(SCOUT, "for" if c["fit"] >= .8 else "neutral", say("fit", f"May I add that {fit} of their recent posts are on this brief's topics?", f"I also checked the match, and {fit} of their recent posts are on the brief's topics.", f"One more thing from me: {fit} of their recent posts are on the topics you asked for."))
    if line and not ruling: turn(PLANNER, "decides", _reason(session, c, line, ruling, say))          # a ruling on a clash already says what was weighed
    text, short = _verdict(session, c, line, ruling, say)
    turn(PLANNER, "decides", text)
    if session.replayed: turn(PLANNER, "result", _outcome(session, c, say))
    return dict(cid=cid, name=name, turns=turns, decision=short)


def _scout(c, say):
    """Growth of the topics this creator really posts about."""
    z, T = c["trend"], [t for t in c["topics"] if t["topic"] not in MAKERS]
    if z > .3 or z < -.3:
        t = (max if z > 0 else min)(T, key=lambda t: t["growth"], default=None)
        if not t or (t["growth"] < 1.05 if z > 0 else t["growth"] > .95):
            return ("for", say("scout", "Curious thing: taken together, I expect their topics to do better than most over the next four weeks.", "I like where they stand, because I expect their topics as a whole to do better than most in the next four weeks.")) if z > 0 else \
                   ("against", say("scout", "I went looking for a rising wave, but I expect their topics as a whole to do worse than most over the next four weeks.", "This makes me wonder, because I expect their topics as a whole to do worse than most in the next four weeks."))
    elif T: t = max(T, key=lambda t: t["posts"])
    else: return "neutral", say("scout", "I searched their recent posts for a topic I can speak for and found none, so I stay out of this one.", "No topic I track stands out in their recent posts, so I will listen instead.")
    g, n, q = f"{t['growth']:.2f} times", many(t["posts"], "recent post"), f"“{t['topic']}”"
    if t["growth"] >= 1.05:
        return "for", say("scout", f"Look what I found: I expect posts about {q} to reach {g} their current number in four weeks, and this creator has {n} on it.", f"Can you feel this one coming: {q}, heading for {g} its current number of posts in four weeks by my forecast, with {n} from them already on it?", f"I am excited about {q}: my forecast is {g} the current number of posts in four weeks, and they have {n} on it.")
    if t["growth"] <= .95:
        return "against", say("scout", f"I wish I had better news, but I expect posts about {q} to shrink to {g} their current number in four weeks, and they have {n} on it.", f"What worries me is {q}: I expect only {g} the current number of posts in four weeks, and they have {n} on it.", f"The moment may be passing for {q}: I expect posts about it to fall to {g} their current number in four weeks, and they have {n} on it.")
    return "neutral", say("scout", f"I looked hard at {q}, where they have {n}, and I expect it to hold about steady at {g} its current number of posts.", f"No wave here: {q}, with {n} from them, should stay near its current level, at {g} the number of posts.", f"I was hoping for a surprise in {q}, where they have {n}, but I expect {g} the current number of posts, so about the same.")


def _forecast(c, say):
    e, u, r = about(c["per_post"]), about(c["usual"]), f"{c['ratio']:.1f} times"
    if c["ratio"] >= 1.15:
        return "for", say("intel", f"To be exact, I forecast about {e} views a post, which is {r} their usual {u}.", f"The numbers are on their side: about {e} views a post against a usual {u}, or {r} as many.", f"My forecast is {r} their usual result: about {e} views a post, where they usually get {u}.")
    if c["ratio"] <= .87:
        return "against", say("intel", f"To be exact, I forecast about {e} views a post, only {r} their usual {u}.", f"I have to mark them down: about {e} views a post against a usual {u}, which is {r} as many.", f"My figures point down, to about {e} views a post, where they usually get {u}, so {r} their normal.")
    return "neutral", say("intel", f"Steady as a clock: I forecast about {e} views a post, close to their usual {u}.", f"No drama in my figures, with about {e} views a post forecast and {u} as their usual.", f"I measure about {e} views a post, against a usual {u}, so expect more of the same.")


def _audit(c, say):
    p, sign = chance(c["doubt"]), SIGNS[max(range(3), key=lambda i: c["kinds"][i])]
    if c["doubt"] >= DOUBT:
        return "against", say("audit", f"I must object: I put the chance of a problem with these numbers at {p}, and the sign I see is {sign}, though a doubt is not proof.", f"Stop there, please, because my check puts the chance of a problem at {p}, and the sign is {sign}, which is a doubt and not proof.", f"I say this carefully, since a doubt is not proof: the chance of a problem is {p}, and what I see looks most like {sign}.")
    if c["doubt"] >= DISCUSS:
        return "against", say("audit", f"A word of caution: I put the chance of a problem at {p}, and the nearest sign is {sign}, but a doubt is not proof.", f"I am not at ease, with the chance of a problem at {p} and a hint of {sign}, although that is not proof of anything.", f"Something small bothers me, a hint of {sign}, so I put the chance of a problem at {p}, which is a doubt and not proof.")
    return "for", say("audit", f"I checked for sudden jumps, silent gaps and unrelated posts, and I put the chance of a problem at {p}, so I will not stand in the way.", f"I compared their views, likes, gaps and subjects, and the numbers look sound, with the chance of a problem at {p}.", f"I looked for trouble and found little: the chance of a problem is {p}, so the numbers look sound to me.")


def _range(c, say, doubted):
    """The honest part of a forecast: how far off it could be, or whether the post goes out at all."""
    if c["publish"][0] <= .9:
        p = chance(c["publish"][0])
        return "against", say("range", f"One thing I cannot ignore is delivery: I put the chance that they post at all in the next 28 days at {p}.", f"My bigger concern is silence, because the chance that they post at all in the next 28 days is {p}.")
    lo, hi = about(min(c["low"], c["per_post"])), about(max(c["high"], c["per_post"]))
    if doubted: return "for", say("range", f"Noted, but on the history I was given, my 80% range for one post runs from {lo} to {hi} views.", f"I respect that, and I can only answer with my 80% range for one post: {lo} to {hi} views.", f"I hear the doubt, yet my 80% range for one post still runs from {lo} to {hi} views.")
    return "neutral", say("range", f"For the record, my 80% range for one post runs from {lo} to {hi} views, so do not treat the middle as a promise.", f"I would rather be honest than bold: my 80% range for one post is {lo} to {hi} views.", f"Please write down the spread too, because my 80% range for one post is {lo} to {hi} views.")


def _rates(session, c, line):
    """Views per ₹1,000 after the allowance for risk: this creator, and the whole plan."""
    at = {x["cid"]: x for x in session.cache[2]}
    k = line["posts"] if line else 1
    whole = sum(session._value(at[x["cid"]], x["posts"]) for x in session.result["lines"])
    return about(session._value(c, k) / (k * c["price"]) * 1000), about(whole / session.result["total"]["cost"] * 1000), session._value(c, k) / (k * c["price"]) < whole / session.result["total"]["cost"]


def _reason(session, c, line, ruling, say):
    if ruling:
        why = re.sub(r"(?<=[^.])[.!?]+\s+(?=[A-Z“])", "; ", plain(ruling["reason"])).rstrip(". ")
        if not ACCUSES.search(why): return say("reason", f"You two disagree, and this is the reason on my record: {why}.", f"I have heard enough, and I wrote down why: {why}.", f"Here is how I settled that argument: {why}.")
        return say("reason", f"You two disagree, so I weighed the forecast against a chance of a problem of {chance(c['doubt'])}.", f"I have heard enough, and what I had to weigh was the forecast against a chance of a problem of {chance(c['doubt'])}.")
    mine, plan, worse = _rates(session, c, line)
    if line and line.get("cushion") is not None and line["cushion"] < .6:
        x = pct(max(line["cushion"], .01))
        return say("reason", f"This one is closer than it looks, because if their forecast fell by about {x}, someone else would take their place.", f"You should know how thin the margin is: a forecast about {x} lower, and I would replace them.")
    if mine == plan: return say("reason", f"For me it comes down to value, and they offer about {mine} views per ₹1,000 after allowing for risk, the same as the whole plan.", f"I count views for the money: about {mine} per ₹1,000 after allowing for risk, level with the whole plan.")
    than = "less" if worse else "more"
    return say("reason", f"For me it comes down to value, and they offer about {mine} views per ₹1,000 after allowing for risk, against {plan} for the whole plan.", f"I count views for the money: about {mine} per ₹1,000 after allowing for risk, which is {than} than the {plan} of the whole plan.", f"Follower count does not move me; about {mine} views per ₹1,000 after allowing for risk does, next to {plan} for the whole plan.")


def _verdict(session, c, line, ruling, say):
    """What the plan really did, in one sentence, and the same in a few words."""
    name, act, stake = c["name"], ruling and ruling["action"], (ruling or {}).get("stake", "")
    if line:
        k, buy = many(line["posts"], "post"), f"{many(line['posts'], 'post')} for ₹{inr(line['cost'])}"
        if c["cid"] in session.force: return f"You asked for {name}, so they are in: {buy}, with about {about(line['expected'])} views expected.", f"In, at your request: {buy}"
        if act == "limit" and (got := re.match(r"Without the doubt we would have bought (.+?); we bought", stake)): return f"My ruling is a small bet: without the doubt I would have bought {got.group(1)}, but I am buying {buy}, with about {about(line['expected'])} views expected.", f"In, one post at most: {buy}"
        if act == "limit": return say("end", f"My ruling is a small bet and no more: {buy}, with about {about(line['expected'])} views expected.", f"So I cap the risk at {k}: ₹{inr(line['cost'])} for about {about(line['expected'])} expected views."), f"In, one post at most: {buy}"
        return say("end", f"Decided: I am buying {buy}, and I expect about {about(line['expected'])} views.", f"That settles it, {name} is in with {buy} and about {about(line['expected'])} views expected.", f"My answer is yes: {buy}, for about {about(line['expected'])} expected views."), f"In: {buy}"
    if c["cid"] in session.exclude: return f"You asked me to leave {name} out, so they stay out.", "Out, at your request"
    if session.ceiling and c["followers"] > session.ceiling: return f"They have more followers than your limit of {inr(session.ceiling)}, so they stay out.", "Out: over your follower limit"
    if c["doubt"] >= CERTAIN or act == "reject":
        if got := re.match(r"Without the doubt we would have bought (.+?); we bought 0\. That keeps (₹[\d,]+)", stake): return say("end", f"My answer is no: without the doubt I would have bought {got.group(1)}, and saying no keeps {got.group(2)} away from numbers we doubt.", f"I am not paying {name}: that is {got.group(1)} I would otherwise have bought, and {got.group(2)} kept away from numbers in doubt."), "Out: too much doubt"
        return say("end", f"My answer is no: with this much doubt, I am not paying {name}.", f"I am leaving {name} out, because the doubt is too large to pay for."), "Out: too much doubt"
    if c["price"] > session.limits.cap: return f"One post costs ₹{inr(c['price'])}, more than the ₹{inr(session.limits.cap)} allowed for one creator, so {name} stays out.", "Out: over the limit for one creator"
    mine, plan, worse = _rates(session, c, None)
    if worse and mine != plan: return say("end", f"I am leaving {name} out: about {mine} views per ₹1,000 after allowing for risk loses to {plan} for the plan I have.", f"My answer is no, because the plan earns about {plan} views per ₹1,000 after allowing for risk and {name} would bring {mine}."), "Out: weaker value"
    return say("end", f"It is a near miss: {name} is good value, but the money or a limit was better used on others.", f"I am leaving {name} out, not for poor value, but because the money or a limit was better used elsewhere."), "Out: money better used elsewhere"


def _outcome(session, c, say):
    """The last word belongs to what really happened."""
    x = next((x for x in session.replayed["lines"] if x["cid"] == c["cid"]), None)
    if x:
        got, gone = about(x["got"]), x["missing"]
        if gone == x["bought"]: return f"Then came the real 28 days: {many(gone, 'post')} paid for, none published, so I earned nothing here."
        lost = f", and {gone} of {x['bought']} posts never appeared" if gone else ""
        if x["got"] > x["high"]: return say("real", f"And then the real 28 days beat us all: {got} views, above my high estimate of {about(x['high'])}{lost}.", f"What really happened was better than my high estimate of {about(x['high'])}: {got} views{lost}.")
        if x["got"] < x["low"]: return say("real", f"And then the real 28 days proved my forecast wrong: {got} views, below even the low estimate of {about(x['low'])}{lost}.", f"I have to own this one, because it really earned {got} views, under my low estimate of {about(x['low'])}{lost}.")
        side = "level with" if got == about(x["expected"]) else "above" if x["got"] > x["expected"] else "below"
        return say("real", f"And what really happened: {got} views, {side} the {about(x['expected'])} I expected and inside the range{lost}.", f"The real 28 days gave {got} views, {side} my {about(x['expected'])} and inside the range{lost}.")
    if not c["actual"]: return "What they really earned is not in this replay, so I cannot tell you who was right."
    v, e = c["actual"][0], c["per_post"]
    if v <= 0: return "And what really happened: one post from them would have brought no views in those 28 days."
    side = "level with" if about(v) == about(e) else "above" if v > e else "below"
    return say("real", f"And what really happened: their next post earned {about(v)} views, {side} the forecast of {about(e)}.", f"For honesty's sake, their next post really earned {about(v)} views, {side} the {about(e)} we forecast.")


def spoken(session, message, note=lambda s: None):
    """A message that was spoken, answered as usual, except that it can never seal the plan: "approve" only asks for the button."""
    session.approve = lambda: dict(reply="To approve, check the plan on screen and press “Approve and seal”. Nothing is sealed yet.", plan=None, checked="", confirm=True)
    try: return session.say(message, note)
    finally: del session.approve
