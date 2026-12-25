"""Reads a manager's message by exact rules, in English or Hinglish. The language model is asked only when these rules find nothing.

A judge changing one limit must get a correct plan every time, so numbers are never left to a model. When the rules are not sure,
they say so instead of guessing.
"""
import re

WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen".split())} | {
    "single": 1, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6, "che": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10}
EN = r"\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|twenty|thirty|forty|fifty"
HI = r"|ek|do|teen|chaa?r|paa?nch|chh?e|saat|aath|nau|das"
HINDI = re.compile(r"\b(kam|zyada|sirf|chahiye|kar\s*(?:do|de|o)|karo|hata\w*|nika\w*|rakh\w*|jod\w*|ko|se|ka|ki|hai|banao|aur)\b")
LEAST = r"(?:at\s*least|atleast|(?:a\s+)?minimum(?:\s+of)?|min\.?|no\s+(?:fewer|less)\s+than|not\s+(?:less|fewer)\s+than|not\s+below|kam\s+se\s+kam)"
MOST = (r"(?:at\s*most|atmost|(?:a\s+)?max(?:imum)?(?:\s+of)?\.?|no\s+more\s+than|not\s+more\s+than|never\s+more\s+than|up\s*to|only|just|no\s+greater\s+than|limit(?:ed)?(?:\s+\w+){0,4}?\s+to|cap(?:ped)?(?:\s+\w+){0,4}?\s+(?:at|to)"
        r"|restrict(?:ed)?(?:\s+\w+){0,4}?\s+to|keep(?:\s+\w+){0,4}?\s+(?:to|under|below|within)|(?:hold|held)(?:\s+\w+){0,4}?\s+to|stick\s+to|under|below|within|zyada\s+se\s+zyada|sirf|bas(?=\s+(?:\d|ek\b|do\b|teen\b|cha+r\b)))")
OVER = r"(?:more\s+than|over|above|exceed(?:s|ing)?|cross(?:es|ing)?|beyond|greater\s+than|higher\s+than|goes?\s+past|past)"
NOT = re.compile(r"\b(no|not|never|nobody|none|don'?t|cannot|can'?t|won'?t|without|doesn'?t|shouldn'?t|mustn'?t|avoid|nahi|mat)\b")
WHO = r"(?:different\s+|separate\s+|distinct\s+)?(?:creators?|influencers?|youtubers?|channels?|people|persons?|names|accounts?)"
POST = r"(?:posts?|videos?|uploads?)"
BIG = r"(?:superstar|big|bigger|large|larger|huge|mega|major|celebrity|star|famous)"
MILLION = r"(?:seven[\s-]figures?|(?:a|one|1|the)\s*(?:million|mn|m)\b|\bmillion\b|1,?000,?000|10,?00,?000|(?:10|ten)\s*lakhs?|1m\+?)(?:\s*(?:plus|\+|or\s+more))?[\s-]*(?:followers?|subscribers?|subs|mark|follower\s+mark|club)?"
UNIT = {"million": 1e6, "mn": 1e6, "lakh": 1e5, "lak": 1e5, "lac": 1e5, "l": 1e5, "crore": 1e7, "cr": 1e7, "k": 1e3, "thousand": 1e3, "hazar": 1e3, "hazaar": 1e3}
HALF = {"half": .5, "aadha": .5, "dedh": 1.5, "one and a half": 1.5, "dhai": 2.5, "two and a half": 2.5}
MONEY = rf"(₹|\brs\.?|\binr|\+)?\s*(?:(?<![\d,.])(\d[\d,]*(?:\.\d+)?)\s*(lakhs?|laks?|lacs?|crores?|cr|millions?|mn|thousand|hazaa?r|k|l)?\b|\b({'|'.join(sorted(HALF, key=len, reverse=True))}|{EN[4:]}{HI})\s+(?:a\s+)?(lakhs?|laks?|lacs?|crores?|thousand|hazaa?r)\b)"
EACH = r"(?:(?:per|from|for|to|on|with|by|to)\s+)?(?:each|every|any|anyone|anybody|one|a\s+single|the\s+same|per)\b"
ONE = r"\b(?:(?:ek|har|kisi(?:\s+bhi)?)\s+creators?|kisi\s+(?:ek\s+)?ko(?:\s+bhi)?|har\s+ek(?:\s+ko)?|any\s+one(?=\s+(?:more|over|above|of)\b)|anyone|anybody|nobody|no\s+one|(?:each|every|any|no|one|per|same|a\s+single|any\s+one|any\s+single|no\s+single|not\s+a\s+single|a|the)\s+(?:creator|influencer|channel|person|youtuber|individual|account))\b"

ASK = re.compile(r"^(why|how|what|who|whom|which|when|where|is|are|does|do\s+(?:you|we|they)|did|was|were|will|would|should|has|have|explain|compare|tell\s+me|show\s+me|kyu?n?|kyo|kya|kaun|kaise|kitn[aie])\b")
WHATIF = re.compile(r"\b(what\s+if|(?:should|shall|can|could)\s+(?:we|i)\s+(?:increase|raise|cut|reduce|lower|add|drop|remove|use|go|make|try|put|spend|limit|cap)|what\s+(?:happens|would\s+happen|changes)\s+(?:if|when)|how\s+about|what\s+about\s+(?:a|using|at|only|no)|would\s+it\s+help\s+to)\b")
POLITE = re.compile(r"^(?:(?:hi|hey|hello|ok(?:ay)?|alright|so|and|but|also|now|well|great|thanks|sorry|please|pls|kindly|actually|just|maybe|perhaps|team|sir|ma'?am)\b[\s,.!:-]*"
                    r"|(?:just\s+)?(?:a\s+)?(?:quick|small|short|final|last|one\s+(?:last|more))\s+(?:note|thing|question|check|request|one|fix|task|update|change)\b[^:,.]{0,25}[:,.-]*\s*"
                    r"|(?:is\s+it\s+(?:possible|ok(?:ay)?|fine)|would\s+it\s+be\s+(?:possible|ok(?:ay)?|fine|better))\s+(?:to|if\s+(?:we|i|you)(?:\s+could)?)\s+|is\s+there\s+(?:a|any)\s+way\s+to\s+|(?:can|could|would|will)\s+(?:you|we)\s+(?:please\s+|kindly\s+|just\s+)?|i(?:'d|\s+would)\s+like\s+(?:you\s+)?to\s+|i\s+(?:want|need)\s+(?:you\s+)?to\s+|we\s+(?:want|need|have)\s+to\s+|let'?s\s+|make\s+sure\s+(?:that\s+)?|ensure\s+(?:that\s+)?|go\s+ahead\s+and\s+)+")
OKAY = re.compile(r"\b(approv(?:e|ed|al|ing)|go\s+ahead|looks?\s+(?:good|great|fine)|lock\s+it(?:\s+in)?|ship\s+it|i\s+accept|accept\s+(?:it|this|the\s+plan)|confirm(?:ed)?|green\s*light|good\s+to\s+go|proceed|sign(?:ed|ing)?\s+off|manzoor|theek\s+hai|thik\s+hai|final\s+kar\s*do)\b")
RISKLESS = re.compile(r"\b(?:dial|scale|ease|pull)\s+(?:it\s+)?back\b[^.;]{0,20}\brisk|\b(safer|play\s+it\s+safe|more\s+(?:careful|cautious|conservative|secure)|low(?:er)?[\s-]risk|kam\s+risk|less\s+risk\w*)\b|\b(?:reduc\w+|cut\w*|lower\w*|mitigat\w+|minimi[sz]\w+|decreas\w+|dial\s+down|bring\s+down|limit)\b[^.;]{0,30}\brisk")
RISKMORE = re.compile(r"\b(bolder|be\s+bold|riskier|more\s+risk\w*|more\s+aggressive|be\s+aggressive|zyada\s+risk|take\s+(?:a\s+)?(?:bigger\s+|big\s+|more\s+)?(?:risk|chance)s?)\b|\b(?:increas\w+|rais\w+|dial\s+up|crank\s+up|push)\b[^.;]{0,30}\brisk|\b(?:stop|quit)\s+playing\s+(?:it\s+)?safe|\brisk\s+more\b|\bgo\s+big(?:ger)?\b")
UNDO = re.compile(r"\b(undo|revert|go\s+back|(?:previous|last|earlier|old)\s+(?:plan|version)|pehle\s+wala)\b")
DROP = (r"(?:remov\w+|drop\w*|delet\w+|exclud\w+|leave\s+out|tak(?:e|ing)\s+out|get\s+rid\s+of|skip|without|ditch|dump|kick\s+out|swap\s+out|lose|cut|don'?t\s+(?:use|want|pay|include|like)|do\s+not\s+(?:use|want|pay|include)"
        r"|not\s+happy\s+with|no\s+more(?!\s+than)|hata\s*(?:o|do|dijiye)?|nikaa?l\s*(?:o|do)?|mat\s+lo)")
KEEP = r"(?:add\w*|includ\w+|bring\s+(?:in|back)|put\s+(?:in|back)|must\s+have|give\s+(?:(?:the|that|their|its|all\s+the)\s+)?(?:money|budget|share|amount|rest)\s+to|keep|also\s+use|definitely\s+use|jod\s*(?:o|do)?|rakh\s*(?:o|na)?)"
BLANK = dict(kind=None, creators=[], min_creators=None, max_creators=None, max_posts_per_creator=None, max_big_creators=None, max_percent_per_creator=None, max_rupees_per_creator=None, risk="same", remove=[], include=[],
             add_topics=[], remove_topics=[], set_topics=[], add_avoid=[], remove_avoid=[], cap_creator=[], budget=None)


def num(x):
    if re.fullmatch(r"\d+(?:\.\d+)?", x): return int(x) if float(x).is_integer() and "." not in x else float(x)
    return WORDS.get(x.lower())


def amounts(text):
    """Every sum of money in the text, with where it stands. Follower counts, views and percentages are not money."""
    out = []
    for m in re.finditer(MONEY, text, re.I):
        word = (m.group(4) or "").lower()
        unit, after = re.sub(r"s$", "", (m.group(3) or m.group(5) or "").lower()), text[m.end():m.end() + 26].lower()
        if text[:m.start()].rstrip().endswith("$") or text[m.start():m.end()].strip().startswith("$") or text[max(0, m.start(2) - 1):m.start(2)] == "$" if m.group(2) else False: continue        # only rupees are understood
        if not re.search(r"\bkeep\s+(?:it|this|that|everything|the\s+(?:total|whole|budget|cost|spend\w*))\b", text[:m.start()].lower()) and re.search(r"\b(?:spent|last\s+(?:year|month|time)|saved?|save|reserve|leave|keep)\b[^.;,]{0,20}$", text[:m.start()].lower()) or re.match(r"[^.;,]{0,20}\b(?:last\s+(?:year|month|time)|in\s+reserve|unspent|aside)\b", after): continue
        if unit in ("million", "mn") and not re.search(r"₹|\brs\b|inr|rupee|budget", text.lower()): continue
        if re.match(r"\s*(?:or\s+more\s+|plus\s+|\+\s*)?(?:%|percent|followers?|subs\w*|impressions?|reach|people|students?|users?|customers?|buyers?|units?|members?|women|men|views?|creators?|influencers?|posts?|videos?|days?|weeks?|times|mark)", after):
            continue
        v = (HALF.get(word) or num(word) if word else float(m.group(2).replace(",", ""))) * UNIT.get(unit, 1)
        if v >= 1000 and (m.group(1) or unit or v >= 10_000):
            out.append((int(round(v)), m.start(), m.end()))
    return out


def names_in(text, known, strict=()):
    """Creator names the manager typed, longest first, with where they stand. Names in `strict` are ordinary words, so their capitals must match."""
    low, out, used = text.lower(), [], []
    for n in sorted(set(known), key=len, reverse=True):
        q = n.lower().rstrip(". ").strip()
        if len(q) < 3: continue
        i = low.find(q)
        while i >= 0:
            j = i + len(q)
            edge = (i == 0 or not low[i - 1].isalnum()) and (j == len(low) or not low[j].isalnum())
            if edge and (n not in strict or text[i:j] == n.rstrip(". ").strip()) and not any(a < j and i < b for a, b in used):
                out.append((n, i, j)); used.append((i, j)); break
            i = low.find(q, i + 1)
    return sorted(out, key=lambda x: x[1])


CLAUSE = r"\s*(?:[,;.!]\s|\bbut\b|\band\b|\baur\b|\bplus\b)\s*"
FILL = (r"\b(?:yes|yeah|yep|haan|ok(?:ay)?|sure|great|perfect|nice|super|awesome|alright|fine|good|cool|done|then|so|now|please|pls|thanks?|thank\s+you|team|sir|ma'?am|it|this|that|the|plan|budget\s+plan|is|as|all|for|me|us|my|our|we|i|i'm|i\s+am|am|are|let'?s|do|give|on|with"
        r"|and|to|in|you|your|can|may|just|go|kar|do|kardo|karo|de|hai|final|version|happy|from|side|a|hereby|everything|very|really|looks?|start|run|ship|current|by|at|once)\b")
NEG = r"(?:don'?t|do\s+not|never|can'?t|cannot|won'?t|shouldn'?t|must\s+not|should\s+not|no\s+need\s+to|not\s+to|rather\s+not)\s+(?:\w+\s+){0,2}$"


def approves(low):
    """True only when the whole message is an approval. "Looks good but too expensive" is not one."""
    if not OKAY.search(low) or NOT.search(low) or "?" in low or re.search(r"\b(?:before|later|after|when|if|once|first|unless|until|need|get|ask|send)\b", low): return False
    return not re.sub(r"[\s,.!;:-]+", "", re.sub(FILL, " ", OKAY.sub(" ", low)))


def mend(t):
    """"a quarter of a lakh... sorry, I mean 2.5 lakh": only the second figure counts."""
    return re.sub(r"(?:(?:more|less)\s+than\s+)?(?:₹|rs\.?\s*)?(?:an?\s+)?(?:quarter|half|third|\d[\d,.]*)\s*(?:of\s+an?\s+)?(?:lakhs?|lacs?|k|crores?|thousand|creators?|posts?)?\W+(?:(?:sorry|oops|no|wait|actually)\W+)*(?:i\s+meant?|make\s+that|i\s+mean\s+to\s+say)\s+", " ", t, flags=re.I)


def understand(text, known=(), limits=None, topics=(), strict=(), current=0, avoids=()):
    """Returns (what was asked, whether the rules are confident). Nothing the manager did not say is ever filled in."""
    t = re.sub(r"\s+", " ", text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')).strip()
    t = " " + re.sub(r"(?<!\w)['\"]([^'\"]{2,40})['\"](?!\w)", r"\1", t) + " "
    t = mend(t)
    cash = r"(?:₹|rs\.?|inr)?\s*[\d,.]+\s*(?:lakhs?|lacs?|crores?|cr|thousand|k|l)?"
    t = re.sub(rf"\bfrom\s+{cash}\s+(?=to\b)", "", t, flags=re.I)                      # "from 10 lakh to 6 lakh": only the new sum counts
    t = re.sub(rf"\bnot\s+{cash}\s*,?\s*(?:but\s+)?(?={cash}\b)", "", t, flags=re.I)
    t = re.sub(rf"{cash}\s+se\s+(?=(?:₹|rs\.?)?\s*\d[\d,.]*\s*(?:lakhs?|lacs?|k|l)?\s*(?:kar|tak|pe))", "", t, flags=re.I)
    low = t.lower()
    N = rf"({EN}{HI if HINDI.search(low) else ''})"                    # "teen creators" means teenagers in English and three in Hindi
    r = {k: (list(v) if isinstance(v, list) else v) for k, v in BLANK.items()}
    found = names_in(t, known, strict)
    r["creators"] = [n for n, _, _ in found]
    core = low.strip()
    while (m := POLITE.match(core)) and m.end(): core = core[m.end():]

    # ---- questions, undo
    how = re.match(r"how\s+(?:can|do|could|would|might|should)\s+(?:we|i|you)\b", core) and (RISKLESS.search(low) or RISKMORE.search(low))
    if (ASK.match(core) or re.search(r"\bwhy\b", low)) and not WHATIF.search(low) and not how:
        r["kind"] = "question"
        if not found:                                                 # "Why not PewDiePie?": keep the name so the answer can say it is not in the data
            w = re.search(r"\bwhy\s+(?:not|isn'?t|wasn'?t|is|was|did(?:n'?t)?\s+(?:you|we)\s+(?:pick|choose|use|include|leave\s+out|drop|reject|go\s+with))\s+(.+?)(?:\s+(?:in|on|part|not|chosen|picked|included|there|left\s+out|selected|instead|rejected)\b.*)?\s*[?.!]*\s*$", t, re.I)
            if w and len(w.group(1).split()) <= 5 and not re.match(r"(?:the|this|these|it|that|my|more|all|any|a|an|we|you|so|there)\b", w.group(1), re.I): r["creators"] = [w.group(1).strip()]
        return r, True
    if UNDO.search(low) and not NOT.search(low) and not re.search(r"\d", low) and len(re.sub(r"[\s,.!]+", "", re.sub(FILL + r"|\b(?:change|last|one|step|back|previous|old|earlier|wala|pehle)\b", " ", UNDO.sub(" ", low)))) < 3:
        r["kind"] = "undo"
        return r, True
    if approves(low):
        r["kind"] = "approve"
        return r, True
    everyone = re.search(r"\b(?:everyone|everybody|all(?:\s+(?:creators|of\s+them))?|only\s+(?:use|keep|pay))\b[^.;]*\b(?:except|but|other\s+than)\b|\bonly\s+(?:use|keep|pay)\b", low) and found

    # ---- who: "replace X with Y", "use Y instead of X", "drop X", "add Y"
    if len(found) == 2:
        (x, _, a), (y, b, _) = found
        mid, pre = low[a:b], low[:found[0][1]]
        if re.search(r"\bki\s+jag(?:a|e)h?\b", mid): r["remove"], r["include"] = [x], [y]
        elif re.search(r"\b(?:replac\w+|instead\s+of|in\s+place\s+of|tak\w+\s+the\s+place\s+of|rather\s+than|over)\b", mid): r["include"], r["remove"] = [x], [y]
        elif re.search(r"\b(?:replac\w+|swap\w*|switch\w*|chang\w+|substitut\w+|exchang\w+|instead\s+of)\b", pre) and re.search(r"\b(?:with|for|by|to|use)\b|,", mid): r["remove"], r["include"] = [x], [y]
    if not r["remove"] and not r["include"] and not everyone:
        for n, i, j in found:
            before, after = low[max(0, i - 60):i], low[j:j + 40]
            d, k = [m.end() for m in re.finditer(rf"(?:{DROP}|\breplace|\bavoid|\bremove)\b", before) if not re.search(NEG, before[:m.start()])], [m.end() for m in re.finditer(KEEP, before)]
            if re.match(r"\s*(?:ko\s+)?(?:mat|nahi)\s+(?:hata|nika)", after): continue
            if re.match(rf"\s*(?:lo|le\s+lo)\b", after) and not d: k = k or [0]
            if re.match(r"\s*(?:is\s+|are\s+)?(?:no\s+longer|should\s+(?:go|be\s+(?:removed|dropped|out))|has\s+to\s+go|out\b)|\s*(?:ko\s+)?(?:hata|nika|mat\s)", after) or d and (not k or d[-1] > k[-1]): r["remove"].append(n)
            elif k or re.match(r"\s*(?:ko\s+)?(?:jod|add|rakh|include)", after): r["include"].append(n)

    if found and not r["include"] and re.search(r"\b(?:tak(?:e|ing)|leave|kick|throw)\s+(?:them|him|her|it|this\s+one|that\s+one)\s+out\b|\b(?:remove|drop|exclude|skip)\s+(?:them|him|her|it|this\s+one|that\s+one)\b|\b(?:ise|inko|isko|usko)\s+hata", low) and not re.search(NEG, low): r["remove"] = [n for n, _, _ in found]

    # ---- creators above a million followers, taken out of the text first so its numbers are not mistaken for anything else
    rest = low
    big = re.search(rf"{MILLION}", low)
    if big and not re.search(r"follower|subscriber|\bsubs\b|\bmark\b|1m\+|audience", low) and (re.search(r"₹|\brs\b|\binr\b|rupee|budget|spend", low) or not re.search(rf"\b(?:under|below|less\s+than|{OVER}|with)\s*(?:{MILLION})", low)): big = None
    if big or re.search(rf"\b{BIG}\s+{WHO}|\bcelebrit\w*|\bmega\b", low):
        bare = low[:big.start()] + " # " + low[big.end():] if big else low
        c = re.search(rf"\b(?:{MOST}|exactly|than)?\s*(?:{N}|(single))\s+(?:of\s+(?:the|those|these)\s+)?(?:{BIG}\s+)?(?:{WHO}|celebrit\w*|mega|superstars?|#)", bare) or re.search(rf"\b(?:{MOST}|stick\s+to\s+(?:just\s+)?)\s*{N}\b", bare)
        if re.search(rf"\b(?:no|zero|without(?:\s+any)?|nobody|none|no\s+one|avoid|not?\s+(?:use\s+)?any|don'?t\s+(?:want|use)\s+any)\s+(?:{BIG}\s+)?(?:{WHO}|celebrit\w*|mega|with|above|over|#)", bare): r["max_big_creators"] = 0
        elif big and not c and (NOT.search(low[:big.start()]) or re.search(rf"\b(?:{DROP}|filter|block|ban)\b", low[:big.start()])): r["max_big_creators"] = 0
        elif big and (re.search(rf"\b(?:under|below|less\s+than|smaller\s+than|fewer\s+than|up\s+to|within)\s*$", low[:big.start()]) and not c or re.search(rf"{DROP}|\bfilter\s+out|\bcut\s+out", low[:big.start()]) and re.search(rf"{OVER}\s*$|\bwith\s*$|\bhave\s*$|\bhas\s*$", low[:big.start()])): r["max_big_creators"] = 0
        elif re.search(rf"\b{LEAST}\b|\bonly\s+{BIG}\b", bare) and not re.search(r"\bat\s*most\b", bare): pass          # there is no limit of that kind to set
        elif c: r["max_big_creators"] = 1 if c.lastindex and c.group(c.lastindex) == "single" else num(next(g for g in c.groups() if g))
        if r["max_big_creators"] is not None:            # drop only the part about big creators; the rest of the message still counts
            rest = " " + " , ".join(c for c in re.split(CLAUSE, low) if not re.search(rf"{MILLION}|\b{BIG}\s+{WHO}|\bcelebrit|\bmega\b|\bsuperstar", c)) + " "
    if re.search(r"\b(?:bade|bada|bare)\s+(?:creators?|influencers?)\b[^.;]*\b(?:mat|nahi|hata\w*|nika\w*)|\bkoi\s+bad[ae]\s+creator|\bsirf\s+(?:chhote|chote|chhota)\b", low): r["max_big_creators"], rest = 0, " "
    if re.search(rf"\b(?:only|just|use|prefer|stick\s+to)\s+(?:the\s+)?(?:small(?:er)?|micro|nano|tiny)\b", low): r["max_big_creators"], rest = 0, " "

    # ---- posts per creator
    p = (re.search(rf"\b{MOST}\s*{N}\s*{POST}", rest) or NOT.search(rest) and re.search(rf"\b{OVER}\s*{N}\s*{POST}", rest) or re.search(rf"\b{N}\s*{POST}\s*(?:{EACH}|max|maximum|at\s+most|only|limit)", rest)
         or re.search(rf"\b{POST}\s*(?:per|from|for)\s*(?:each\s+|any\s+|a\s+)?(?:creator|channel|person|influencer)\s*(?:to|at|should\s+be|is|=|:)?\s*(?:{MOST})?\s*{N}\b", rest) or re.search(rf"\b(?:single|one)\s+{POST}\s*(?:{EACH})", rest)
         or re.search(rf"\b{POST}\b[^.;]{{0,20}}?\b(?:at|to)\s+(?:a\s+|just\s+|only\s+)?(?:{N}|single)\b[^.;]{{0,20}}?\b(?:per|each|every|for\s+any)", rest))
    hp = re.search(rf"\b{N}\s+{POST}?\s*se\s+(?:zyada|jyada)\s*{POST}?\s*(?:mat|nahi)|\b{N}\s+(?:post|video)\s+se\s+(?:zyada|jyada)", rest)
    if p and (re.search(NEG, rest[:p.start()]) and re.match(r"\s*(?:just|only)", p.group(0)) or re.search(rf"{LEAST}\s*$", rest[:p.start()]) or re.match(rf"\s*{LEAST}", p.group(0))): p = None
    if hp and not p: p = re.match(r"(.*)", str(num(next(g for g in hp.groups() if g))))
    if p and len(found) == 1 and re.search(rf"\b(?:from|for|by|to|with)\s+{re.escape(found[0][0].lower().rstrip('. '))}", rest):      # a cap for one named creator
        r["cap_creator"], p = [[found[0][0], num(p.group(1)) if p.lastindex and p.group(1) else 1]], None
    often = NOT.search(rest) and re.search(r"\bmore\s+than\s+(once|twice|thrice)\b", rest)
    if often: r["max_posts_per_creator"] = dict(once=1, twice=2, thrice=3)[often.group(1)]
    if p: r["max_posts_per_creator"] = num(p.group(1)) if p.lastindex and p.group(1) else 1

    # ---- share of the budget for one creator: any percentage in a message about a creator, a cap or a share
    pct = re.search(rf"(?<![\d.])(\d+(?:\.\d+)?|{EN[4:]})\s*(?:%|percent|per\s*cent|pc\b)", rest) or re.search(rf"()\b(?:a\s+|an?\s+)?(quarter|third|half|fifth|tenth)\s+of\s+(?:the\s+|our\s+|my\s+)?(?:\w+\s+)?(?:budget|money|funds)", rest)
    by = re.search(r"\b(?:increase|raise|cut|reduce|lower|decrease|trim|slash|bump|drop|shrink|bring\s+down)\b[^.;]{0,25}\bbudget\b[^.;]{0,15}\bby\b|\bbudget\b[^.;]{0,20}\bby\b", rest)
    whole = pct and limits and not re.search(ONE, rest) and re.search(r"\b(?:spend|use|invest)\b[^.;]{0,20}$", rest[:pct.start()]) and re.match(r"[^.;]{0,8}\s*of\s+(?:the\s+|our\s+|my\s+)?(?:budget|money)", rest[pct.end():])
    turn = pct and limits and (re.match(r"\s*(?:budget\s+)?(?:kam|ghata\w*|cut|badha\w*|zyada\s+kar|hike|increase)\b", rest[pct.end():]))
    if whole: r["budget"], pct = int(limits.budget * num(pct.group(1)) / 100), None
    elif turn: r["budget"], pct = int(round(limits.budget * (1 + num(pct.group(1)) / 100 * (1 if re.match(r"\s*(?:budget\s+)?(?:badha|zyada|hike|increase)", rest[pct.end():]) else -1)))), None
    if pct and not by and (re.search(ONE, rest) or re.search(rf"\b(?:share|cap|limit|max(?:imum)?|{MOST}|{OVER}|each|per)\b", rest)):
        r["max_percent_per_creator"] = {"quarter": 25, "third": 33, "half": 50, "fifth": 20, "tenth": 10}[pct.group(2)] if pct.lastindex and pct.lastindex > 1 else num(pct.group(1))

    # ---- how many creators
    count = re.sub(ONE, " @ ", rest)                                  # "no single creator" is about one creator, not about how many
    c = (re.search(rf"\b{LEAST}\s*{N}\s*{WHO}", count) or re.search(rf"\b{N}\s*(?:or\s+more|\+|plus|minimum|at\s+least)\s*{WHO}", count) or re.search(rf"\b{N}\s*{WHO}\s*(?:minimum|min\b|at\s+least|or\s+more|chahiye)", count)
         or re.search(rf"\b(?:creators?|influencers?)\b[^.;]{{0,30}}?\b{LEAST}\s*{N}\b(?!\s*(?:%|percent|{POST}))", count) or re.search(rf"\b{LEAST}\s*(?:creators?|influencers?)\s*(?:count|number)?\s*(?:of|to|is|=|:)?\s*{N}\b", count))
    f = re.search(rf"\b(?:{MOST}|exactly|reduce\s+(?:it\s+)?to|down\s+to|cut\s+(?:it\s+)?(?:down\s+)?to)\s*{N}\s*{WHO}", count) or NOT.search(count) and re.search(rf"\b{OVER}\s*{N}\s*{WHO}", count)
    more = re.search(rf"\b{N}\s+(?:more|extra|additional|new|naye|nayi)\s+{WHO}", count)
    loose = re.search(rf"\b(?:use|want|need|pick|choose|back|have|give\s+me|get|hire|spread|split|divide|hire|go\s+with)\b[^.;]{{0,40}}?\b{N}\s*{WHO}", count)
    span = re.search(rf"\b{N}\s*(?:to|-|–|or)\s*{N}\s*{WHO}", count)
    exact = re.search(rf"\b(?:number|count|no\.?)\s+of\s+{WHO}\b[^.;]{{0,15}}?\b(?:should\s+be|to\s+be|is|=|be)\s*{N}\b", count)
    down = re.search(rf"\b(?:reduce|cut|lower|bring\s+down|drop)\b[^.;]{{0,20}}\b{WHO}\s+(?:down\s+)?to\s+{N}\b", count) or re.search(rf"\b{N}\s+se\s+(?:zyada|jyada)\s+{WHO}\s*(?:nahi|mat)|\b{N}\s+{WHO}\s+se\s+(?:zyada|jyada)", count)
    grow = re.search(rf"\b(?:increase|raise|bring\s+up)\b[^.;]{{0,20}}\b{WHO}\s+to\s+{N}\b", count) or re.search(rf"\b{N}\s+{WHO}\s+(?:rakho|lo|chahiye|rakhna)", count)
    less = re.search(rf"\b(?:remove|drop|cut)\s+{N}\s+{WHO}", count)
    if loose and re.search(NEG, count[:loose.start()]): loose = None
    first = lambda m: num(next(g for g in m.groups() if g))
    if span: r["min_creators"], r["max_creators"] = num(span.group(1)), num(span.group(2))
    elif exact: r["min_creators"] = r["max_creators"] = num(exact.group(1))
    elif down: r["max_creators"] = first(down)
    elif less and current: r["max_creators"] = max(current - num(less.group(1)), 1)
    elif re.search(rf"\b(?:fewer|less|kam)\s+{WHO}", count) and not c and current: r["max_creators"] = max(current - 2, 1)
    elif c: r["min_creators"] = num(c.group(1))
    elif grow: r["max_creators" if re.search(r"\b(?:bas|sirf|only|just)\s*$", count[:grow.start()]) else "min_creators"] = first(grow)
    elif more and current: r["min_creators"] = current + num(more.group(1))
    elif f:
        r["max_creators"] = num(f.group(1))
        if re.search(r"\bexactly\s*$", count[:f.start(1)]): r["min_creators"] = r["max_creators"]
    elif re.search(r"\bcreators?\b", count) and (just := re.search(rf"\bmake\s+it\s+(?:just\s+|only\s+)?{N}(?:\s+only)?\s*(?:$|[,.;!])", count)): r["max_creators"] = num(just.group(1))
    elif loose: r["min_creators"] = num(loose.group(1))
    elif (alone := re.search(rf"(?:^|[,;]|\band\b|\baur\b|\bplus\b|\bwith\b)\s*{N}\s*{WHO}\s*(?:please\s*)?(?:$|[,.;!]|\band\b|\baur\b)", count)) and not found: r["min_creators"] = num(alone.group(1))      # "budget 5 lakh aur 6 creators"
    elif not found and re.search(rf"\bmore\s+{WHO}|\bspread\s+(?:it|the\s+money|the\s+budget)\s+(?:out|more|wider)", count) and not re.search(r"\bmore\s+than\b", count): r["min_creators"] = "more"

    # ---- money: a sum tied to one creator is a cap, any other sum is the budget
    for v, i, j in amounts(t):
        if big and big.start() < j and i < big.end(): continue
        up = limits and (re.search(r"\+\s*(?:₹|rs\.?|inr)?\s*$", low[:i]) or t[i:j].lstrip().startswith("+") or re.search(r"\b(?:go(?:es|ing)?|went|move|push|bump)\s+(?:it\s+)?up\s+(?:with|by)?\s*$", low[:i]) or re.match(r"\s*(?:\w+\s+)?(?:hike|increase|more|extra|bump|raise|on\s+top|additional)\b|\s*(?:aur\s+)?(?:badha|jod)\w*", low[j:]) or re.search(r"\b(?:increase|raise|bump)\b\s*(?:the\s+)?(?:budget\s*|it\s*)?$", low[:i]))
        down = limits and re.match(r"\s*(?:\w+\s+)?(?:less|cut|reduction|decrease|off\b)|\s*(?:kam|ghata)\w*", low[j:]) or limits and re.search(r"\b(?:cut|reduce|trim|slash|lower|shave)\b\s*(?:the\s+)?(?:budget\s*|off\s*)?$", low[:i])
        if (up or down) and not re.search(ONE, low):
            r["budget"] = limits.budget + (v if up else -v); continue
        here = re.split(CLAUSE, low[max(0, i - 60):i])[-1]
        each = re.search(ONE, here) or re.match(rf"\s*(?:(?:on|to|for|in|with|at)\s+)?(?:{ONE}|(?:per|for\s+each|for\s+any|to\s+any|on\s+any|each)\b)", low[j:j + 45])
        if found and not each and not re.search(r"\bbudget\b|\btotal\b|\bin\s+all\b|\boverall\b|\bspend\s+(?:more|over)", low) and any(n.lower().rstrip(". ") in here for n, _, _ in found) or found and not each and not re.search(r"\bbudget\b|\btotal\b|\bin\s+all\b|\boverall\b", low): continue                                  # money for one named creator cannot be set
        here = re.split(CLAUSE, low[max(0, i - 60):i])[-1]                                            # "nobody over a million, and budget 9 lakh": two separate wishes
        if re.search(ONE, here) or re.match(rf"\s*(?:(?:on|to|for|in|with|at)\s+)?(?:{ONE}|(?:per|for\s+each|for\s+any|to\s+any|on\s+any|each)\b)", low[j:j + 45]):
            r["max_rupees_per_creator"] = v
        elif limits and re.search(r"\b(?:by|another|extra|add)\s*(?:exactly|about|around|roughly)?\s*$", low[:i]):
            down = re.search(r"\b(cut\w*|reduc\w+|lower\w*|decreas\w+|down|drop\w*|shrink\w*|trim\w*|slash\w*|less|fall\w*|minus|kam)\b", low[:i])
            r["budget"] = limits.budget + (-v if down else v)
        elif r["budget"] is None:
            r["budget"] = v
    part = limits and by and re.search(r"\bby\s+(?:a\s+|an\s+)?(quarter|third|half|fifth|tenth)\b", low)
    if part:
        r["budget"], r["max_percent_per_creator"] = int(limits.budget * (1 + {"quarter": .25, "third": 1 / 3, "half": .5, "fifth": .2, "tenth": .1}[part.group(1)] * (1 if re.search(r"\b(increase|raise|bump)\b", low) else -1))), None
    if limits and r["budget"] is None:
        b = by and pct or re.search(rf"\b{N}\s*(?:%|percent)\s*(?:more|less|extra|off|cut)", low)
        if b:
            up = re.search(r"\b(increase|raise|more|extra|up|bump)\b", low)
            r["budget"], r["max_percent_per_creator"] = int(limits.budget * (1 + num(b.group(1)) / 100 * (1 if up else -1))), None
        elif re.search(r"\bdouble\b[^.;]{0,15}\bbudget|\bbudget\b[^.;]{0,15}\bdouble|\btwice\s+the\s+budget|\bdugna\b", low): r["budget"] = limits.budget * 2
        elif re.search(r"\b(?:halve|half)\b(?!\s+of)[^.;]{0,15}\bbudget|\bbudget\b[^.;]{0,20}\b(?:half|aadha)|\b(?:cut|reduce)\s+(?:it|the\s+budget)\s+(?:by\s+|in\s+)?half\b", low): r["budget"] = limits.budget // 2

    # ---- risk
    if re.search(r"(?:\b(?:don'?t|do\s+not|no|not|avoid|never|less|low)\b[^.;]{0,25}\brisk)|\brisk\w*\s+(?:mat|nahi|kam)\b|\bzyada\s+risk\s+(?:mat|nahi)", low) and not re.search(r"\bno\s+need\b|don'?t\s+mind", low): r["risk"] = "safer"
    elif re.search(r"\b(?:no\s+need|don'?t|stop)\b[^.;]{0,12}\bplay(?:ing)?\s+it\s+safe", low): r["risk"] = "bolder"
    elif found and r["remove"] and not re.search(r"\b(?:plan|overall|everything|risk\s+level)\b", low): pass          # "too risky, take them out" is about that creator
    elif RISKLESS.search(low): r["risk"] = "safer"
    elif RISKMORE.search(low): r["risk"] = "bolder"

    # ---- topics and things to avoid
    lead = r"^(?:(?:the|some|more|any|all|also|on|absolutely|explicit|touch\w*\s+on|talk\w*\s+about|mention\w*(?:\s+of)?|references?\s+to|anything\s+(?:related\s+to|about|on|with)|content\s+(?:about|on)|related\s+to|about)\s+)+"
    tail = r"(?:\s+(?:too|as\s+well|also|please|pls|content|creators?|channels?|videos?|topics?|issues?|references?|angles?|themes?|posts?|now|entirely|completely|altogether|at\s+all|thanks|here|today))+$"
    clean = lambda x: re.sub(tail, "", re.sub(lead, "", x.strip(" .!,?"))).strip(" .!,?")
    split = lambda x: [y for y in (clean(z) for z in re.split(r",|\band\b|\bor\b|&", x)) if 2 < len(y) <= 40 and len(y.split()) <= 4 and not re.search(r"\d", y)]
    named = lambda a, b: any(i < b and a < j for _, i, j in found)
    # things to stop avoiding, read before "avoid" itself
    back = (r"\b(?:remove|drop|delete|take|clear)\s+([a-z][a-z ,&'-]*?)\s+(?:from|off|out\s+of)\s+(?:the\s+|my\s+|our\s+)?avoid(?:\s+list|\s+tags?)?\b", r"\b(?:stop|quit|(?:no\s+longer|don'?t|do\s+not|no)\s+(?:need\s+to\s+)?)\s*avoid(?:ing)?\s+([a-z][a-z ,&'-]*?)(?=\s*(?:[.;!,]|\band\b|\bbut\b|any\s*more|now\b|$))", r"\ballow\s+([a-z][a-z &'-]*?)(?=\s*(?:again|now|[.;!,]|\band\b|$))")
    for q in back:
        for m in list(re.finditer(q, low)):
            hit = [a for a in avoids if any(x and (x in a.lower() or a.lower() in x) for x in split(m.group(1)))]
            if q is back[2] and not hit: continue                     # "allow three posts" is not about something avoided
            r["remove_avoid"] += hit or split(m.group(1)); low = low.replace(m.group(0), " , ")
    if r["max_big_creators"] is not None: low = low.replace("filter out", "")            # that was about creators, not topics
    shun = (r"\b(?:avoid(?:s|ing)?|stay(?:s|ing)?\s+away\s+from|steer\s+clear\s+of|keep\s+away\s+from|nothing\s+(?:about|on|with|related\s+to)|no\s+(?:content\s+(?:about|on)|mentions?\s+of|references?\s+to)|free\s+(?:of|from)|clean\s+of|filter\s+out"
            r"|(?:doesn'?t|don'?t|does\s+not|do\s+not|not|never)\s+(?:include|mention|contain|touch|cover|show)|exclud(?:e|es|ing)\s+(?:all|any)|(?:without|no)\s+any)\s+([a-z][a-z ,&'-]+)")
    vague = re.compile(r"\b(?:risk\w*|small|big|large|creators?|influencers?|value|money|quality|price|women|men|aged?|people|everyone|everybody|first|second|third|last|top|one|ones|everything|performance|results?|views?)\b")
    for m in re.finditer(shun, low):
        if not named(m.start(1), m.end(1)): r["add_avoid"] += split(re.split(r"\b(?:because|since|so|but|in|for|from|when|before|we|that|which)\b", m.group(1))[0])
    for m in re.finditer(r"\b([a-z]{3,}(?:\s+(?!wal)[a-z]{3,})?)\s+(?:wal[aei]|walon|waale)\s+(?:creators?\s+|channels?\s+)?(?:ko\s+)?(?:mat|nahi|hata\w*)\b", low):
        if not named(m.start(1), m.end(1)): r["add_avoid"] += split(m.group(1))
    for m in re.finditer(r"\b(?:add|include|cover|target)\s+(?:the\s+)?([a-z][a-z &'-]+?)\s+(?:as\s+(?:an?\s+|another\s+)?(?:\w+\s+)?topics?|to\s+(?:the\s+|our\s+)?(?:\w+\s+){0,2}topics?|topics?)\b", low):
        if not named(m.start(1), m.end(1)): r["add_topics"] += split(m.group(1))
    for m in re.finditer(r"\b(?:add|also\s+(?:cover|target))\s+(?:the\s+|a\s+)?topics?\s+(?:of\s+|called\s+)?([a-z][a-z ,&'-]+)", low): r["add_topics"] += split(m.group(1))
    if not re.search(r"\brisk|\bsafety\b", low):
        for m in [] if re.search(r"(?:don'?t|not|never)\s+(?:\w+\s+)?(?:focus|concentrate)", low) else re.finditer(r"\b(?:focus|concentrate)(?:\s+(?:only|just|more))?\s+on\s+([a-z][a-z ,&'-]+)", low): r["set_topics"] += split(re.sub(r"\s+(?:only|instead)\b.*", "", m.group(1)))
    for x in topics:
        m = re.search(rf"(?:{DROP}|\bno)\s+(?:the\s+)?(?:topics?\s+(?:of\s+)?)?{re.escape(x.lower())}\b", low)
        if m and not re.search(NEG, low[:m.start()]): r["remove_topics"].append(x)
    plain = re.fullmatch(r"\s*(?:also\s+)?(?:add|include)\s+([a-z][a-z -]{2,24}?)\s*(?:too|also|please|as\s+well)?[.!]?\s*", core)
    name = plain and re.search(re.escape(plain.group(1)), t, re.I)
    if plain and not found and name and re.search(r"[a-z][A-Z]|^[A-Z]\w*\s+[A-Z]", name.group(0)): r["include"].append(name.group(0)); plain = None      # "add PewDiePie" is a person, not a topic
    if plain and not found and not r["add_topics"] and not re.search(r"\b(?:more|creators?|posts?|budget|money|limit|risk|people|names?)\b", core): r["add_topics"] = split(plain.group(1))
    if not plain and not r["include"]:                                # "add baking and drop vegetables": each part on its own, in small letters, so not a creator's name
        for part in re.split(CLAUSE, t.strip()):
            m = re.fullmatch(r"(?:also\s+)?(?:add|include)\s+([a-z][a-z -]{2,24}?)\s*(?:too|also|please|as\s+well)?", part.strip())
            if m and not re.search(r"\b(?:more|creators?|posts?|budget|money|limit|risk|people|names?|topics?)\b", part) and not any(n.lower() in part.lower() for n, _, _ in found): r["add_topics"] += split(m.group(1))
    for k in ("add_avoid", "set_topics", "add_topics"): r[k] = [x for x in r[k] if not vague.search(x)]
    r["add_topics"] = [x for x in dict.fromkeys(r["add_topics"]) if x not in r["remove_topics"]]
    r["add_avoid"] = [x for x in dict.fromkeys(re.sub(r"^(?:also\s+)?avoid\s+", "", x) for x in r["add_avoid"]) if x not in ("list", "avoid")]

    if any(r[k] not in (None, [], "same") for k in r if k not in ("kind", "creators")):
        r["kind"] = "change"
    elif low.strip().endswith("?") and not re.search(r"^(?:can|could|would|will)\s+(?:you|we)\b", low.strip()) and not re.search(r"\b(?:can|could)\s+you\b", low):
        r["kind"] = "question"
    return r, r["kind"] is not None


def _budget(text):
    from .llm import rupees
    return rupees(text)


def brief_by_rules(text, seeds, topics):
    """A plain reading of a brief for when the language model is not available: known topics that appear in the manager's own words."""
    from .llm import PEOPLE
    low, topics = text.lower(), [t for t in topics if not PEOPLE.fullmatch(t)]          # "kids" are an audience, not a topic
    cut = re.search(r"\b(?:avoid|nothing|stay\s+away|no\s+(?!more)[a-z]+|don'?t|without)\b", low)
    want, ban = (low[:cut.start()], low[cut.start():]) if cut else (low, "")
    got = []
    for k in sorted(set(seeds) | set(topics), key=len, reverse=True):
        m = re.search(rf"\b{re.escape(k)}s?\b", want)
        if m and not any(k in g for g, _ in got): got.append((k, m.start()))
    where = re.search(r"\b(?:through|topics?|interested\s+in|channels?|creators?\s+(?:in|who)|about|via)\b", want)
    later = [g for g in got if where and g[1] > where.start() - 40 and g[1] > len(want) * .3]          # topics are named after the product, not inside its name
    got = later or got
    ban = re.split(r"[.;]", ban)[0]                                  # the next sentence is about something else
    avoid = [re.sub(r"^(?:any|all|the)\s+|\s+(?:please|content|channels?|videos?)$", "", x.strip()) for x in re.split(r",|\bor\b|\band\b|[.;]", re.sub(r"^\s*(?:avoid(?:ing)?|nothing|stay\s+away\s+from|no|don'?t\s+(?:use|include|show)|without)\s+", "", ban))]
    brand = re.split(r"[.;:,\n]|\b(?:goal|for|through|reach|aimed|we\s+want)\b", re.sub(r"^\s*(?:we(?:'re|\s+are)\s+)?(?:launching|promoting|selling|a\s+campaign\s+for)?\s*(?:an?|our|the)?\s*", "", text.strip(), flags=re.I), maxsplit=1, flags=re.I)[0].strip()
    return dict(brand=brand[:60], goal="", audience="", topics=[g for g, _ in sorted(got, key=lambda x: x[1])][:5], avoid=[a for a in avoid if 2 < len(a) <= 40 and not re.search(r"\d|budget", a)][:4], budget=_budget(text))


def not_applied(text, got, **kw):
    """Parts of a longer message that led to nothing, so the manager can be told instead of assuming they were done."""
    parts = [p.strip() for p in re.split(CLAUSE, mend(" " + text).strip()) if p.strip()]
    if len(parts) < 2: return []
    out, filled = [], {k for k, v in got.items() if v not in (None, [], "same") and k not in ("kind", "creators")}
    for p in parts:
        said = str(got).lower()
        if len(p.split()) < 2 or re.search(r"\bthank|\bcheers\b", p.lower()) or any(len(w) > 3 and w in said for w in re.findall(r"[a-z]+", p.lower())) or re.fullmatch(rf"(?:{FILL}|[\s,.!])+", p.lower()) or re.match(r"(?:because|since|as|so|these|they|this|that|it|i|we|my|our|the\s+client)\b", p.lower()): continue
        if got.get("max_creators") and re.match(r"make\s+it\b", p.lower()): continue
        if got.get("remove") and re.search(r"\b(?:them|him|her|it|this|that|someone|somebody)\b", p.lower()) and re.search(rf"\b{DROP}|\bout\b|\bfor\s+some", p.lower()): continue
        r, _ = understand(p, **kw)
        own = {k for k, v in r.items() if v not in (None, [], "same") and k not in ("kind", "creators")}
        if not own & filled and not (r["kind"] in ("approve", "question")): out.append(p)
    return out


LIMITS = ("min_creators", "max_creators", "max_posts_per_creator", "max_big_creators", "max_percent_per_creator", "max_rupees_per_creator")
ABOUT = re.compile(rf"\b{WHO}\b|\bany\s*one\b|\bof\s+them\b|\b{POST}\b|celebrit|influencer|follower|subscriber|\bbudget\b|\beach\b")


def brief_limits(text):
    """Limits written inside a brief, read sentence by sentence. Returns (a change to apply, the brief without sums meant for one creator)."""
    out, keep = {k: (list(v) if isinstance(v, list) else v) for k, v in BLANK.items()}, []
    for s in re.split(r"[;\n]|(?<=[a-z%)\d])[.!](?:\s|$)|,(?!\d)", text):
        r = understand(s)[0] if ABOUT.search(s.lower()) else BLANK
        for k in LIMITS:
            if out[k] is None and isinstance(r[k], (int, float)): out[k] = r[k]
        if r["max_rupees_per_creator"] is None: keep.append(s)
    return out, ". ".join(keep)


def bad_sum(text):
    """A budget nobody can mean: negative, zero, or a bare small number. Returns what to tell the manager, or None."""
    low = text.lower()
    if re.search(r"(?:^|[\s:=])[-\u2212\u2013]\s?(?:₹|rs\.?|inr)?\s?\d[\d,.]*\s*(?:lakhs?|lacs?|crores?|cr|k|l)\b|\bbudget\b[^.;\d]{0,12}[-\u2212\u2013]\s?(?:₹|rs\.?)?\s?\d", low):
        return "A budget cannot be negative. Tell me the full amount, such as “budget 8 lakh”, or say “cut the budget by 3 lakh”."
    m = re.search(r"\bbudget\s*(?:is|of|to|at|=|:)?\s*(?:₹|rs\.?|inr)?\s*(\d{1,4})\s*(?:rupees?|rs)?\s*(?:$|[.;!?](?!\d)|,(?!\d)|\band\b)", low)
    if m and int(m.group(1)) == 0: return "A budget of zero cannot buy a post. The cheapest post costs ₹5,000."
    if m: return f"₹{m.group(1)} cannot buy a post. Did you mean “budget {m.group(1)} lakh”?" if int(m.group(1)) <= 100 else f"₹{m.group(1)} cannot buy a post. The cheapest one costs ₹5,000."


FEW = re.compile(rf"\b(?:under|below|less\s+than|fewer\s+than|up\s*to|at\s*most|max(?:imum)?|not\s+(?:over|above|more\s+than)|no\s+(?:more|bigger)\s+than)\s*(\d[\d,.]*)\s*(lakhs?|lacs?|k|thousand|crores?|millions?|mn|l)?\s*(?:followers?|subs\w*)|(\d[\d,.]*)\s*(lakhs?|lacs?|k|thousand|l)?\s*(?:followers?|subs\w*)\s+se\s+(?:kam|neeche|niche)", re.I)


def follower_limit(text):
    """The most followers a creator may have, if the manager named a figure other than ten lakh (which has its own limit)."""
    m = FEW.search(text)
    if not m: return None, text
    v = int(float((m.group(1) or m.group(3)).replace(",", "").rstrip(".")) * UNIT.get(re.sub(r"s$", "", (m.group(2) or m.group(4) or "").lower()), 1))
    return (v, text[:m.start()] + " " + text[m.end():]) if v >= 10_000 and v != 1_000_000 else (None, text)


GUIDES = r"(?:reviewers?|creators?|channels?|influencers?|vloggers?|youtubers?|voices|people|pages)"
LEAD = r"^(?:(?:we|i|would|love|prefer|looking|please|also|mainly|mostly|want|need|use|only|just|some|good|honest|real|through|with|from|for|by|via|the|of|to|please|and|or|indian|small|big|top|best|famous|popular|local|different|more|any|other|new|like|our|are|is|find|get|reach|on|in|a)\b\s*)+"


def named_topics(text):
    """Topics the manager spelled out by naming the kind of channel: "tech and automobile reviewers"."""
    out = []
    for s in re.split(r"[.;!?\n]", text.lower()):
        for m in re.finditer(rf"((?:[a-z]+(?:\s+[a-z]+){{0,3}}?)(?:\s*(?:,|\band\b|&|\bor\b)\s*(?:[a-z]+(?:\s+[a-z]+){{0,2}}?))*)\s+{GUIDES}\b", s):
            if re.search(r"\b(?:no|not|avoid\w*|without|don'?t|nothing|exclud\w+|than|least|most)\b", s[:m.end()]): continue
            out += [re.sub(LEAD, "", x.strip()) for x in re.split(r",|\band\b|&|\bor\b", m.group(1))]
    return [x for x in dict.fromkeys(re.sub(r"\s+(?:vlogs?|videos?|content)$", "", re.sub(LEAD, "", " ".join(x.split()[-2:]))) for x in out) if 2 < len(x) <= 30]


PRICED = re.compile(r"(?:pric\w+|cost\w*|mrp|worth|sell\w*|retail\w*|at|under|below|for|our|an?|the|new|only|just)\s*(?:(?:at|for|of|is|only|just|around|about|under|below)\s+)*(?:₹|rs\.?|inr)?\s*$", re.I)
ASIDE = re.compile(rf"\b(?:keep|leave|save|hold|set)\s+(?:back\s+)?(?:about|around|roughly)?\s*(?:₹|rs\.?)?\s*(\d[\d,.]*)\s*(lakhs?|lacs?|k|thousand|crores?)?\s*(?:rupees\s+)?(?:aside|back|in\s+reserve|as\s+a?\s*reserve|in\s+hand|unspent|for\s+(?:later|emergenc\w+))", re.I)


def brief_budget(text):
    """The campaign budget named in a brief. The price of the product is not a budget: "a budget earbud at Rs 1,999"."""
    low, left = text.lower(), []
    for v, i, j in amounts(ASIDE.sub(" ", text)):
        low = ASIDE.sub(" ", text).lower(); before, after = low[max(0, i - 40):i], low[j:j + 25]
        if re.search(r"\b(?:budget|spend|invest)\s*(?:is|of|to|at|=|:|about|around|up\s*to|total|not\s+more\s+than|no\s+more\s+than|max\w*|will\s+be|\s)*\s*(?:₹|rs\.?|inr)?\s*$", before) or not low[i:j].rstrip().endswith(",") and re.match(r"\s*(?:rupees\s+)?(?:total|budget|in\s+total|in\s+all|to\s+spend)\b", after) or re.search(r"\btotal\s*(?:is|of|:)?\s*(?:₹|rs\.?)?\s*$", before): return v, []
        if v < 5_000 or v < 100_000 and PRICED.search(before): continue
        left.append(v)
    return (left[0], left[1:]) if left else (None, [])


def set_aside(text):
    m = ASIDE.search(text)
    return int(float(m.group(1).replace(",", "").rstrip(".")) * UNIT.get(re.sub(r"s$", "", (m.group(2) or "").lower()), 1)) if m else 0
