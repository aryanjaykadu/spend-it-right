"""Answers that are looked up or worked out, never written by a language model.

Everyday questions (who is cheapest, what did we really get, compare these two) are computed from the plan and the replay.
For anything else the model only chooses which recorded facts answer the question, and those are printed word for word.
"""
import re
import numpy as np
from . import llm
from .config import *

FROM_PLAN, FROM_REPLAY = "worked out from the plan's own figures", "worked out from the real results in the Time Machine"
TOP = r"(most\s+expensive|costliest|priciest|dearest|cheapest|least\s+expensive|biggest|largest|most\s+followed|most\s+famous|smallest|least\s+followed|riskiest|most\s+risky|safest|least\s+risky|best\s+value|worst\s+value|most\s+views|least\s+views|fewest\s+views|sabse\s+(?:mehenga|mehnga|sasta|bada|chhota))"
MONTHS = r"january|february|march|april|may|june|july|august|september|october|november|december"


class Answers:
    """Mixed into Session, which holds the plan (result), the candidates (cache) and the replay (replayed)."""

    # ---- helpers
    def _row(self, cid): return next((c for c in self.cache[2] if c["cid"] == cid), None)

    def _posts28(self, cid):
        st = self.eng.store; s = st.span(cid); return int(np.searchsorted(st.day[s], self.d) - np.searchsorted(st.day[s], self.d - 28))

    def _extreme(self, word):
        """The creator in the plan a word such as "cheapest" points to, with the figure that proves it."""
        from .service import about, inr, pct
        L, w = self.result["lines"], re.sub(r"\s+", " ", word.lower())
        per = lambda x: x["expected"] / x["cost"] * 1000
        gap = lambda x: x["low"] / max(x["expected"], 1)
        if re.search(r"expens|cost|pric|dear|meh", w) and "least" not in w: k, hi, say = (lambda x: (x["price"], x["cost"])), True, lambda x: f"₹{inr(x['price'])} per post, ₹{inr(x['cost'])} in all"
        elif re.search(r"cheap|least expens|sasta", w): k, hi, say = (lambda x: (x["price"], x["cost"])), False, lambda x: f"₹{inr(x['price'])} per post, ₹{inr(x['cost'])} in all"
        elif re.search(r"big|larg|most follow|famous|bada", w): k, hi, say = (lambda x: x["followers"]), True, lambda x: f"{inr(x['followers'])} followers"
        elif re.search(r"small|least follow|chhota", w): k, hi, say = (lambda x: x["followers"]), False, lambda x: f"{inr(x['followers'])} followers"
        elif re.search(r"risk", w) and "least" not in w: k, hi, say = gap, False, lambda x: f"a bad case of about {about(x['low'])} views against {about(x['expected'])} expected"
        elif re.search(r"safe|least risk", w): k, hi, say = gap, True, lambda x: f"a bad case of about {about(x['low'])} views against {about(x['expected'])} expected"
        elif "value" in w: k, hi, say = per, "best" in w, lambda x: f"about {about(per(x))} expected views per ₹1,000"
        else: k, hi, say = (lambda x: x["expected"]), "most" in w, lambda x: f"about {about(x['expected'])} views expected"
        x = (max if hi else min)(L, key=k)
        same = [y["name"] for y in L if y is not x and k(y) == k(x)]
        return x, say(x), same

    def _full_names(self, text, everyday=()):
        """"Kullcraven" becomes "Kullcraven Bushcraft" and "the most expensive one" becomes that creator's name, when only one creator can be meant."""
        L = self.result["lines"]
        if L and (m := re.search(rf"\b(?:the\s+|our\s+)?{TOP}(?:\s+(?:one|creator|influencer|person|channel|wala|wale))?\b", text, re.I)) and re.search(r"\b(?:remove|drop|swap|replace|take\s+out|leave\s+out|without|kick|ditch|hata\w*|nika\w*)\b", text, re.I):
            text = re.sub(r"\bswap\s+out\b|\breplace\b", "remove", text[:m.start()], flags=re.I) + self._extreme(m.group(1))[0]["name"] + text[m.end():]
        T, first = self.eng.text, {}
        for n in {c["name"] for c in self.cache[2]}:
            w = n.split()
            if len(w) > 1 and len(w[0]) >= 5: first.setdefault(w[0], []).append(n)
        for w, ns in first.items():
            if len(ns) == 1 and w not in everyday and not (w.lower() in T.vocab and T.creators_using[T.vocab[w.lower()]] >= 60) and ns[0].lower() not in text.lower():
                text = re.sub(rf"\b{re.escape(w)}\b", lambda _: ns[0], text, flags=re.I)
        return text

    def _words(self, topics):
        """Concrete words for topics the written list does not cover. The rarest word of a phrase always counts, so "home baking" finds bakers however the brief is worded."""
        T, out = self.eng.text, llm.keywords(topics, self.meter) if topics and self.use_llm else {}
        for t in topics:
            w = [x for y in re.findall(r"[a-z]{3,}", t.lower()) for x in (y, y.rstrip("s")) if x in T.vocab]
            if " " in t and w: out[t] = list(dict.fromkeys([min(w, key=lambda x: T.creators_using[T.vocab[x]])] + list(out.get(t, []))))
        return out

    # ---- questions with one right answer
    def direct(self, message):
        from .service import about, an, inr, lakh, many, pct
        low, R = " ".join(message.lower().split()), self.result
        say = lambda reply, figs=(), src=FROM_PLAN: dict(reply=reply, figures=list(figs), plan=None, checked=src)
        if not R or not R["ok"]: return None
        t, L = R["total"], R["lines"]
        asks = bool(re.search(r"\?|^(?:who|whom|which|what|how|did|do|does|is|are|was|were|will|can|tell|show|why|kaun|kitn\w*|kya)\b", low))
        if re.search(rf"\b(?:start|launch|begin|shift|move|change|postpone|delay|prepone)\w*\b[^.?]*\b(?:date|week|month|{MONTHS})\b", low) and not re.search(r"budget|creator|topic", low):
            from .service import iso
            return say("The start date is part of the brief. Choose New brief and pick another date there; this plan stays as it is.", [], "")
        if asks and re.search(r"\b(?:indians?|country|countries|nationalit\w+|citizens?|where\s+(?:are|is|do)\s+(?:they|these|the\s+creators|he|she)|based\s+in|from\s+india|gender|male|female|how\s+old|age\s+of|religio\w+)\b", low):
            return say("Our data does not say where creators or their viewers live, or their age or gender, so I cannot tell you. Please check their channels before you pay.", [], "")
        if self.replayed and (got := self._after(low)): return got
        if asks and re.search(r"\b(?:per|each|a)\s+view\b|\bcpv\b|cost\s+per\s+(?:thousand|1,?000)", low):
            return say(f"About ₹{t['cost'] / max(t['expected'], 1):.2f} per expected view, or ₹{inr(t['cost'] / max(t['expected'], 1) * 1000)} for every 1,000 views.", [f"{x['name']}: ₹{x['cost'] / max(x['expected'], 1):.2f} per expected view" for x in sorted(L, key=lambda x: x["cost"] / max(x["expected"], 1))])
        two = self._named(message)
        if asks and len(two) == 2 and all(self._row(c) for c in two): return self._compare(*two)
        if asks and not two and (m := re.search(TOP, low)):
            x, proof, same = self._extreme(m.group(1))
            return say(f"In this plan: {x['name']}, with {proof}." + (f" The same goes for {' and '.join(same[:3])}." if same else ""))
        if asks and not two and re.search(r"\b(?:fak\w+|cheat\w*|bots?|bought\s+views|suspicious|dishonest|genuine)\b", low):
            c = sorted((c for c in self.cache[2] if c["doubt"] >= .25), key=lambda c: -c["doubt"])[:5]; inn = {x["cid"] for x in L}
            return say("The auditor doubts the view numbers of these candidates. A doubt is not proof." if c else "The auditor has no serious doubt about any candidate. That is not proof that every number is genuine.", [f"{x['name']}: {pct(x['doubt'])} chance of a problem. " + ("In the plan." if x["cid"] in inn else "Not in the plan.") for x in c], "taken from the auditor's record")
        if (m := re.search(r"\b(?:what\s+(?:if|happens?\s+(?:if|when))|suppose)\b.*?\b(one|two|three|four|1|2|3|4|someone|some|they|a\s+creator)\b.*?\b(?:don'?t|doesn'?t|do\s+not|does\s+not|never|fail\w*|forget\w*|miss\w*|not)\b.*?\b(?:post|publish|upload|deliver|show\s+up)", low)):
            k = min({"one": 1, "1": 1, "two": 2, "2": 2, "three": 3, "3": 3, "four": 4, "4": 4}.get(m.group(1), 1), len(L)); top = sorted(L, key=lambda x: -x["expected"])[:k]; lost = sum(x["expected"] for x in top)
            return say(f"The forecast already allows for some posts not appearing. In the worst case, where the {'top creator' if k == 1 else f'{k} top creators'} posted nothing, you would expect about {about(t['expected'] - lost)} views instead of {about(t['expected'])}. Pay only when a post goes live.", [f"{x['name']}: about {about(x['expected'])} of the expected views, ₹{inr(x['cost'])}" for x in top])
        return None

    def _named(self, message):
        from .understand import names_in
        text = self._full_names(message)
        return [self.find(n) for n, _, _ in names_in(text, [c["name"] for c in self.cache[2]])][:2]

    def _compare(self, a, b):
        from .service import about, inr
        P, out = {x["cid"]: x for x in self.result["lines"]}, []
        for c in (self._row(a), self._row(b)):
            one = c["per_post"] * c["publish"][0]
            out.append((c, one / c["price"] * 1000, self._value(c, 1) / c["price"] * 1000, f"{c['name']}: ₹{inr(c['price'])} per post, about {about(one)} views expected from one post, {about(one / c['price'] * 1000)} views per ₹1,000. " + (f"In the plan with {P[c['cid']]['posts']} post{'s' * (P[c['cid']]['posts'] > 1)}." if c["cid"] in P else "Not in the plan.")))
        x, y = sorted(out, key=lambda o: -o[1])
        both = all(o[0]["cid"] in P for o in out)
        s = f"{x[0]['name']} gives more expected views for each rupee." if x[1] > 1.02 * y[1] else "They give about the same number of expected views for each rupee."
        if both: s += " Both are in the plan: once the best value is bought up to the limits, the remaining money goes to the next best."
        elif y[0]["cid"] in P and x[0]["cid"] not in P: s += f" {self._why_out(x[0]['cid'])}"
        return dict(reply=s, figures=[o[3] for o in out], plan=None, checked=FROM_PLAN)

    def _why_out(self, cid):
        r = next((x for x in self.result["rejected"] if x["cid"] == cid), None)
        return f"{self.eng.store.C[cid]['name']} was left out for this reason: {r['why']}" if r else self._facts_about(cid)[-1]

    def _after(self, low):
        """Questions about what really happened, once the replay has been opened."""
        from .service import about, inr, lakh, many
        r = self.replayed
        if not re.search(r"\b(?:actual\w*|really|got|get|gave|earned?|happen\w*|results?|perform\w*|did|worked?|worst|best|target|reach\w*|missed|flop\w*|fail\w*|learn\w*|lessons?|next\s+time|disappoint\w*|surpris\w*|success\w*|how\s+(?:was|did)|gone|went)\b", low) or re.search(r"\bwhy\s+(?:did\s+you|not)\b|\bwill\b|\bwould\b|\bif\b|chance", low): return None
        say = lambda s, f=(): dict(reply=s, figures=list(f), plan=None, checked=FROM_REPLAY)
        line = lambda x: f"{x['name']}: {about(x['got'])} views, {about(x['expected'])} expected. {x['verdict'].capitalize()}."
        named = [x for x in r["lines"] if x["name"].lower().rstrip(". ") in low]
        if named: return say(" ".join(line(x) for x in named))
        rank = sorted(r["lines"], key=lambda x: x["got"] / max(x["expected"], 1))
        if re.search(r"worst|flop|fail|disappoint|least|under-?perform", low): return say("Furthest below their forecast: " + line(rank[0]), [line(x) for x in rank[1:3]])
        if re.search(r"\bbest\b|surpris|star|top|most", low): return say("Furthest above their forecast: " + line(rank[-1]), [line(x) for x in rank[-3:-1][::-1]])
        if re.search(r"learn|lesson|next\s+time|differently", low): return say("These are the lessons from this campaign.", [f"{x['kind']}: {x['text']}" for x in r["lessons"]])
        if re.search(r"miss|never|appear|not\s+post", low): return say(f"{many(r['missing'], 'paid post')} never appeared, worth ₹{inr(r['wasted'])}." if r["missing"] else "Every paid post appeared.")
        yes = "Yes. " if r["total"] >= r["expected"] else "Not quite. " if r["inside"] else "No. "
        return say((yes if re.search(r"\b(?:target|hit|reach\w*|success\w*|work(?:ed)?)\b", low) else "") + r["verdict"], [f"{x['label']}: {about(x['total'])} views" for x in r["race"]])

    # ---- everything else: the model points at facts
    def _facts_about(self, cid): return [x for x in re.split(r"(?<=[.!?”])\s+(?=[A-Z“])", self.explain(cid)) if x]

    def from_facts(self, message, named):
        from .service import CAVEAT
        R, src = self.result, "every sentence is taken from the plan's own record"
        if named:
            F = [(c, f) for c in named for f in self._facts_about(c)]
            main = [f for _, f in F if re.match(r"Main reason|Not considered", f)]
            idx = llm.pick(message, [f for _, f in F], self.meter) if self.use_llm else None
            why = re.search(r"\bwhy\b|\bkyu?n?\b|\bkyon\b|reason", message, re.I)
            head = main if why or not idx else [F[i][1] for i in idx]
            head = head or [F[0][1]]
            who = " and ".join(self.eng.store.C[c]["name"] for c in named)
            return dict(reply=(f"{who}: " if len(named) == 1 else "") + " ".join(re.sub(r"^Main reason (chosen|left out): (\w)", lambda m: ("Chosen because " if m.group(1) == "chosen" else "Left out. ") + (m.group(2) if m.group(1) == "chosen" else m.group(2).upper()), x) for x in head), figures=[f for _, f in F if f not in head], plan=None, checked=src)
        F = self.facts().split("\n")
        if not R["ok"]: return dict(reply=F[0], figures=[], plan=None, checked=src)
        F = F[:3] + ["Creators in the plan: " + ", ".join(x["name"] for x in R["lines"]) + "."] + F[4:6] + [f"Left out: {x['name']}. {x['why']}" for x in R["rejected"][:4]] + [f"What would change the plan: {x}" for x in R["would_change"][:4]] + [x for x in F[8:]]
        idx = llm.pick(message, F, self.meter) if self.use_llm else None
        if idx == []: return dict(reply="The plan's data does not answer that. You can ask about a creator, the money, the risk, the topics or what would change the plan.", figures=[], plan=None, checked="")
        if idx is None: return dict(reply="Here is what the plan data says.", figures=self._relevant(message), plan=None, checked=src)
        return dict(reply=F[idx[0]], figures=[F[i] for i in idx[1:2]], plan=None, checked=src)
