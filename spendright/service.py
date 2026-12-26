"""One manager's conversation: brief in, plan out, questions answered, changes applied, plan approved."""
import difflib, json, re, time, uuid
import numpy as np
from dataclasses import asdict, replace
from datetime import datetime
from . import llm
from .brief import AVOID_SHARE, FIT_SHARE, SEEDS, Brief, expand
from .config import *
from .engine import CERTAIN, DOUBT, Engine
from .planner import CAUTION, best_plan, chance_to_beat, check, most_followed, simulate, solve, twins, worth
from .replay import bought, compare_plans, lessons, replay, seal
from .understand import DROP, bad_sum, brief_by_rules, brief_limits, brief_budget, set_aside, follower_limit, named_topics, not_applied, understand

LEVELS = [0.0, CAUTION, .5, .75, .95]          # the risk dial, from boldest to most careful; the second level is the tuned default
NAMES = ["Boldest", "Balanced", "Careful", "More careful", "Most careful"]
CAVEAT = "Past posts suggest what may work; they do not prove what will. Prices are simulated from follower counts."


def inr(n):
    """1234567 -> 12,34,567"""
    s = str(int(round(n))); neg, s = s.startswith("-"), s.lstrip("-")
    if len(s) > 3:
        h, t = s[:-3], s[-3:]
        s = re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", h) + "," + t
    return ("-" if neg else "") + s


def about(n):
    """Views to three significant figures, so the plan does not look more exact than it is."""
    n = max(float(n), 0)
    if n < 100: return str(int(round(n)))
    k = 10 ** (len(str(int(n))) - 3)
    return inr(round(n / k) * k)


def lakh(n): return f"{n / 1e7:.2f} crore" if n >= 1e7 else f"{n / 1e5:.1f} lakh" if n >= 1e5 else about(n)


def plain(reason):
    """A recorded reason without the model's talk about policies and actions."""
    keep = [x for x in re.split(r"(?<=[.!?])\s+", reason) if not re.match(r"(?:Therefore|Thus|So|Hence|Following)\b|.*\bthe action is\b|I (?:will|reject|limit)\b", x)]
    return re.sub(r",? (?:and )?which overrides the usual policy[^.]*|The evidence from (?=Campaign Auditor)", "", " ".join(keep)).strip() or reason


MAKERS = {"samsung", "apple", "iphone", "xiaomi", "redmi", "oneplus", "huawei", "sony", "nike", "adidas", "canon", "nikon", "sephora", "maybelline", "mac", "nyx", "amazon", "walmart", "netflix", "disney", "fortnite", "minecraft", "roblox", "pubg", "tesla", "bmw", "honda", "toyota"}          # other companies' names are no topic for a brand's video


VAGUE = {"budget", "money", "price", "prices", "views", "business", "businesses", "product", "products", "brand", "brands", "online", "shop", "shopping", "store", "company", "startup", "marketing", "promotion", "viral", "whatsapp", "something", "thing", "things", "stuff", "sale", "sales", "launch", "campaign", "kuch", "kuchh", "bhi", "bhai", "chalega", "log", "dekhein", "dekhe", "sab", "acha", "accha", "karna", "chahiye", "hamara", "mera", "anything", "whatever", "everyone"}


def many(n, word): return f"{n} {word}{'' if n == 1 else 's'}"


def an(x): return ("an " if re.match(r"8|11%|18%|under", x) else "a ") + x


def pct(x): return "under 1%" if 0 <= x < .005 else f"{round(100 * x)}%"


ABOUT_PLAN = re.compile(r"plan|creator|influenc|youtub|channel|budget|money|spen[dt]|rupee|lakh|crore|view|cost|pric|pay|paid|risk|safe|topic|trend|post|video|limit|rule|agent|audit|scout|forecast|predict|estimat|range|low|high|sure|certain|guarantee|trust|fake|follow|subscrib|campaign|brief|brand|product|date|when|start|expect|result|roi|sales|profit|return|approv|chang|cheap|good|best|better|worst|bad|why|who|which|whom|add|remove|drop|include|avoid|replace|swap|undo|reach|audience|data|model|explain|reason|summar|compar|differ|more|less|fewer|kyu|kyon|kaun|kitn|paisa|hata|jod|kam|zyada|chahiye|percent|half|double|quarter|value|number|fit|suit|disagree|won|top|biggest|small|long|next|happen|wrong|chose|choos|pick|decid|target|learn|lesson|work|earn|fail|miss|chance|likely")


from .answers import Answers


class Session(Answers):
    def __init__(self, engine, d, use_llm=True):
        self.eng, self.d, self.use_llm = engine, d, use_llm
        self.id = uuid.uuid4().hex[:12]
        self.brief, self.limits, self.caution = Brief(), Limits(), CAUTION
        self.exclude, self.force, self.most, self.cache, self.verdicts, self.ceiling, self.pending = set(), {}, {}, None, {}, None, None
        self.history = []
        self.meter, self.version, self.approved, self.result, self.replayed, self.before = llm.Meter(), 0, None, None, None, None

    read_by, notes, aside, read_limits, earlier = "as given", [], 0, None, None

    # ---- build a plan ----------------------------------------------------------------------------
    def read(self, text):
        """The language model reads the brief. If it is not available, known topics are picked out by rule."""
        if bad := bad_sum(text): raise ValueError(bad)
        asked, rest = brief_limits(text)
        self.read_by = llm.MODEL
        try:
            if not self.use_llm: raise llm.LLMError("switched off")
            b = llm.read_brief(text, self.meter)
        except llm.LLMError:
            b, self.read_by = brief_by_rules(text, list(SEEDS) + [w for v in SEEDS.values() for w in v], self.eng.trends.topics), "written rules (language model unavailable)"
        b["topics"] = [t for t in b["topics"] if t not in VAGUE and not re.match(r"(?:no|not|without|avoid)\b", t)]
        b["avoid"] = list(dict.fromkeys(y for y in (re.sub(r"\s+(?:recipes?|videos?|content|channels?|creators?|posts?|people|topics?)$", "", x) for x in b["avoid"]) if y not in ("recipe", "recipes", "videos", "content", "channels", "creators")))
        T = self.eng.text
        clear = [t for t in named_topics(text) if t in SEEDS or any(w in T.vocab for w in (t, *t.split()))]
        clear = [t for t in clear if t not in VAGUE and not llm.PEOPLE.fullmatch(t)]
        if clear:                                                # what the manager named wins over what the model inferred
            b["topics"] = (clear + [t for t in b["topics"] if (t in SEEDS or set(t.split()) & {w for c in clear for w in c.split()}) and not any(t in c or c in t for c in clear)])[:5]
        guess, inferred = None, []
        if not b["topics"] and self.use_llm:                     # a goal in a sentence: work out who would reach these buyers, and say what was assumed
            try:
                inferred, risk = llm.infer(text, lambda t: t in SEEDS or all(w in T.vocab for w in t.split()), self.meter)
                b["topics"] = inferred
                if not b["avoid"]: b["avoid"] = risk
                else: risk = []
            except llm.LLMError: pass
        if not b["topics"]:                                      # no topic named: try the most specific word the data knows, and say so
            T = self.eng.text
            trade = re.search(r"\b([a-z]{4,})\s+(?:business|shop|store|brand|start-?up|company|stall|cafe|factory)\b", text.lower())
            if trade and trade.group(1) in T.vocab and trade.group(1) not in VAGUE: guess = trade.group(1); b["topics"] = [guess]
            words = {w: T.creators_using[T.vocab[w]] for w in re.findall(r"[a-z]{4,}", re.split(r"\b(?:avoid|no|not|without|don'?t|for)\b", text.lower())[0]) if w in T.vocab and not llm.PEOPLE.fullmatch(w) and not re.match(r"launch|sell|promot|advertis|market|campaign|brand|product|budget|lakh|crore|rupee|want|need|best|cheap|premium|quality", w)}
            words = {w: n for w, n in words.items() if 20 <= n <= 400 and w not in VAGUE}
            if words and not guess: guess = min(words, key=words.get); b["topics"] = [guess]
        if not b["topics"]:
            raise ValueError("I could not find a topic in that brief. Name at least one, such as skincare, gaming or cooking.")
        fresh = [t for t in b["topics"] if t not in SEEDS]
        self.brief = Brief(b["brand"], b["goal"], b["audience"], b["topics"], b["avoid"], self._words(fresh))
        budget, idle = brief_budget(rest)                        # a sum meant for one creator, or the price of the product, is not the budget
        self.aside = set_aside(text)
        if (asked["max_rupees_per_creator"] or 0) >= (budget or self.limits.budget):      # a cap as large as the whole budget is really the budget
            budget, asked["max_rupees_per_creator"] = budget or asked["max_rupees_per_creator"], None
        if self.brief.brand.lower().strip() in VAGUE | {"", "a campaign"}: self.brief = replace(self.brief, brand=self.brief.topics[0].capitalize())
        if budget and budget < 5_000: raise ValueError(f"A budget of ₹{inr(budget)} cannot buy a post. The cheapest one costs ₹5,000.")
        if budget or self.aside: self.limits = replace(self.limits, budget=max((budget or self.limits.budget) - self.aside, 5_000))
        self.brief = replace(self.brief, brand=re.sub(r"(?i)[\s,]+(?:(?:priced?|costing|costs|sold|selling|available|starting)\s+)*(?:at|for|from|of)?\s*(?:rs\.?|₹|inr)\s*[\d,.]*.*$|^(?:a|an|our|the|new)\s+", "", self.brief.brand).strip() or self.brief.brand)
        done, cannot = self._change(dict(asked, kind="change"))
        done = [x for x in done if not re.match(r"(?:added|removed) topic", x)]
        self.notes = ([f"Limits taken from your brief: {'; '.join(done)}."] if done else []) + [x for x in cannot if "already" not in x]
        self.read_limits = self.limits
        lost = [t for t in named_topics(text) if t not in SEEDS and not any(w in T.vocab for w in (t, *t.split())) and t not in VAGUE and not all(llm.PEOPLE.fullmatch(w) for w in t.split())]
        if lost: self.notes.append("Our data has too few videos about " + " or ".join(f"“{t}”" for t in lost) + ", so the plan does not cover it.")
        if self.aside: self.notes.append(f"₹{inr(self.aside)} of the budget is kept aside, as your brief asks.")
        if idle: self.notes.append("I did not use " + " and ".join(f"₹{inr(v)}" for v in dict.fromkeys(idle)) + " from your brief. If it is a limit, tell me what it limits, such as “at most ₹" + inr(idle[0]) + " per creator”.")
        if inferred: self.notes.insert(0, f"You did not name topics, so I chose creators in {' and '.join([', '.join(inferred[:-1])] * (len(inferred) > 1) + inferred[-1:])}" + (f" and will avoid {risk[0]}" if risk else "") + ". Tell me if that is not right, for example “add travel”.")
        if guess: self.notes.insert(0, f"Your brief names no topic, so I looked for creators who post about “{guess}”. Add a topic, such as skincare or gaming, if that is not right.")

    def build(self, note=lambda s: None):
        t = time.time()
        key = json.dumps([self.brief.topics, self.brief.avoid])
        if not self.cache or self.cache[0] != key:
            note("Finding creators who fit the brief")
            terms = expand(self.brief, self.eng.text)
            missing = [x for x in self.brief.topics if x not in terms[0]]
            ids = self.eng.eligible(*terms, self.d, note, self.meter) if terms[0] else ([], [], [])
            note(f"Forecasting and checking {len(ids[0])} creators")
            self.cache = (key, terms, self.eng.candidates(self.brief, self.d, terms=terms, cids=ids) if len(ids[0]) else [], missing)
            self.verdicts = {}
        cands = self.cache[2]
        note("Settling disagreements and splitting the budget")

        def arbiter(c, why):
            if c["cid"] not in self.verdicts:
                v = llm.settle(c, why, self.meter) if self.use_llm else dict(self.eng.rule_arbiter(c, why), by="written rule")
                self.verdicts[c["cid"]] = v
            return dict(self.verdicts[c["cid"]])
        r = self.eng.plan(self.brief, self.d, self.limits, self.caution, arbiter, exclude=self.exclude | {c["cid"] for c in cands if self.ceiling and c["followers"] > self.ceiling}, force=self.force, cands=cands, most=self.most)
        self.version += 1
        self.approved = self.replayed = None
        self.plan, self.caps = r["plan"], r["caps"]
        self._stakes(r)
        self.result = self._report(r, time.time() - t)
        return self.result

    def _value(self, c, k):
        return sum(c["publish"][:k]) * worth(c, self.caution)

    def _total(self, plan, cands):
        return sum(self._value(cands[i], k) for i, k in plan)

    def _why(self, c):
        """Evidence for one creator, in plain words."""
        out = [f"Next posts forecast at about {c['ratio']:.1f} times their usual {about(c['usual'])} views." if c["ratio"] >= 1.15 or c["ratio"] <= .87 else f"Steady: next posts forecast close to their usual {about(c['usual'])} views."]
        out.append(f"{pct(c['fit'])} of recent posts are on the brief's topics.")
        if c["topics"]:
            up = [t for t in c["topics"] if t["growth"] >= 1.05]
            if c["trend"] > .3 and up: out.append("Trend Scout expects more posts about " + " and ".join(f"“{t['topic']}”" for t in up[:2]) + " in the next four weeks, so the subject is timely.")
            elif c["trend"] < -.3: out.append("Trend Scout expects fewer posts on their main topics in the next four weeks.")
        out.append(f"Published {many(c['posts28'], 'post')} in the last 28 days, so the brand's posts are likely to go out." if c["publish"][0] > .9 else f"Only {an(pct(c['publish'][0]))} chance they post at all in the next 28 days.")
        out.append(f"Numbers look sound ({pct(c['doubt'])} chance of a problem)." if c["doubt"] < .25 else f"The auditor sees {an(pct(c['doubt']))} chance of a problem.")
        return out

    def _recent(self, cid, n=12):
        """The evidence behind a forecast: the creator's latest results that were known on the plan date."""
        st = self.eng.store
        s = st.before(cid, self.d - RESULT_LAG + 1)
        return [dict(date=iso(st.day[i]), views=float(st.views[i]), title=st.title[i][:90], video=st.video[int(i)] if st.video is not None else None) for i in range(max(s.start, s.stop - n), s.stop)]

    def _report(self, r, seconds):
        cands, plan, cost = r["cands"], r["plan"], 0
        base = dict(id=self.id, version=self.version, brief=self.brief.dict(), limits=dict(asdict(self.limits), **(dict(max_followers=self.ceiling) if self.ceiling else {})), caution=self.caution, risk_level=LEVELS.index(self.caution), date=iso(self.d), can_replay=self.d + 27 <= self.eng.store.last_day, ends=iso(self.d + 27), status=r["status"], candidates=len(cands),
                    unknown_topics=self.cache[3], decisions=[dict(d, reason=plain(d["reason"])) for d in r["decisions"]], caveat=CAVEAT, read_by=self.read_by, can_undo=bool(self.history), rising=[{k: v for k, v in x.items() if k != "actual"} for x in self.eng.rising(self.cache[1][0], self.d)], seconds=round(seconds, 1), llm=self.meter.cost())
        if not plan:
            tip = "" if len(cands) >= self.limits.min_creators else f" Our data has {many(len(cands), 'creator')} who truly fit {' and '.join(self.brief.topics)}. Any plan would have to use people who do not suit your product, so we would rather say no. Try a broader or related topic."
            return dict(base, ok=False, status=(r["status"] + tip).strip(), lines=[], rejected=[], would_change=[], total=None, notes=self.notes)
        chosen = {cands[i]["cid"]: k for i, k in plan}
        lines = []
        for i, k in plan:
            c = cands[i]; live = sum(c["publish"][:k])
            one = simulate([(i, k)], cands)
            lines.append(dict(cid=c["cid"], channel=c["channel"], name=c["name"], url=f"https://www.youtube.com/channel/{c['channel']}" if c["channel"] else "", category=c["category"], followers=c["followers"], band=BANDS[band(c["followers"])], posts=k, price=c["price"],
                              cost=c["price"] * k, expected=c["per_post"] * live, low=min(one["low"], c["per_post"] * live), high=max(one["high"], c["per_post"] * live), usual=c["usual"], ratio=c["ratio"], doubt=c["doubt"], trend=c["trend"], fit=c["fit"], topics=c["topics"], angle=c["angle"] if c["angle"] and c["angle"]["topic"] not in MAKERS else None,
                              recent=self._recent(c["cid"]), proof=self.eng.proof(self.cache[1][0], c["cid"], self.d), reasons=self._why(c)))
        cost = sum(x["cost"] for x in lines); sim = simulate(plan, cands)
        total = dict(cost=cost, left=self.limits.budget - cost, posts=sum(x["posts"] for x in lines), creators=len(lines), expected=sim["expected"], low=min(sim["low"], sim["expected"]), high=sim["high"])
        notes = [n for n in self.notes if not (n.startswith("Limits taken") and replace(self.limits, budget=0) != replace(self.read_limits, budget=0))]          # once they change, the boxes at the top say what applies
        if total["left"] > .1 * self.limits.budget: notes.append(f"₹{inr(total['left'])} stays unspent. Within these limits, no other post was worth buying.")
        for t in self.eng.topic_split([x["cid"] for x in lines], self.cache[1][0], self.d) if len(self.brief.topics) > 1 else []:
            notes.append(f"None of the chosen creators posts much about “{t}”: others offered more views for the money. If this topic matters most, remove the others.")
        full = self._total(plan, cands)
        per_k = lambda c: self._value(c, 1) / c["price"] * 1000
        plan_rate = full / cost * 1000
        # strongest creators left out, and exactly what it would take to bring them in
        fate = {d["cid"]: d for d in r["decisions"]}
        rest = sorted((c for c in cands if c["cid"] not in chosen), key=lambda c: -self._value(c, 1) * min(1, per_k(c) / plan_rate + .15))
        out_, change = [], []
        for c in rest[:6]:
            d = fate.get(c["cid"])
            if c["cid"] in self.exclude: why = "You asked to leave this creator out."
            elif self.ceiling and c["followers"] > self.ceiling: why = f"They have more followers than your limit of {inr(self.ceiling)}."
            elif c["doubt"] >= CERTAIN or (d and d["action"] == "reject"): why = (d["reason"] if d else "The auditor is almost certain something is wrong with the numbers, so the system never backs them.")
            else:
                forced, st = solve(cands, self.limits, self.caution, r["caps"], {**self.force, c["cid"]: 1})
                rate = f"{about(per_k(c))} views per ₹1,000, allowing for risk, against {about(plan_rate)} for this plan"
                if c["price"] > self.limits.cap: why = f"One post costs ₹{inr(c['price'])}, more than the ₹{inr(self.limits.cap)} allowed for one creator."
                elif not forced: why = f"Cannot be added without breaking a limit ({rate})."
                else:
                    k = next(q for i, q in forced if cands[i]["cid"] == c["cid"])
                    need = max(full - self._total(forced, cands), 0) / max(self._value(c, k), 1e-9)
                    why = (f"Weaker value: {rate}." if per_k(c) < plan_rate else f"Good value ({rate}), but the money or a limit was better used on the creators chosen.")
                    if 0 < need < 1.5 and self.caution <= CAUTION: change.append(dict(gap=need, text=f"{c['name']} would enter the plan if their forecast rose by about {pct(max(need, .01))}."))
            if d and d["action"] == "reject" and c["doubt"] < CERTAIN:
                change.append(dict(gap=.2, text=f"Proof that {c['name']}'s numbers are genuine, such as their own analytics, would put them back in the running."))
            out_.append(dict(cid=c["cid"], name=c["name"], followers=c["followers"], price=c["price"], per_post=c["per_post"], doubt=c["doubt"], why=why))
        for x in lines:
            c = next(c for c in cands if c["cid"] == x["cid"])
            if c["cid"] in self.force: x["cushion"] = None; continue          # in because the manager asked, not because of the forecast
            alt, _ = solve(cands, self.limits, self.caution, {**r["caps"], c["cid"]: 0}, {k: v for k, v in self.force.items() if k != c["cid"]})
            if alt and self.caution <= CAUTION:
                drop = (full - self._total(alt, cands)) / max(self._value(c, x["posts"]), 1e-9)
                x["cushion"] = min(max(drop, 0), 1)
                if drop < .6: change.append(dict(gap=drop, text=f"{x['name']} would be replaced if their forecast fell by about {pct(max(drop, .01))}."))
        rival = most_followed(cands, self.limits)
        tw = twins(plan, cands, self.caution)
        pair = lambda c, k: dict(cid=c["cid"], name=c["name"], price=c["price"], expected=c["per_post"] * c["publish"][0], low=min(c["low"], c["per_post"]), high=c["high"], chosen=k)
        beat = chance_to_beat(plan, rival, cands)
        if beat < .5: notes.insert(0, f"Warning: this plan would probably earn fewer views than simply paying the most-followed creators; it wins in only {pct(beat)} of simulations. " + (f"That simple plan backs only {many(len(rival), 'creator')}, which breaks your limit of at least {self.limits.min_creators}. " if len(rival) < self.limits.min_creators else "") + (f"It also relies on {many(k, 'creator')} whose numbers the auditor doubts. " if (k := sum(cands[i]["doubt"] >= DOUBT for i, _ in rival)) else "") + "A larger budget or a wider choice of topics may help.")
        base.update(thin=f"Our data is thin here: only {len(cands)} creators truly fit this brief, so there was little to choose from." if len(cands) < 15 else None, matched=getattr(self.eng, "matched", None), beats_obvious=beat, twins=[pair(cands[tw[0]], True), pair(cands[tw[1]], False)] if tw else None)
        change.append(dict(gap=9, text="Confirmation of posting dates: any bought post that does not go out within 28 days counts as zero here."))
        return dict(base, ok=True, lines=lines, total=total, notes=notes, rejected=out_, would_change=[c["text"] for c in sorted(change, key=lambda c: c["gap"])[:5]])

    def _stakes(self, r):
        """What each settled disagreement means in money: posts not bought, rupees protected, views given up."""
        cands, now = r["cands"], {r["cands"][i]["cid"]: k for i, k in r["plan"]}
        ex = lambda p: sum(cands[i]["per_post"] * sum(cands[i]["publish"][:k]) for i, k in p)
        for d in r["decisions"]:
            if d["action"] == "back" or not r["plan"]: continue
            alt = best_plan(cands, self.limits, min(self.caution, CAUTION), {c: k for c, k in r["caps"].items() if c != d["cid"]}, self.force)[0]
            k = next((k for i, k in alt if cands[i]["cid"] == d["cid"]), 0); have = now.get(d["cid"], 0)
            if k > have:
                c = next(c for c in cands if c["cid"] == d["cid"])
                d["stake"] = f"Without the doubt we would have bought {many(k, 'post')}; we bought {have}. That keeps ₹{inr((k - have) * c['price'])} away from doubtful numbers and gives up about {about(max(ex(alt) - ex(r['plan']), 0))} forecast views."
            else: d["stake"] = "The plan would not have paid them more even without the doubt."

    # ---- talk about it ------------------------------------------------------------------------------
    def find(self, name):
        """Best match for a creator name: first among candidates, then everyone in the data."""
        clean = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
        q = clean(name)
        if len(q) < 3: return None
        for pool in ([(c["name"], c["cid"]) for c in (self.cache[2] if self.cache else [])], [(r["name"], c) for c, r in self.eng.store.C.items()]):
            names = {clean(n): c for n, c in pool}
            if q in names: return names[q]
            part = [n for n in names if min(len(n), len(q)) >= 5 and (n.startswith(q) or q.startswith(n)) and min(len(n), len(q)) / max(len(n), len(q)) >= .7]
            if part: return names[min(part, key=lambda n: abs(len(n) - len(q)))]
            near = difflib.get_close_matches(q, list(names), 1, .93)
            if near: return names[near[0]]
        return None

    def explain(self, cid):
        """Everything known about one creator and the plan, as sentences."""
        R, c = self.result, next((c for c in self.cache[2] if c["cid"] == cid), None)
        line, rej = next((x for x in R["lines"] if x["cid"] == cid), None), next((x for x in R["rejected"] if x["cid"] == cid), None)
        who = self.eng.store.C[cid]
        s = [f"{who['name']}: {inr(who['followers'])} followers, ₹{inr(price(who['followers']))} per post."]
        if c is None:
            a, b = self._fit_of(cid)
            if who["company"]: s.append("Not considered: this is a company's own channel, not a creator a brand can hire.")
            elif a < FIT_SHARE: s.append(f"Not considered: only {pct(a)} of their recent posts are on the brief's topics, and the rule needs at least {pct(FIT_SHARE)}.")
            elif b > AVOID_SHARE: s.append(f"Not considered: {pct(b)} of their recent posts touch something the brief says to avoid (the most allowed is {pct(AVOID_SHARE)}).")
            elif (n := self._posts28(cid)) < 3: s.append(f"Not considered: they published {many(n, 'post')} in the last 28 days and the rule needs 3, so bought posts might never appear.")
            else: s.append("Not considered: many creators post about these topics, and this one was not among the closest or their titles did not clearly suit the brief.")
            return " ".join(s)
        rate = lambda x, k: self._value(x, k) / (k * x["price"]) * 1000
        if line:
            other = max((rate(x, 1) for x in self.cache[2] if x["price"] == c["price"] and x["doubt"] < .25 and x["cid"] not in {y["cid"] for y in R["lines"]}), default=0)
            s.append(f"Main reason chosen: they offer about {about(rate(c, line['posts']))} views per ₹1,000, allowing for risk" + (f", against {about(other)} for the best creator at the same price who was left out." if 0 < other < rate(c, line["posts"]) else ", and they fit the budget and limits better than the alternatives.") + " Follower count was not a reason; it only sets the price.")
            s.append(f"In the plan with {line['posts']} post{'s' * (line['posts'] > 1)} for ₹{inr(line['cost'])}, expected to earn about {about(line['expected'])} views (low {about(line['low'])}, high {about(line['high'])}).")
        s += self._why(c)
        d = next((d for d in R["decisions"] if d["cid"] == cid), None)
        if d: s.append(f"The agents disagreed: {d['conflict']}. Decision: {d['action']}. {d['reason']}")
        if rej: s.append("Main reason left out: " + rej["why"][0].lower() + rej["why"][1:])
        elif not line and c["price"] > self.limits.cap:
            s.append(f"Main reason left out: one post costs more than the ₹{inr(self.limits.cap)} allowed for one creator.")
        elif not line:
            t, f = R["total"], self._value(c, 1) / c["price"] * 1000
            s.append(f"Main reason left out: weaker value. They offer {about(f)} views per ₹1,000, allowing for risk; the chosen creators together offer {about(self._total([(self.cache[2].index(q), x['posts']) for x in R['lines'] for q in self.cache[2] if q['cid'] == x['cid']], self.cache[2]) / t['cost'] * 1000)}.")
        return " ".join(s)

    def _fit_of(self, cid):
        from .brief import fit_scores
        a, b = fit_scores(self.eng.store, self.eng.text, *self.cache[1][:2], self.d, [cid])
        return float(a[0]), float(b[0])

    def facts(self, cids=()):
        R = self.result
        if not R["ok"]: return R["status"]
        t, L = R["total"], self.limits
        s = [f"Plan for {self.brief.brand}: {t['creators']} creators, {t['posts']} posts, ₹{inr(t['cost'])} of the ₹{inr(L.budget)} budget, ₹{inr(t['left'])} left over.",
             f"Expected total: about {about(t['expected'])} views, with a low estimate of {about(t['low'])} and a high estimate of {about(t['high'])} (an 80% range).",
             f"Limits: at least {L.min_creators} creators" + (f" and at most {L.max_creators}" if L.max_creators else "") + f", at most {L.max_mega} with 10,00,000 or more followers, at most {L.max_posts} posts each, at most ₹{inr(L.cap)} each.",
             "Creators in the plan: " + "; ".join(f"{x['name']} ({x['posts']} posts, ₹{inr(x['cost'])}, about {about(x['expected'])} views, low {about(x['low'])}, high {about(x['high'])}, {pct(x['doubt'])} chance of a problem)" for x in R["lines"]) + ".",
             "How it chooses: it maximises expected views after a penalty for how far each creator could fall short, inside every limit. Follower count only sets the price.",
             "Certainty: no plan is guaranteed. " + CAVEAT + " The data has no sales, profit or audience age information, so return on investment cannot be stated."]
        if cids: s = s[:1] + [self.explain(c) for c in cids]
        else:
            s += ["Strongest creators left out: " + "; ".join(f"{x['name']}: {x['why']}" for x in R["rejected"][:4]), "What would change the plan: " + " ".join(R["would_change"][:4])]
            s.append("Topics expected to grow: " + ", ".join(x["topic"] for x in R["rising"][:5]) + ".")
            if R["decisions"]: s.append("Disagreements settled: " + " ".join(f"{d['name']}: {dict(back='kept', limit='one post at most', reject='not paid')[d['action']]}. {plain(d['reason'])}" for d in R["decisions"][:4]))
        return "\n".join(s)

    def listen(self, message):
        """What the manager wants: exact rules first, the language model only for what they do not recognise."""
        cands, R = self.cache[2], self.result
        shown = [x["name"] for x in R["lines"] + R["rejected"]] + [self.eng.store.C[c]["name"] for c in self.exclude]
        known = shown + [c["name"] for c in cands] + [self.eng.store.C[int(c)]["name"] for c in self.eng.people if message.strip().endswith("?")]
        T = self.eng.text
        everyday = {n for n in set(known) if n.lower() in T.vocab and T.creators_using[T.vocab[n.lower()]] >= 60}      # names that are also ordinary words
        message = self._full_names(message, everyday)
        kw = dict(known=known, limits=self.limits, topics=self.brief.topics, strict=everyday, current=len(R["lines"]), avoids=self.brief.avoid)
        m, sure = understand(message, **kw)
        self.left = not_applied(message, m, **kw) if m["kind"] == "change" else []
        self.guessed = False
        if sure or not self.use_llm:
            return m if sure else dict(m, kind="question")
        try:
            got = llm.route(message, shown[:20], self.meter)
            if got["kind"] == "approve": got["kind"] = "question"          # a plan is only ever sealed on an unmistakable approval
            low = message.lower()
            for k in ("creators", "remove", "include"): got[k] = [n for n in got[k] if n.lower().rstrip(". ") in low]          # never act on someone the manager did not name
            if not re.search(DROP, low): got["remove"] = []
            self.guessed = got["kind"] == "change"
            return dict(m, **{k: v for k, v in got.items() if v not in (None, [], "same")})
        except llm.LLMError:
            return dict(m, kind="question")

    def say(self, message, note=lambda s: None):
        """Returns dict(reply, plan or None, figures, checked)."""
        note("Reading your message")
        self.left = []
        if self.pending:
            m, self.pending = self.pending, None
            if re.fullmatch(r"\W*(?:yes|yeah|yep|yup|haan?|ha\s*ji|ok(?:ay)?|sure|correct|right|do\s+it|go\s+ahead|please\s+do)(?:\W+(?:please|do\s+it|go\s+ahead|ji|kar\s*do))?\W*", message, re.I): return self._make(m, note)
            if re.fullmatch(r"\W*(?:no|nope|nahi|nahin|don'?t|cancel|leave\s+it)\W*", message, re.I): return dict(reply="All right, nothing has changed.", plan=None, checked="")
        if direct := self.direct(message): return direct
        if quick := self._simple(message, note): return quick
        if not re.search(r"\b(?:why|than|when)\b|\?", message, re.I) and re.search(r"\b(?:cheaper|less\s+expensive|too\s+(?:expensive|costly)|cost\s+less|sasta)\b", message, re.I) and not re.search(r"\d", message):
            b = min(self.limits.budget, self.result["total"]["cost"]) if self.result["ok"] else self.limits.budget
            return dict(reply=f"To spend less, give me a budget, for example “Set the budget to ₹{inr(b * .8)}”. The plan now uses ₹{inr(self.result['total']['cost'])}." if self.result["ok"] else "Tell me the budget you have.", plan=None, checked="")
        most, rest = follower_limit(message)
        if most and most != self.ceiling: return self._cap_followers(most, rest, note)
        if most: message = rest if re.search(r"\w{4,}", rest) else f"{inr(most)} followers is already the limit"
        m = self.listen(message)
        if m["kind"] == "change" and self.guessed: return self._ask_first(m)
        if m["kind"] == "approve":
            return self.approve() if self.result["ok"] else dict(reply="There is no valid plan to approve yet.", plan=None, checked="")
        if m["kind"] == "undo":
            return self.undo(note)
        ids = [(n, self.find(n)) for n in dict.fromkeys(m["creators"] + m["remove"] + m["include"])]
        named, unknown = [c for _, c in ids if c is not None][:3], [n for n, c in ids if c is None]
        if m["kind"] == "change" and isinstance(m["budget"], int) and 5_000 <= m["budget"] < self.limits.budget / 2 and not re.search(r"budget|total|overall|spend|paisa|half|quarter|%|percent|cut|reduce|lower|trim", message, re.I):
            return dict(reply=f"Do you mean the whole budget, or the most for one creator? Say “budget ₹{inr(m['budget'])}” or “at most ₹{inr(m['budget'])} per creator”. Nothing has changed yet.", plan=None, checked="")
        if m["kind"] == "change":
            before = self._state()
            done, cannot = self._change(m)
            if done:
                old = self.result
                new = self._try_build(before, note)
                if not new["ok"]:
                    clash = self._clash() if self.force else None
                    self._put_back()
                    return dict(reply=f"I tried: {'; '.join(done)}. {clash or new['status']} I kept the previous plan.", plan=None, checked="")
                self.history.append(before)
                new["can_undo"] = True
                left = " I did not understand and did not apply: " + "; ".join(f"“{x}”" for x in self.left) + "." if self.left else ""
                return dict(reply=self._diff(old, new, done) + (" " + " ".join(cannot) if cannot else "") + left + self._gone(), plan=new, checked="all figures come from the planner")
            if cannot:
                return dict(reply=" ".join(cannot), plan=None, checked="")
            if not named and not unknown:
                return dict(reply="I did not catch what to change. You can change the budget, any limit, the topics or the risk level, or add and remove creators by name.", plan=None, checked="")
        if unknown and not named:
            return dict(reply=f"{' and '.join(unknown)} {'is' if len(unknown) == 1 else 'are'} not in our data, so I cannot say anything about them. The plan is chosen from {inr(len(self.eng.people))} creators we have history for.", figures=[], plan=None, checked="looked up by name")
        note("Checking the facts")
        if re.search(r"\bagents?\b|disagree|\bwho\s+won\b", message, re.I) and not named:                 # small models mix up agents and creators, so this is answered from the record
            D = self.result["decisions"]
            return dict(reply="These are the cases where the agents disagreed, and how each was settled." if D else "The agents did not disagree on anyone close to this plan.", figures=[f"{d['name']}: {d['conflict']}. Decision: {dict(back='kept', limit='one post at most', reject='not paid')[d['action']]}. {d.get('stake', '')}".strip() for d in D], plan=None, checked="taken from the plan's record")
        if named and re.search(r"\b(?:buy|bought|fake|bots?|trust|genuine|real|cheat|inflat\w+)\b", message, re.I):
            seen = [c["doubt"] for c in self.cache[2] if c["cid"] in named]          # trust is about evidence, so the language model does not get to say yes
            head = "They are not among the candidates for this brief, so I have no view to share." if not seen else "The auditor found nothing wrong, but that is not proof." if max(seen) < .25 else "Be careful: the auditor has doubts."
            return dict(reply=head, figures=[self._trust(c) for c in named], plan=None, checked="taken from the auditor's record")
        return self.from_facts(message, named)

    def _simple(self, message, note):
        """Messages that need no model: greetings, starting again, impossible sums and things that are not about the plan."""
        low = re.sub(r"[^\w\s]", "", message.lower()).strip()
        tell = lambda s: dict(reply=s, plan=None, checked="")
        if not low: return tell("Ask me why a creator was chosen, or tell me what to change, such as “budget 8 lakh” or “at least 6 creators”.")
        if re.fullmatch(r"(?:hi+|hey+|hello+|namaste|good\s+(?:morning|afternoon|evening))(?:\s+(?:there|team|everyone|ji))?", low): return tell("Hello. Ask me why a creator was chosen, or tell me what to change in the plan.")
        if re.fullmatch(r"(?:ok(?:ay)?\s+)?(?:thanks?(?:\s+you)?|thank\s+you|shukriya|dhanyavaad|great|nice|cool|bye)(?:\s+(?:a\s+lot|so\s+much|very\s+much|bye))?", low): return tell("You're welcome. The plan is unchanged.")
        if re.fullmatch(r"help|who\s+are\s+you|what\s+(?:can|do)\s+you\s+do|how\s+does\s+this\s+work", low): return tell("I explain and change this spending plan. You can ask why a creator was chosen or left out, change the budget or any limit, add or remove topics and creators, ask for less risk, undo, or approve the plan.")
        steps = re.search(r"\b(?:undo|go\s+back|revert)\b.*?\b(two|2|three|3|four|4)\b", low)
        if steps and not self.history and not re.search(r"budget|creator|lakh", low): return tell("There is nothing to undo: this is the first plan.")
        if steps and self.history and not re.search(r"budget|creator|lakh", low):
            n = min({"two": 2, "2": 2, "three": 3, "3": 3, "four": 4, "4": 4}[steps.group(1)], len(self.history)); now, old = self._state(), self.result
            for k, v in self.history[-n].items(): setattr(self, k, v)
            new = self._try_build(now, note); del self.history[-n:]; new["can_undo"] = bool(self.history)
            return dict(reply=self._diff(old, new, ["the last change is undone, and there was no earlier one" if n == 1 else f"the last {n} changes are undone"]) + self._gone(), plan=new, checked="all figures come from the planner")
        if re.search(r"\b(?:remove|no\s+more|lift|drop|cancel|without|delete|hata\w*|take\s+(?:away|off))\b[^.;]*\b(?:limits?|cap|maximum|restriction)\b", low) and not re.search(r"\d", low): return self._make(lambda: self._lift(low), note)
        bit = re.search(r"\b(?:a\s+(?:little\s+)?bit|a\s+little|slightly|thoda)\b", low)
        if bit and re.search(r"budget|spend|money|paisa|kharch", low) and not re.search(r"\d", low):
            up = re.search(r"\b(?:up|more|increase|raise|badha\w*|zyada)\b", low); b = int(round(self.limits.budget * (1.1 if up else .9), -3))
            self.pending = dict(understand("")[0], kind="change", budget=b)
            return tell(f"Shall I set the budget to ₹{inr(b)}, which is 10% {'more' if up else 'less'}? Say “yes” to do it, or tell me another amount.")
        if (share := re.search(r"\b(?:put|give|spend|invest)\s+(\d+)\s*(?:%|percent)?\s*(?:of\s+(?:the\s+)?(?:money|budget))?\s+(?:on|to|in)\s+(?:the\s+)?(?:best|top|one|first|biggest)\b", re.sub(r"%", " percent", message.lower()))):
            return tell(f"I cannot fix how much one creator gets: the planner buys the best value inside your limits. I can only set the most one creator may get, for example “at most {share.group(1)}% per creator”. Nothing has changed.")
        if re.search(r"\bforget\s+(?:it\s+all|everything|the\s+whole\s+thing|all\s+(?:of\s+)?(?:this|that))|\bstart\s+(?:over|again|afresh|from\s+scratch)\b", low) and not re.search(r"\d", low): low = "reset"
        if re.fullmatch(r"(?:please\s+)?(?:reset(?:\s+(?:it|everything|the\s+plan))?|start\s+(?:over|again)|(?:go\s+)?back\s+to\s+(?:the\s+)?(?:start|first\s+plan|original(?:\s+plan)?))", low):
            if not self.history: return tell("This is already the first plan.")
            now, old = self._state(), self.result
            for k, v in self.history[0].items(): setattr(self, k, v)
            new = self._try_build(now, note); self.history.append(now); new["can_undo"] = True
            return dict(reply=self._diff(old, new, ["back to the first plan"]) + self._gone(), plan=new, checked="all figures come from the planner")
        if re.fullmatch(r"(?:please\s+)?(?:remove|drop|delete|cut)\s+(?:everyone|everybody|all(?:\s+(?:of\s+them|the\s+creators|creators))?)", low): return tell("A plan needs creators. Name the ones to remove, or change the topics to get different people.")
        if bad := bad_sum(message): return tell(bad)
        if not ABOUT_PLAN.search(low) and not any(n.lower() in message.lower() for n in [x["name"] for x in (self.result["lines"] + self.result["rejected"])]) and understand(message, limits=self.limits, topics=self.brief.topics)[0]["kind"] in (None, "question"):
            known = [c["name"] for c in self.cache[2]]
            if not understand(message, known=known, limits=self.limits, topics=self.brief.topics)[0]["creators"]: return tell("I can only help with this spending plan. Ask about a creator, the money, the risk or the topics, or tell me what to change.")

    def _cap_followers(self, most, rest, note):
        """"Only creators under 5 lakh followers", on its own or with other changes."""
        before, old, big = self._state(), self.result, 0
        self.guessed = False
        m = self.listen(rest) if re.search(r"\d|budget|topic|remove|add|avoid|risk|post", rest, re.I) else None
        done, cannot = self._change(m) if m and m["kind"] == "change" and not self.guessed else ([], [])
        self.ceiling = most
        new = self._try_build(before, note)
        if not new["ok"]:
            self._put_back(); return dict(reply=f"I tried: no creator above {inr(most)} followers. {new['status']} I kept the previous plan.", plan=None, checked="")
        self.history.append(before); new["can_undo"] = True
        lost = " I did not apply this part: “" + rest.strip(" ,.") + "”." if self.guessed or not done and len(re.findall(r"\w{4,}", re.sub(r"\b(?:only|creators?|influencers?|with|people|please|want|chahiye|sirf|chhote|small|use|from)\b", "", rest))) > 1 else ""
        big = sum(c["followers"] > most for c in self.cache[2])
        return dict(reply=self._diff(old, new, done + [f"no creator above {inr(most)} followers, which rules out {many(big, 'candidate')}"]) + (" " + " ".join(cannot) if cannot else "") + lost + self._gone(), plan=new, checked="all figures come from the planner")

    def _ask_first(self, m):
        """The language model guessed what was meant. Say the guess and wait for a yes."""
        now = self._state()
        done, cannot = self._change(m)
        for k, v in now.items(): setattr(self, k, v)
        if not done: return dict(reply=" ".join(cannot) or "I did not understand that. You can change the budget, any limit, the topics or the risk level, or add and remove creators by name.", plan=None, checked="")
        self.pending = m
        return dict(reply=f"I am not sure I understood. Do you want this: {'; '.join(done)}? Say “yes” to do it. Nothing has changed yet.", plan=None, checked="")

    def _make(self, m, note, extra=""):
        """Applies a change that is already understood, or keeps the old plan and says why."""
        before, old = self._state(), self.result
        done, cannot = self._change(m) if isinstance(m, dict) else m()
        if not done: return dict(reply=" ".join(cannot), plan=None, checked="")
        new = self._try_build(before, note)
        if not new["ok"]:
            self._put_back(); return dict(reply=f"I tried: {'; '.join(done)}. {new['status']} I kept the previous plan.", plan=None, checked="")
        self.history.append(before); new["can_undo"] = True
        return dict(reply=self._diff(old, new, done) + (" " + " ".join(cannot) if cannot else "") + self._gone(), plan=new, checked="all figures come from the planner")

    def _lift(self, low):
        """Takes away a limit the manager no longer wants."""
        L = self.limits
        if re.search(r"follow", low) and self.ceiling: self.ceiling = None; return ["no follower limit any more"], []
        if re.search(r"post|video", low): self.limits = replace(L, max_posts=3); return (["up to 3 posts per creator, the most the rules allow"], []) if L.max_posts < 3 else ([], ["The limit is already 3 posts per creator, the most the rules allow."])
        if re.search(r"big|million|10\s*lakh|mega", low): self.limits = replace(L, max_mega=2); return (["up to 2 creators with 10,00,000 or more followers, the most the rules allow"], []) if L.max_mega < 2 else ([], ["The rules allow at most 2 creators with 10,00,000 or more followers."])
        if re.search(r"per\s+creator|one\s+creator|each|per\s+person|share|percent|money", low):
            if L.max_share >= 1 and not L.max_rupees: return [], ["There is no limit per creator now."]
            self.limits = replace(L, max_share=1.0, max_rupees=None); return ["no limit on what one creator can get (the competition rules allow at most 35%)"], []
        if L.max_creators: self.limits = replace(L, max_creators=None); return ["no upper limit on the number of creators"], []
        return [], ["Tell me which limit to remove: per creator, posts per creator, followers or number of creators."]

    def _gone(self):
        return " Your earlier approval no longer applies: approve the new plan when you are happy." if self._safe[1]["approved"] else ""

    KEPT = ("result", "plan", "caps", "cache", "verdicts", "approved", "replayed", "version")

    def _try_build(self, before, note):
        """Builds with the new settings. If anything goes wrong, the session is exactly as it was."""
        self._safe = (before, {k: (dict(v) if isinstance(v := getattr(self, k, None), dict) and k == "verdicts" else v) for k in self.KEPT})
        try:
            old = self.result; new = self.build(note)
            if new["ok"]: self.earlier = old
            return new
        except Exception:
            self._put_back()
            raise

    def _put_back(self):
        for part in self._safe:
            for k, v in part.items(): setattr(self, k, v)

    def _clash(self):
        """If the plan fails only because of a creator the manager insisted on, say who."""
        if solve(self.cache[2], self.limits, CAUTION, self.caps)[0]:
            return "It clashes with " + " and ".join(self.eng.store.C[c]["name"] for c in self.force) + ", whom you asked to include. Remove them or loosen a limit."

    # ---- undo ----------------------------------------------------------------------------------------
    def _state(self):
        return dict(brief=self.brief, limits=self.limits, caution=self.caution, exclude=set(self.exclude), force=dict(self.force), most=dict(self.most), ceiling=self.ceiling)

    def undo(self, note=lambda s: None):
        if not self.history:
            return dict(reply="There is nothing to undo: this is the first plan.", plan=None, checked="")
        now, old = self._state(), self.result
        for k, v in self.history[-1].items(): setattr(self, k, v)
        new = self._try_build(now, note)
        self.history.pop()
        new["can_undo"] = bool(self.history)
        return dict(reply=self._diff(old, new, ["the last change is undone"]) + self._gone(), plan=new, checked="all figures come from the planner")

    def _trust(self, cid):
        """The auditor's evidence about one creator."""
        c = next((c for c in self.cache[2] if c["cid"] == cid), None); n = self.eng.store.C[cid]["name"]
        if not c: return f"{n} is not a candidate for this brief, so the auditor's view was not used."
        k = ["views that jump while likes do not follow", "a long silent gap in their history", "recent posts on an unrelated subject"]
        return f"{n}: chance of a problem, according to the auditor: {pct(c['doubt'])}. It checked for " + "; ".join(f"{a} ({pct(p)})" for a, p in zip(k, c["kinds"])) + ". It cannot see views that were bought together with likes."

    def _relevant(self, q):
        """The lines of the fact sheet that bear on a general question."""
        F, R = self.facts().split("\n"), self.result
        if not R["ok"]: return F
        pick = []
        if re.search(r"limit|rule|allow|at most|at least", q, re.I): pick.append(F[2])
        if re.search(r"left out|reject|miss|not chosen|other creators", q, re.I): pick += [f"{x['name']}: {x['why']}" for x in R["rejected"][:4]]
        if re.search(r"what would|what if|change|replace", q, re.I): pick += R["would_change"][:4]
        if re.search(r"disagree|agent|conflict|argu", q, re.I): pick += [f"{d['name']}: {d['conflict']}. Decision: {d['action']}." for d in R["decisions"][:4]]
        if re.search(r"guarantee|certain|sure|roi|return|profit|sales|promise", q, re.I): pick += [F[1], F[5]]
        if re.search(r"trend|topic|grow|rising", q, re.I): pick += [f"Trend Scout expects posts about “{x['topic']}” to reach {x['predicted']:.2f} times their current number in four weeks." for x in R["rising"][:4]]
        if re.search(r"risk", q, re.I) and R["lines"]:
            x = max(R["lines"], key=lambda x: (x["expected"] - x["low"]))
            pick.append(f"The widest gap between expected and low is {x['name']}: about {about(x['expected'])} expected, {about(x['low'])} in a bad case.")
        return pick or F[:2]

    def _change(self, m):
        """Applies what was asked. Returns (what was done, what could not be done and why)."""
        L, done, cannot = self.limits, [], []
        if m["budget"] is not None:
            if m["budget"] < 5_000: cannot.append("That budget is too small to buy a single post.")
            elif m["budget"] != L.budget: L = replace(L, budget=m["budget"]); done.append(f"budget is now ₹{inr(m['budget'])}" + (f", with at most ₹{inr(L.cap)} per creator" if m["max_percent_per_creator"] is None and not m["max_rupees_per_creator"] else ""))
            else: cannot.append(f"The budget is already ₹{inr(L.budget)}.")
        want = m["min_creators"]
        if want == "more": want = len(self.result["lines"]) + 2
        if want is not None:
            if want < 1: cannot.append("A plan needs at least one creator.")
            elif want != L.min_creators:
                L = replace(L, min_creators=want, max_creators=L.max_creators if L.max_creators and L.max_creators >= want else None); done.append(f"at least {many(want, 'creator')}" + (" (the competition rules ask for at least 4)" if want < 4 else ""))
            else: cannot.append(f"The plan already needs at least {many(want, 'creator')}.")
        if m["max_creators"]:
            L = replace(L, max_creators=m["max_creators"], min_creators=min(L.min_creators, m["max_creators"])); done.append(f"at most {many(m['max_creators'], 'creator')}" + (" (the competition rules ask for at least 4)" if m["max_creators"] < 4 else ""))
        v = m["max_posts_per_creator"]
        if v is not None:
            if v > 3: cannot.append("The rules allow at most three posts from one creator, and forecasts only cover three.")
            elif v < 1: cannot.append("At least one post per creator is needed for a plan.")
            elif v != L.max_posts: L = replace(L, max_posts=v); done.append(f"at most {many(v, 'post')} per creator")
            else: cannot.append(f"The limit is already {many(v, 'post')} per creator.")
        v = m["max_big_creators"]
        if v is not None:
            if v != L.max_mega: L = replace(L, max_mega=v); done.append(f"at most {many(v, 'creator')} with 10,00,000 or more followers" if v else "no creators with 10,00,000 or more followers")
            else: cannot.append(f"The limit is already {many(v, 'creator')} with 10,00,000 or more followers.")
        v = m["max_percent_per_creator"]
        if m["max_rupees_per_creator"]:
            if m["max_rupees_per_creator"] != L.max_rupees: L = replace(L, max_rupees=m["max_rupees_per_creator"]); done.append(f"at most ₹{inr(L.max_rupees)} per creator")
            else: cannot.append(f"The limit is already ₹{inr(L.max_rupees)} per creator.")
        if v is not None:
            if not 0 < v <= 100: cannot.append("A share of the budget has to be between 1% and 100%.")
            elif abs(v / 100 - L.max_share) > 1e-9: L = replace(L, max_share=v / 100, max_rupees=None); done.append(f"at most {v:g}% of the budget (₹{inr(v / 100 * L.budget)}) per creator")
            else: cannot.append(f"The limit is already {pct(v / 100)} of the budget per creator.")
        self.limits = L
        if m["risk"] in ("safer", "bolder"):
            i = LEVELS.index(self.caution) + (2 if m["risk"] == "safer" else -1)
            new = LEVELS[min(max(i, 0), len(LEVELS) - 1)]
            if new != self.caution: self.caution = new; done.append("the plan is more careful" if m["risk"] == "safer" else "the plan is bolder")
            else: cannot.append(f"The plan is already on its {'most careful' if m['risk'] == 'safer' else 'boldest'} setting.")
        if len(m["remove"]) == 1 and len(m["include"]) == 1:              # a swap happens only if the newcomer can really join
            c = self.find(m["include"][0]); x = next((x for x in self.cache[2] if x["cid"] == c), None)
            if x is None or x["doubt"] >= CERTAIN or x["price"] > L.cap or self.verdicts.get(c, {}).get("action") == "reject": m = dict(m, remove=[])
        for n, k in m["cap_creator"]:
            c = self.find(n)
            if c is not None and 0 < k <= 3 and self.most.get(c) != k: self.most[c] = k; done.append(f"at most {many(k, 'post')} from {self.eng.store.C[c]['name']}")
        for n in m["remove"]:
            c = self.find(n)
            if c is not None and c not in self.exclude: self.exclude.add(c); self.force.pop(c, None); done.append(f"{self.eng.store.C[c]['name']} is left out")
        for n in m["include"]:
            c = self.find(n); cand = next((x for x in self.cache[2] if x["cid"] == c), None)
            if c is None: cannot.append(f"{n} is not in our data.")
            elif cand is None: cannot.append(f"{self.eng.store.C[c]['name']} cannot be added. " + self.explain(c).split("Not considered: ")[-1].capitalize())
            elif cand["doubt"] >= CERTAIN or self.verdicts.get(c, {}).get("action") == "reject": cannot.append(f"{cand['name']} cannot be added: the auditor sees a {pct(cand['doubt'])} chance that something is wrong with their numbers.")
            elif cand["price"] > L.cap: cannot.append(f"{cand['name']} cannot be added: one post costs ₹{inr(cand['price'])}, more than the ₹{inr(L.cap)} allowed for one creator.")
            elif any(x["cid"] == c for x in self.result["lines"]) and c not in self.exclude: cannot.append(f"{cand['name']} is already in the plan. Money that is freed goes to whoever earns the most views for it.")
            else: self.force[c] = 1; self.exclude.discard(c); done.append(f"{cand['name']} is included")
        low = lambda xs: list(dict.fromkeys(x.strip().lower() for x in xs if x.strip()))
        have, av = self.brief.topics, [t for t in low(m["add_avoid"]) if t not in self.brief.avoid]
        topics = low(m["set_topics"]) or [t for t in have if t not in low(m["remove_topics"])] + [t for t in low(m["add_topics"]) if t not in have]
        fresh = [t for t in topics if t not in have and t not in SEEDS]
        words = dict(self.brief.words, **self._words(fresh))
        known = expand(Brief(topics=topics, words=words), self.eng.text)[0]
        cannot += [f"“{t}” is already a topic." for t in low(m["add_topics"]) if t in have]
        for t in low(m["remove_avoid"]):
            if t in self.brief.avoid: self.brief = replace(self.brief, avoid=[a for a in self.brief.avoid if a != t]); done.append(f"no longer avoiding {t}")
            else: cannot.append(f"The plan is not avoiding “{t}”.")
        for t in topics:
            if t not in known: cannot.append(f"No creator in the data talks about “{t}”.")
        topics = [t for t in topics if t in known]
        if av and not expand(Brief(avoid=av), self.eng.text)[1]:
            cannot.append(f"I do not know which words would signal “{', '.join(av)}”, so I cannot filter it. Name words that would appear in a title."); av = []
        if topics and topics != have or av:
            done += [f"added topic {t}" for t in topics if t not in have] + [f"removed topic {t}" for t in have if t not in topics] + [f"now avoiding {t}" for t in av]
            self.brief = replace(self.brief, words=words, topics=topics or have, avoid=self.brief.avoid + av)
        elif not topics: cannot.append("The plan needs at least one topic.")
        return done, cannot

    def _diff(self, a, b, done):
        s = "Done: " + "; ".join(done) + "."
        if not b["ok"]: return s + " " + b["status"]
        A, B = {x["cid"]: x for x in a["lines"]}, {x["cid"]: x for x in b["lines"]}
        t = b["total"]
        if a["ok"] and {(x["cid"], x["posts"]) for x in a["lines"]} == {(x["cid"], x["posts"]) for x in b["lines"]}: return "I made that change (" + "; ".join(done) + f"), but the best plan is still the same: {many(t['creators'], 'creator')} for ₹{inr(t['cost'])}, about {about(t['expected'])} views."
        s += f" The new plan spends ₹{inr(t['cost'])} on {t['creators']} creators and expects about {about(t['expected'])} views (low {about(t['low'])}, high {about(t['high'])})."
        if a["ok"]: s += f" The previous plan expected about {about(a['total']['expected'])}."
        inn, outn = [B[c]["name"] for c in B if c not in A], [A[c]["name"] for c in A if c not in B]
        if t["left"] > .1 * b["limits"]["budget"]: s += f" ₹{inr(t['left'])} stays unspent, because no other post was worth buying within these limits."
        some = lambda l: ", ".join(l[:8]) + (f" and {len(l) - 8} more" if len(l) > 8 else "") + "."
        if inn: s += " Added: " + some(inn)
        if outn: s += " Dropped: " + some(outn)
        return s

    # ---- what each agent is worth, and what risk costs -----------------------------------------------
    def without(self):
        """The same plan with each agent switched off, judged by what all three agents know together."""
        cands = self.cache[2]
        full, at = self.result, {c["cid"]: c for c in cands}
        out = []
        for agent, use in (("intel", ("trend", "auditor")), ("trend", ("intel", "auditor")), ("auditor", ("intel", "trend"))):
            cs = self.eng.candidates(self.brief, self.d, use=use, terms=self.cache[1], cids=self._ids())
            quick = lambda c, w: dict(self.verdicts.get(c["cid"]) or self.eng.rule_arbiter(c, w))
            p = self.eng.plan(self.brief, self.d, self.limits, self.caution, quick, use, self.exclude, self.force, cs)["plan"]
            mine = {cs[i]["cid"]: k for i, k in p}
            real = [(cands.index(at[c]), k) for c, k in mine.items() if c in at]
            old = {x["cid"]: x["posts"] for x in full["lines"]}
            s = simulate(real, cands) if real else dict(expected=0, low=0, high=0)
            doubt = sum(at[c]["price"] * k for c, k in mine.items() if at[c]["doubt"] >= .5)
            out.append(dict(agent=agent, expected=s["expected"], low=s["low"], doubtful=doubt, joins=[at[c]["name"] for c in mine if c not in old], leaves=[at[c]["name"] for c in old if c not in mine], same=mine == old, reason=self._idle(agent, cands) if mine == old else None, plan=[[c, k] for c, k in mine.items()]))
        self.off, self.off_version = {o["agent"]: o.pop("plan") for o in out}, self.version
        doubt = sum(at[x["cid"]]["price"] * x["posts"] for x in full["lines"] if at[x["cid"]]["doubt"] >= .5)
        return dict(full=dict(expected=full["total"]["expected"], low=full["total"]["low"], doubtful=doubt), off=out)

    def _idle(self, agent, cands):
        """Why switching an agent off changed nothing, in its own terms."""
        top = sorted(cands, key=lambda c: -c["per_post"] / c["price"])[:20]
        if agent == "auditor":
            n = sum(c["doubt"] >= DOUBT for c in cands)
            return f"It doubted {many(n, 'candidate')} here, and none of them was good enough value to be paid anyway." if n else "It found nothing seriously wrong with any candidate here."
        if agent == "trend": return "On tuning weeks, a growing topic made almost no difference to a creator's views, so it moves forecasts very little. It suggests topics instead."
        return "Here the creators with the best usual results are also those with the best forecasts."

    def _ids(self):
        if not hasattr(self, "_idcache") or self._idcache[0] != self.cache[0]:
            self._idcache = (self.cache[0], self.eng.eligible(*self.cache[1], self.d))
        return self._idcache[1]

    def dial(self):
        """The plan at every risk level, so the manager can see what caution buys and what it costs."""
        cands, out = self.cache[2], []
        for i, c in enumerate(LEVELS):
            p, _ = best_plan(cands, self.limits, c, self.caps, self.force)
            if p:
                s = simulate(p, cands)
                out.append(dict(level=i, caution=c, low=s["low"], expected=s["expected"], high=s["high"], creators=len(p), current=c == self.caution))
        return out

    def set_risk(self, level, note=lambda s: None):
        now, old = self._state(), self.result
        self.caution = LEVELS[level]
        new = self._try_build(now, note)
        self.history.append(now); new["can_undo"] = True
        return dict(plan=new, reply=self._diff(old, new, [f"risk level is now “{NAMES[level]}”"]))

    # ---- fake it: can the auditor catch tampering live? ----------------------------------------------------
    def tamper(self, cid, kind, note=lambda s: None):
        """Fakes one creator's numbers, asks the auditor, and shows what the plan does with and without it."""
        cands = self.cache[2]
        i = next((i for i, c in enumerate(cands) if c["cid"] == cid), None)
        if i is None: raise ValueError("That creator is not a candidate for this brief.")
        note("Faking the numbers")
        self.tries = getattr(self, "tries", 0) + 1
        t, said = self.eng.tamper(cid, kind, self.d, self.tries)
        note("Asking the auditor")
        new = self.eng.candidates(self.brief, self.d, terms=self.cache[1], cids=tuple(np.array([v]) for v in (cid, cands[i]["fit"], cands[i]["avoid"])), said=said)
        c = dict(new[0], doubt=t["after"], kinds=t["kinds"]) if new else dict(cands[i], doubt=t["after"], kinds=t["kinds"])
        posts = lambda plan, pool: next((k for q, k in plan if pool[q]["cid"] == cid), 0)
        w = cands[:i] + [c] + cands[i + 1:]
        o = cands[:i] + [dict(c, doubt=0.0, kinds=[0, 0, 0])] + cands[i + 1:]
        known = lambda x, y: dict(self.verdicts.get(x["cid"]) or {}) if x["cid"] != cid and x["cid"] in self.verdicts else self.eng.rule_arbiter(x, y)
        run = lambda pool: posts(self.eng.plan(self.brief, self.d, self.limits, self.caution, known, exclude=self.exclude, force={k: v for k, v in self.force.items() if k != cid}, cands=pool)["plan"], pool)
        now, on, off = posts(self.plan, cands), run(w), run(o)
        return dict(t, cid=cid, name=c["name"], kind=kind, price=c["price"], now=now, with_auditor=on, without_auditor=off, caught=t["after"] >= DOUBT, saved=max(off - on, 0) * c["price"], fooled=c["per_post"] / max(cands[i]["per_post"], 1))

    # ---- approve, replay, learn ------------------------------------------------------------------------
    def approve(self):
        assert self.result and self.result["ok"]
        self.approved = datetime.now().isoformat(timespec="seconds")
        self.seal = seal(self.result)
        (WORK / "approved").mkdir(exist_ok=True)
        (WORK / "approved" / f"{self.id}_v{self.version}.json").write_text(json.dumps(dict(self.result, approved=self.approved, seal=self.seal), indent=1, ensure_ascii=False), encoding="utf8")
        return dict(reply=f"Plan version {self.version} is approved and sealed. No money has been moved: paying creators is still up to you.", plan=None, checked="", approved=self.approved, seal=self.seal, can_replay=self.result["can_replay"])

    def run_replay(self, note=lambda s: None):
        """Open the next 28 days. Only after approval, and only if the sealed plan is unchanged."""
        if not self.approved: raise ValueError("Approve the plan first. The replay only opens for a sealed plan.")
        if seal(self.result) != self.seal: raise ValueError("The plan no longer matches its seal.")
        note("Opening the next 28 days")
        cands = self.cache[2]
        base = self.eng.candidates(self.brief, self.d, use=(), terms=self.cache[1], cids=self._ids())
        idx = {c["cid"]: i for i, c in enumerate(cands)}
        own = [(idx[base[i]["cid"]], k) for i, k in solve(base, self.limits)[0] if base[i]["cid"] in idx]
        r = replay(self.eng, self.result, cands, {"Most-followed creators": most_followed(cands, self.limits), "Same planner, no agents": own})
        careful = {cands[i]["cid"]: k for i, k in best_plan(cands, self.limits, LEVELS[-1], self.caps, self.force)[0]}
        r["seal"], r["lessons"] = self.seal, lessons(r, about, inr, careful)
        note("Writing the debrief")
        rival = r["race"][1]["total"]
        gap = "far more than" if r["total"] > 1.5 * rival else "more than" if r["total"] > rival else "less than"
        verdict = f"{lakh(r['total'])} views, against {lakh(r['expected'])} expected. That is {gap} the {lakh(rival)} from simply paying the most-followed creators, and " + ("inside our forecast range." if r["inside"] else "above our forecast range." if r["total"] > r["high"] else f"below our forecast range, which started at {lakh(r['low'])}.")
        r["verdict"], r["advice"] = verdict, None
        if not hasattr(self, "off") or self.off_version != self.version: self.without()
        at = {c["cid"]: c for c in cands}
        r["without"] = {a: sum(sum(at[c]["actual"][:k]) for c, k in p if c in at) for a, p in self.off.items()}
        r["rising"] = self.eng.rising(self.cache[1][0], self.d)
        self.replayed = r
        return r

    def _why_gone(self, cid):
        """Why a creator from the last campaign is not in this one."""
        c = next((c for c in self.cache[2] if c["cid"] == cid), None)
        if c is None:
            return self.explain(cid).split("Not considered: ")[-1].capitalize()
        if c["doubt"] >= DOUBT: return f"The auditor now sees a {pct(c['doubt'])} chance of a problem."
        return "Others now offer more for the money."

    def follow_up(self, note=lambda s: None):
        """A new session 28 days later: same brief and limits, with everything the first campaign taught."""
        if not self.replayed: raise ValueError("Replay this campaign first.")
        s = Session(self.eng, self.d + 28, self.use_llm)
        s.brief, s.limits, s.caution, s.exclude, s.force, s.before = self.brief, self.limits, self.caution, set(self.exclude), {}, self
        r = s.build(note)
        if r["ok"]:
            r["since"] = compare_plans(self.result, r, about)
            for x in r["since"]["dropped"]:
                c = next((c for c in s.cache[2] if c["cid"] == x["cid"]), None)
                x.update(why=s._why_gone(x["cid"]), now=c["per_post"] * c["publish"][0] if c else None)
        return s, r
