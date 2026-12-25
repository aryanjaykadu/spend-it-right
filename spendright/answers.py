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
            text = re.sub(r"\bswap(?:\s+out)?\b|\breplace\b", "remove", text[:m.start()], flags=re.I) + self._extreme(m.group(1))[0]["name"] + text[m.end():]
        if L and not re.search(r"\b(?:topic|week|limit)s?\b", text, re.I):          # "the second one", "the top two": the order on screen
            place = dict(first=0, top=0, pehla=0, second=1, doosra=1, third=2, teesra=2, fourth=3, fifth=4, last=len(L) - 1)
            text = re.sub(r"\b(?:the\s+)?(?:top|first)\s+(two|2|three|3)\b(?!\s+(?:post|video))", lambda m: " and ".join(x["name"] for x in L[:3 if m.group(1) in ("three", "3") else 2]), text, flags=re.I)
            text = re.sub(rf"\b(?:the\s+)?({'|'.join(place)})\s+(?:one|creator|person|wal[ae])\b", lambda m: L[min(place[m.group(1).lower()], len(L) - 1)]["name"], text, flags=re.I)
        T, first = self.eng.text, {}
        for n in {c["name"] for c in self.cache[2]}:                 # names cut short in the data end in dots; their first two words are enough when only one creator starts so
            w = " ".join(n.rstrip(". ").split()[:2])
            if n.endswith("...") and len(w) >= 8 and n.lower().rstrip(". ") not in text.lower() and sum(c["name"].lower().startswith(w.lower()) for c in self.cache[2]) == 1: text = re.sub(rf"\b{re.escape(w)}\b(?:\s+(?!and|or|over|with)\w+){{0,1}}", lambda _: n, text, count=1, flags=re.I)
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
        n = {"two": 2, "three": 3, "four": 4, "five": 5, "ten": 10}
        if (m := re.search(r"\b(?:top|best|biggest)\s+(\d+|two|three|four|five|ten)\b", low)) and not re.search(r"\b(?:compar\w+|remove|drop|swap|replace|keep|add|only|limit|budget)\b", low):
            k = min(n.get(m.group(1)) or int(m.group(1)), len(L)); by = (lambda x: x["followers"]) if "follow" in low else (lambda x: x["expected"])
            return say(f"The top {k} in this plan by {'followers' if 'follow' in low else 'expected views'}:", [f"{x['name']}: about {about(x['expected'])} views expected, {inr(x['followers'])} followers, ₹{inr(x['cost'])}" for x in sorted(L, key=by, reverse=True)[:k]])
        message = self._full_names(message); low = " ".join(message.lower().split())
        if re.search(r"^(?:can|could|may|am)\s+i\s+(?:still\s+|able\s+to\s+)?(?:change|edit|adjust|modify)\b", low) and not re.search(r"\d", low):
            return say("Yes. Say it in your own words, such as “budget 8 lakh”, “at most 2 posts each” or “leave out " + L[0]["name"] + "”. The plan is rebuilt at once, and Undo takes it back.", [], "")
        if re.search(r"\b(?:explain|describe|samjha\w*)\b.*\b(?:plan|this|it)\b|\bin\s+(?:simple|plain|easy)\s+(?:words|terms|language)|new\s+to\s+marketing|\bin\s+short\b|\bsummar", low) and not self._named(message):
            return say(f"You pay {many(t['creators'], 'creator')} ₹{inr(t['cost'])} to make {many(t['posts'], 'video')} for your campaign “{self.brief.brand}” in the four weeks from the start date. They were picked because their usual viewers watch {' and '.join(self.brief.topics[:3])}, and because they give many views for the money, not because they are famous. Together the videos should get about {about(t['expected'])} views. It could be as low as {about(t['low'])} or as high as {about(t['high'])}, because nobody can know in advance which video takes off.")
        if re.search(r"\bwhat\b.*\b(?:changed|difference|different)\b.*\b(?:last|previous|before|versions?|earlier|old)\b|\bcompare\b.*\b(?:last|previous|earlier)\s+(?:plan|version)", low):
            if not self.earlier or not self.earlier["ok"]: return say("This is the first plan, so there is nothing to compare it with yet.", [], "")
            return say(self._diff(self.earlier, R, ["this is how it compares"]).replace("Done: this is how it compares. ", "").replace("I made that change (this is how it compares), but the best plan is still the same", "Nothing changed in the plan itself"))
        if re.search(r"\b(?:pay\w*|hir\w+|pick\w*|choos\w+|buy\w*|using|tak\w+|go\w*\s+(?:with|for))\b[^.?]{0,25}\b(?:big\w*|famous|popular|most[\s-]followed|largest|top)\s+(?:names?|creators?|channels?|people|influencers?|ones|stars?)|\bsimply\s+pay\w*", low) and re.search(r"compar|better|worse|than|versus|\bvs\b|against|instead|why\s+not|what\s+if", low):
            if self.replayed: return say("On the real weeks:", [f"{x['label']}: {about(x['total'])} views" for x in self.replayed["race"]], FROM_REPLAY)
            return say(next((x for x in R["notes"] if x.startswith("Warning")), None) or f"In simulations this plan beats paying the most-followed creators {pct(R['beats_obvious'])} of the time.", self._record()[:1])
        asks = bool(re.search(r"\?|^(?:who|whom|which|what|how|did|do|does|is|are|was|were|will|can|tell|show|why|kaun|kitn\w*|kya)\b", low))
        if re.search(rf"\b(?:start|launch|begin|shift|move|change|postpone|delay|prepone)\w*\b[^.?]*\b(?:date|week|month|{MONTHS})\b", low) and not re.search(r"budget|creator|topic", low):
            from .service import iso
            return say("The start date is part of the brief. Choose New brief and pick another date there; this plan stays as it is.", [], "")
        if asks and re.search(r"\b(?:indians?|country|countries|nationalit\w+|citizens?|where\s+(?:are|is|do)\s+(?:they|these|the\s+creators|he|she)|based\s+in|from\s+india|gender|male|female|how\s+old|age\s+of|religio\w+|which\s+cit(?:y|ies)|what\s+cit(?:y|ies)|viewers?\s+(?:from|live|based)|audience\s+(?:from|live|based|location)|which\s+languages?|speak)\b", low):
            return say("Our data does not say where creators or their viewers live, or their age, gender or language, so I cannot tell you. Please check their channels before you pay.", [], "")
        if asks and re.search(r"\b(?:sales|sold|sell|selling|orders?|revenue|profit|roi|return\s+on|conversions?|customers|purchases?|bik\w*)\b", low):
            return say("The data has views, not sales, so I cannot say what this sells or earns." + (f" What we do know: {self.replayed['verdict']}" if self.replayed else f" What the plan expects is about {about(t['expected'])} views for ₹{inr(t['cost'])}."), [], FROM_REPLAY if self.replayed else FROM_PLAN)
        if not low.startswith("why") and (m := re.search(r"\bis\s+(.{3,40}?)\s+(?:in|part\s+of|on)\s+(?:your|the|this|our)\s+(?:data\w*|list|system|plan)\b", low)):
            c = self.find(m.group(1)); inn = c in {x["cid"] for x in L}
            return say(f"{self.eng.store.C[c]['name']} is in our data and {'is' if inn else 'is not'} in this plan." if c is not None else f"No, {message[re.search(re.escape(m.group(1)), message, re.I).start():][:len(m.group(1))]} is not in our data.", [] if c is None or inn else self._facts_about(c)[1:2])
        if self.replayed and (got := self._after(low)): return got
        if asks and re.search(r"\b(?:per|each|a)\s+view\b|\bcpv\b|cost\s+per\s+(?:thousand|1,?000)", low):
            return say(f"About ₹{t['cost'] / max(t['expected'], 1):.2f} per expected view, or ₹{inr(t['cost'] / max(t['expected'], 1) * 1000)} for every 1,000 views.", [f"{x['name']}: ₹{x['cost'] / max(x['expected'], 1):.2f} per expected view" for x in sorted(L, key=lambda x: x["cost"] / max(x["expected"], 1))])
        two = self._named(message)
        if (asks or "compare" in low) and len(two) == 2: return self._compare(*two)
        if re.search(r"^compare\b", low): return say("I can compare two creators by name, or “the top two”." + (f" I found only {self.eng.store.C[two[0]]['name']} in that message; the other name is not among the creators for this brief." if two else ""), self._facts_about(two[0]) if two else [])
        if asks and not two and re.search(r"\b(?:pay\w*|paid|gets?|getting|costs?|money)\b.*\bmost\b|\bmost\s+money\b", low) and not re.search(r"most[\s-]followed", low):
            x = max(L, key=lambda x: x["cost"]); return say(f"{x['name']} gets the most: ₹{inr(x['cost'])} for {many(x['posts'], 'post')}. " + " ".join(f for f in self._facts_about(x["cid"]) if f.startswith("Main reason")).replace("Main reason chosen: they", "They were chosen because they"), [f"{y['name']}: ₹{inr(y['cost'])}" for y in sorted(L, key=lambda y: -y["cost"])[1:4]])
        if asks and not two and "not" not in low and "why" not in low and (m := re.search(TOP, low)):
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
        return [self.find(n) for n, _, _ in names_in(text, [c["name"] for c in self.cache[2]] + ([r["name"] for c, r in self.eng.store.C.items() if c in self._seen()] if re.search(r"\bcompare\b", message, re.I) else []))][:2]

    def _seen(self): return set(self.eng.people.tolist())

    def _compare(self, a, b):
        from .service import about, inr
        P, out = {x["cid"]: x for x in self.result["lines"]}, []
        if not self._row(a) or not self._row(b):
            names = [self.eng.store.C[c]["name"] for c in (a, b)]
            return dict(reply=f"I cannot compare them fairly, because {' and '.join(n for n, c in zip(names, (a, b)) if not self._row(c))} did not qualify for this brief.", figures=[f if f.startswith(n) else f"{n}: {f}" for n, c in zip(names, (a, b)) for f in self._facts_about(c)[:2]], plan=None, checked=FROM_PLAN)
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
        if not re.search(r"\b(?:actual\w*|really|got|get|gave|earned?|happen\w*|results?|perform\w*|did|worked?|worst|best|target|reach\w*|missed|flop\w*|fail\w*|learn\w*|lessons?|next\s+time|disappoint\w*|surpris\w*|success\w*|how\s+(?:was|did)|gone|went|worth|vasool|hire|again|would\s+have|let\s+us\s+down|predict\w*|forecasts?|accura\w*|wrong|differently|any\s+good)\b", low) or not re.search(r"\bwould\s+have\b|differently|next\s+time|let\s+us\s+down", low) and re.search(r"\bwhy\s+(?:did\s+you|not)\b|\bwill\b|\bwould\b|\bif\b|chance", low): return None
        say = lambda s, f=(): dict(reply=s, figures=list(f), plan=None, checked=FROM_REPLAY)
        line = lambda x: f"{x['name']}: {about(x['got'])} views, {about(x['expected'])} expected. {x['verdict'].capitalize()}."
        if re.search(r"most[\s-]followed|simply|without\s+(?:you|the\s+agents)|other\s+plan", low): return say("The other two plans, on the same real weeks:", [f"{x['label']}: {about(x['total'])} views" for x in r["race"]])
        if re.search(r"\bhire\b|\buse\s+again\b|pay\s+again|never\s+again|phir\s+se", low):
            good, bad = [x for x in r["lines"] if x["got"] >= x["expected"]], [x for x in r["lines"] if x["got"] < x["low"] or x["missing"]]
            return say(("Worth using again: " + ", ".join(x["name"] for x in good) + ". " if good else "Nobody beat their forecast. ") + ("Be careful with: " + ", ".join(x["name"] for x in bad) + "." if bad else "Nobody fell below their low estimate.") + " One campaign is little evidence, so this is a hint, not a verdict.", [line(x) for x in good[:3] + bad[:3]])
        if re.search(r"\bworth\b|vasool|value\s+for\s+money", low):
            cost = sum(x["cost"] for x in r["lines"]); return say(f"{r['verdict']} You paid ₹{inr(cost)}, about ₹{cost / max(r['total'], 1):.2f} per real view. Whether that is worth it depends on your sales, which our data does not have.")
        named = [x for x in r["lines"] if x["name"].lower().rstrip(". ") in low]
        if named: return say(" ".join(line(x) for x in named))
        rank = sorted(r["lines"], key=lambda x: x["got"] / max(x["expected"], 1))
        if re.search(r"predict|forecast|accura|estimate", low):
            return say(f"The total was {lakh(r['total'])}, against a forecast of {lakh(r['expected'])} with a range from {lakh(r['low'])} to {lakh(r['high'])}, so it landed {'inside' if r['inside'] else 'outside'} the range. {r['creators_inside']} of {many(len(r['lines']), 'creator')} landed inside their own range; about 8 in 10 is the aim.", [line(x) for x in rank[:1] + rank[-1:]])
        if re.search(r"worst|let\s+us\s+down|flop|fail|disappoint|least|under-?perform", low): return say("Furthest below their forecast: " + line(rank[0]), [line(x) for x in rank[1:3]])
        if re.search(r"\bbest\b|surpris|star|top|most", low): return say("Furthest above their forecast: " + line(rank[-1]), [line(x) for x in rank[-3:-1][::-1]])
        if re.search(r"learn|lesson|next\s+time|differently|\bwrong\b", low): return say((r["verdict"] + " " if re.search(r"target|hit|wrong", low) else "") + "These are the lessons from this campaign.", [f"{x['kind']}: {x['text']}" for x in r["lessons"]])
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
        facts = [f for pattern, make in self._shelves(F) if re.search(pattern, message, re.I) for f in make()]
        facts = list(dict.fromkeys(facts))
        if not facts: return dict(reply="I cannot answer that from the plan's data. You could ask “Why this creator?”, “What are the limits?” or “How sure is this?”", figures=[], plan=None, checked="")
        idx = (llm.pick(message, facts, self.meter) if self.use_llm and len(facts) > 2 else None) or [0, 1]
        best = [facts[i] for i in idx[:2] if i < len(facts)]
        return dict(reply=best[0], figures=best[1:], plan=None, checked=src)

    def _shelves(self, F):
        """Which recorded facts can answer which kind of question. A question that fits none gets an honest "I cannot answer that"."""
        from .service import about, inr, pct
        R, t = self.result, self.result["total"]
        lose = [n for n in R["notes"] if n.startswith("Warning")]
        return [
            (r"trust|believe|reliab|sure|certain|guarante|confiden|accura|proof|prove|safe\b|bharosa", lambda: lose + self._record() + ["No plan is guaranteed. Past posts suggest what may work; they do not prove what will."]),
            (r"why\s+should|better\s+than|worse|beat|most[\s-]followed|simulat", lambda: lose or [f"In simulations this plan beats paying the most-followed creators {pct(R['beats_obvious'])} of the time."]),
            (r"limit|rule|allow|restrict", lambda: [F[2]]),
            (r"left\s+out|reject|not\s+(?:chosen|picked|included)|miss|other\s+creators|why\s+(?:did\s+you\s+)?not|more\s+famous", lambda: ["Follower count is not a reason to pick someone: it only sets the price. Creators are chosen for the views they are expected to earn for the money."] + [f"Left out: {x['name']}. {x['why']}" for x in R["rejected"][:4]]),
            (r"what\s+would|change\s+(?:the|this|your)|replace|switch|different", lambda: [f"What would change the plan: {x}" for x in R["would_change"][:4]]),
            (r"trend|topic|going\s+to\s+grow|will\s+grow|popular\s+now", lambda: [f"This plan covers {', '.join(self.brief.topics)}.", "Topics expected to grow in the next four weeks: " + ", ".join(x["topic"] for x in R["rising"][:5]) + "."]),
            (r"risk|worst\s+case|bad\s+case|downside|lose|fail", lambda: [f"In a bad case, one time in ten, the plan earns less than about {about(t['low'])} views, against {about(t['expected'])} expected.", (lambda x: f"The least certain creator is {x[0]['name']}, with {x[1]}.")(self._extreme("riskiest"))]),
            (r"how\b.*\b(?:chos|choos|work|decid|pick|select|calculat)|method|formula|based\s+on", lambda: [F[4]]),
            (r"\b(?:who|which|list|names?|creators?|kaun)\b.*\b(?:plan|chosen|in\s+it|all|list|paid|pay)\b", lambda: ["Creators in the plan: " + ", ".join(x["name"] for x in R["lines"]) + "."]),
            (r"plan|total|expect|summar|views|good|worth|reach|result|spen[dt]|money|left\s+over|unspent|budget|cost|vasool", lambda: lose + F[:2]),
        ]

    def _record(self):
        """How this system did on past campaigns, from the same file as the Record page."""
        import json
        from .service import pct
        f = REPORTS / "dev_campaigns.json"
        if not f.exists(): return []
        r = json.loads(f.read_text(encoding="utf8"))["rehearsal"]
        return [f"On {r['campaigns']} past campaigns replayed with real results, plans made this way beat paying the most-followed creators {pct(r['most']['wins'])} of the time.", f"The total landed inside the plan's range {pct(r['inside'])} of the time, against an aim of 80%, so treat the range as a guide."]
