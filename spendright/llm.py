"""The language model reads, settles disagreements and explains. It never produces a figure of its own. It runs on this machine through Ollama, free of charge."""
import json, os, re, time, urllib.request
from dataclasses import dataclass, field

MODEL = os.environ.get("SPENDRIGHT_MODEL", "qwen3.5:4b")
OLLAMA = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")


class LLMError(RuntimeError):
    pass


@dataclass
class Meter:
    """What one plan costs to run."""
    calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    seconds: float = 0.0
    failed: int = 0
    log: list = field(default_factory=list)

    def cost(self):
        return dict(model=MODEL, calls=self.calls, tokens_in=self.tokens_in, tokens_out=self.tokens_out, seconds=round(self.seconds, 1), failed=self.failed,
                    api_usd=0.0)


def obj(**props):
    return dict(type="object", properties=props, required=list(props), additionalProperties=False)


STR, NUM = dict(type="string"), dict(type=["integer", "null"])
LIST = dict(type="array", items=STR)


WAIT, REST = float(os.environ.get("SPENDRIGHT_LLM_WAIT", 25)), 60      # seconds to wait for an answer, and to leave the model alone after it failed to answer
_down = [0.0]


def ask(system, user, schema, meter=None, max_tokens=700):
    """One structured call. Raises LLMError so callers can fall back to plain rules."""
    if time.time() < _down[0]:
        raise LLMError("the language model did not answer a moment ago; using written rules")
    m, t = meter or Meter(), time.time()
    m.calls += 1
    try:
        body = dict(model=MODEL, stream=False, think=False, format=schema, keep_alive="30m", options=dict(temperature=0, seed=1, num_ctx=8192, num_predict=max_tokens),
                    messages=[dict(role="system", content=system), dict(role="user", content=user)])
        r = json.load(urllib.request.urlopen(urllib.request.Request(OLLAMA + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=WAIT))
        text, a, b = r["message"]["content"], r.get("prompt_eval_count", 0), r.get("eval_count", 0)
        m.tokens_in += a; m.tokens_out += b
        return json.loads(text)
    except Exception as e:
        m.failed += 1
        if isinstance(e, OSError): _down[0] = time.time() + REST
        raise LLMError(f"{type(e).__name__}: {e}") from e
    finally:
        m.seconds += time.time() - t


def rupees(text):
    """The budget named in a text, if any. A sum next to the word budget, or with a rupee sign, wins over other large numbers."""
    from .understand import amounts
    found = amounts(text)
    near = [v for v, i, _ in found if re.search(r"(?:budget|spend|₹|\brs\b\.?)[^.;]{0,25}$", text[max(0, i - 40):i + 2], re.I)]
    return near[0] if near else found[0][0] if found else None


# ---- 1. read the brief -------------------------------------------------------------------------------
READ = """You turn a brand manager's brief into JSON. Copy, do not invent.
- brand: the product, in the manager's words.
- goal: what the campaign should achieve, as stated, or "".
- audience: the people who should see it (such as "students" or "ages 18 to 30"), or "".
- topics: 1 to 5 SHORT content categories (one to three words, e.g. "skincare", "gaming", "tech reviews") that a creator's channel would be about. Never video titles, and never groups of people: those are the audience.
- avoid: only things the manager explicitly says to avoid, one to three words each. [] if nothing is mentioned."""


PEOPLE = re.compile(r"beginners?|students?|adults?|teens?|teenagers?|kids?|child|children|men|women|parents?|famil(y|ies)|buyers?|customers?|professionals?|workers?|boys?|girls?|college|young|working|audiences?|people|ages?|life|channels?|creators?|content|videos?")


def read_brief(text, meter=None):
    d = ask(READ, text, obj(brand=STR, goal=STR, audience=STR, topics=LIST, avoid=LIST), meter)
    tidy = lambda xs, n: list(dict.fromkeys(x.strip().lower() for x in xs if x.strip() and len(x.split()) <= 5))[:n]
    said = text.lower()
    own = lambda t: [w for w in re.findall(r"[a-z]{3,}", t) if not PEOPLE.fullmatch(w) and w[:5] in said]
    full = lambda t: own(t) and all(PEOPLE.fullmatch(w) or w[:5] in said for w in re.findall(r"[a-z]{3,}", t))
    d["topics"] = [t for t in tidy(d["topics"], 8) if full(t)][:5]          # a topic must use the manager's own words, and is never a group of people
    says_avoid = re.search(r"\b(avoid|no|not|nothing|without|don'?t|never|exclud\w*|stay away)\b", text, re.I)
    d["avoid"] = tidy(d["avoid"], 5) if says_avoid else []
    if says_avoid and not d["avoid"]:                 # the model missed it: take the words after "avoid" / "nothing" / "no"
        found = re.findall(r"\b(?:avoid(?:ing)?|nothing|without|stay away from|no)\s+(?:any\s+|anything\s+)?([a-z][a-z \-]*?)(?=\s*(?:please|content|[.,;!\n]|$))", text, re.I)
        d["avoid"] = tidy(found, 3)
    from .understand import understand
    d["avoid"] = tidy(d["avoid"] + understand(text)[0]["add_avoid"], 6)       # the rules catch "keep away from politics and drinking"
    d["budget"] = rupees(text)
    if not d["topics"]:
        raise LLMError("no topics found in the brief")
    return d


KEYWORDS = """For each content topic, list 8 concrete words or two-word phrases that YouTube creators who specialise in it put in their video titles and tags. Be specific to the topic: no general words such as "tips", "best", "video" or "life"."""


def keywords(topics, meter=None):
    """Concrete words for topics, so that "pc building" means motherboards and not log cabins. {} if the model does not answer."""
    try:
        r = ask(KEYWORDS, json.dumps(topics), obj(**{str(i): LIST for i in range(len(topics))}), meter, 100 * len(topics))
        return {t: [k.strip().lower() for k in r[str(i)]][:8] for i, t in enumerate(topics)}
    except (LLMError, KeyError):
        return {}


# ---- 2. settle disagreements ---------------------------------------------------------------------------
SETTLE = """You settle a disagreement between three analysts about whether a brand should pay a creator.
Actions: "back" = keep as a normal candidate. "limit" = buy at most one post, to cap the damage if the doubt is right. "reject" = do not pay this creator.
You get the evidence in plain words and the usual policy for this level of doubt. Follow the policy unless the evidence gives a clear reason not to.
The performance forecast matters much more than topic trends. In our data a growing topic also brings more competing posts, so growth alone is never a reason to back or reject.
Write the reason first: one or two plain sentences for a non-technical manager, naming the evidence that decided it. Repeat the evidence correctly, add nothing, and use no digits. Call the creator "they"."""


def evidence(c):
    kinds = ["a burst of views far above normal that may have been bought", "a long silent gap in their history", "recent posts on a topic unrelated to their usual ones"]
    k = max(range(3), key=lambda i: c["kinds"][i])
    r, d = c["ratio"], c["doubt"]
    perf = "much better than their usual posts" if r >= 1.5 else "better than their usual posts" if r >= 1.15 else "about the same as their usual posts" if r > .87 else "worse than their usual posts"
    trend = "growing" if c["trend"] > .3 else "shrinking" if c["trend"] < -.3 else "steady"
    doubt = "very low, the numbers look sound" if d < .1 else "low" if d < DISCUSS else ("small but real" if d < DOUBT else "serious, a problem is more likely than not" if d < REJECT else "very high") + f"; the sign is {kinds[k]}"
    return dict(influencer_intel=f"The next posts should do {perf}.", trend_scout=f"The number of posts on their topics is {trend}.", campaign_auditor=f"Doubt about the numbers is {doubt}.",
                fit="Nearly all recent posts match the brief." if c["fit"] >= .8 else "Most recent posts match the brief.")


DISCUSS, DOUBT, REJECT = 0.25, 0.50, 0.80        # same levels as the engine


_settled = {}


def settle(c, why, meter=None):
    """Arbiter for Engine.plan. The level of doubt limits what the language model may decide. The same evidence always gets the same decision."""
    key = json.dumps([why, evidence(c), c["doubt"] >= REJECT])
    if key not in _settled:
        d = _settle(c, why, meter)
        if d["by"] != MODEL: return d                 # a fallback is not remembered: the model may be back next time
        _settled[key] = d
    return dict(_settled[key])


def _settle(c, why, meter=None):
    from .engine import Engine
    if c["doubt"] >= REJECT: policy, allowed = "reject", ["reject", "limit"]
    elif c["doubt"] >= DOUBT: policy, allowed = "limit", ["limit", "reject", "back"]
    else: policy, allowed = "back", ["back", "limit"]
    try:
        d = ask(SETTLE, json.dumps(dict(disagreement=why, evidence=evidence(c), usual_policy=policy), ensure_ascii=False), obj(reason=STR, action=dict(type="string", enum=allowed)), meter, 250)
        reason = d["reason"].strip()
        if not reason or re.search(r"\d", reason) or d["action"] not in allowed:
            raise LLMError("unusable reason")
        return dict(action=d["action"], reason=reason, by=MODEL)
    except LLMError:
        return dict(Engine.rule_arbiter(c, why), by="written rule (language model gave no usable answer)")


# ---- 3. understand the manager's follow-up ---------------------------------------------------------------
ROUTE = """A brand manager is talking about a spending plan. Work out what they want. Reply in JSON.
kind:
- "question": they ask something (why, why not, what if, how sure, explain, compare).
- "change": they want the plan changed (budget, number of creators, posts per creator, topics, avoid, include or remove a creator, be safer or bolder).
- "approve": they accept the plan.
creators: names of creators they mention, copied exactly as written, else [].
For a change, fill only what they asked for and leave the rest null or []:
- min_creators, max_posts_per_creator, max_big_creators, max_percent_per_creator: whole numbers.
- risk: "safer" or "bolder" or "same".
- remove / include: creator names to drop or to force in.
- add_topics, remove_topics, add_avoid: short topic names."""
ROUTE_SCHEMA = obj(kind=dict(type="string", enum=["question", "change", "approve"]), creators=LIST, min_creators=NUM, max_posts_per_creator=NUM, max_big_creators=NUM, max_percent_per_creator=NUM,
                   risk=dict(type="string", enum=["same", "safer", "bolder"]), remove=LIST, include=LIST, add_topics=LIST, remove_topics=LIST, add_avoid=LIST)


def route(message, plan_names, meter=None):
    """For messages the rules in understand.py did not recognise. It never sets the budget, and never a number the manager did not type."""
    d = ask(ROUTE, f"Creators in the current plan: {', '.join(plan_names)}\n\nManager: {message}", ROUTE_SCHEMA, meter, 400)
    said = message.lower()
    digits = {int(x) for x in re.findall(r"\d+", message)} | {i for i, w in enumerate("zero one two three four five six seven eight nine ten".split()) if re.search(rf"\b{w}\b", said)}
    if re.search(r"million|1\s*m\b|celebrit|\bbig\b|mega", said): digits.add(0)       # "nobody above a million" means none
    for k in ("min_creators", "max_posts_per_creator", "max_big_creators", "max_percent_per_creator"):
        if d[k] is not None and d[k] not in digits: d[k] = None
    for k in ("creators", "remove", "include", "add_topics", "remove_topics", "add_avoid"):
        d[k] = [x for x in d[k] if any(w in said for w in re.findall(r"\w{3,}", x.lower()) or [x.lower()])]
    if not re.search(r"topic|content|cover|focus|niche|categor|about|theme|target|genre", said):
        d["add_topics"] = []                              # small models like to turn stray words into topics
    if not re.search(r"saf|risk|cautio|careful|bold|aggress|brave|gambl|conservativ|daring|steady|steadier|expos", said):
        d["risk"] = "same"                                # never change the risk level unless the manager talks about risk
    d["budget"] = None
    return d


# ---- 4. answer: the model writes words, the app supplies every figure -----------------------------------
ANSWER = """You explain a creator spending plan to a brand manager who is not technical.
Answer the question directly in one to three short sentences, using ONLY the facts given.
Use words only, no digits or amounts: say "more", "less", "far below" and so on.
Start with the main reason. If the facts say why a creator was chosen or left out, give that reason and no other. Posting on the brief's topics is always good. Call creators "they".
If the facts do not contain the answer, say so in one sentence and stop. Never promise results."""


def stray_digits(text, names=()):
    """Digits in the model's words, ignoring those that belong to a creator's name."""
    for n in sorted(names, key=len, reverse=True):
        text = text.replace(n, "")
    return re.findall(r"\d[\d,.]*", text)


def answer(question, facts, names=(), meter=None):
    """The model's explanation, or None if it is unusable (the caller then shows the figures alone)."""
    note = ""
    for _ in range(2):
        try:
            a = ask(ANSWER + note, f"FACTS\n{facts}\n\nMANAGER ASKS\n{question}", obj(answer=STR), meter, 300)["answer"].strip()
        except LLMError:
            return None
        a = a.split("\n")[0].strip()                    # small models sometimes add a second paragraph about their instructions
        if a and not stray_digits(a, names):
            return a
        note = "\nWrite every number as words such as 'more' or 'most'."
    return None


DEBRIEF = """A creator campaign has just finished. Give the brand manager, who is not technical, the most useful advice for the next one.
Use ONLY the findings given. Write one or two short sentences that start with a verb, such as "Pay", "Keep" or "Rely less on". Advice only: do not describe how the campaign went.
Use words only, no digits or amounts. Call creators "they". Do not promise results."""


def debrief(findings, names=(), meter=None):
    """A plain summary of the lessons, or None if the model gives nothing usable."""
    try:
        a = ask(DEBRIEF, findings, obj(summary=STR), meter, 250)["summary"].split("\n")[0].strip()
    except LLMError:
        return None
    return a if a and not stray_digits(a, names) else None


# ---- baseline: a prompted language model predicting results ------------------------------------------------
BASELINE = """You predict how many views a new YouTube video will get. You see its title, its publication date and the views of the creator's ten previous videos, newest first. Reply with your single best estimate of the final view count as a whole number."""


def baseline_predictions(rows, workers=4):
    from concurrent.futures import ThreadPoolExecutor
    m = Meter()
    def one(r):
        try:
            return ask(BASELINE, f"Title: {r['title']}\nPublished: {r['date']}\nViews of the previous ten videos, newest first: {', '.join(map(str, r['earlier']))}", obj(views=dict(type="integer")), m, 60)["views"]
        except LLMError:
            return None
    with ThreadPoolExecutor(workers) as ex:
        ans = list(ex.map(one, rows))
    return MODEL, BASELINE, ans, m.cost()
