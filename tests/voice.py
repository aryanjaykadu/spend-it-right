"""The voice assistant in a real browser with a stand-in recogniser and synthesiser; needs no server and no microphone. Run: python tests/voice.py"""
import itertools, random, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT)]
from playwright.sync_api import sync_playwright
from spendright.config import Limits
from spendright.understand import FILL, approves, not_applied, understand

NAMES = ["GamerBoy", "Mumbo Jumbo", "Living Big In A Tiny...", "MediaTek", "LeUltimateFails", "SANspotter", "Soup", "Ward", "Vipin Yadav", "TJack Survival", "Bushradical", "GizmoSlip", "5-Minute Tech"]
TOPICS = ["skincare", "beauty", "outdoor life"]

# What the recogniser wrote -> what must be understood. None: nothing may change.
SPOKEN = [
    ("Budget 8 lakhs", dict(budget=800000)), ("set the budget to eight lakh rupees", dict(budget=800000)), ("budget Rs. 8,00,000", dict(budget=800000)), ("make it 10,00,000", dict(budget=1000000)), ("make the budget nine lakh ninety-six thousand rupees", dict(budget=996000)),
    ("budget twelve lakhs", dict(budget=1200000)), ("budget twenty five lakh", dict(budget=2500000)), ("budget one crore", dict(budget=10000000)), ("Budget 1.5 crores", dict(budget=15000000)), ("budget seven and a half lakh", dict(budget=750000)), ("budget seven point five lakh", dict(budget=750000)),
    ("budget 8 lacks", dict(budget=800000)), ("budget to lakh", dict(budget=200000)), ("um budget budget six lakh please", dict(budget=600000)), ("Cut the budget by one lakh fifty thousand", dict(budget=850000)), ("increase the budget by two lakh", dict(budget=1200000)), ("reduce the budget by twenty five percent", dict(budget=750000)),
    ("at least six creators", dict(min_creators=6)), ("at most two posts per creator", dict(max_posts_per_creator=2)), ("at most one lakh fifty thousand rupees per creator", dict(max_rupees_per_creator=150000)), ("no more than ninety thousand rupees per creator", dict(max_rupees_per_creator=90000)), ("budget 10 lakh 50 thousand per creator", dict(budget=1000000, max_rupees_per_creator=50000)),
    ("nobody with more than a million followers", dict(max_big_creators=0)), ("play it safe", dict(risk="safer")), ("avoid politics", dict(add_avoid=["politics"])), ("add camping as a topic", dict(add_topics=["camping"])), ("undo that", dict(kind="undo")), ("budget five lakh and six creators", dict(budget=500000, min_creators=6)),
    ("remove gamer boy", dict(remove=["GamerBoy"])), ("drop mambo jumbo", dict(remove=["Mumbo Jumbo"])), ("replace media tech with sans potter", dict(remove=["MediaTek"], include=["SANspotter"])), ("Why not gamer boy?", dict(kind="question", creators=["GamerBoy"])),
    ("budget aath lakh kar do", dict(budget=800000)), ("budget saadhe saat lakh kar do", dict(budget=750000)), ("budget dhai lakh kar do", dict(budget=250000)), ("kam se kam 6 creators chahiye", dict(min_creators=6)), ("gamer boy ko hata do", dict(remove=["GamerBoy"])), ("ek creator ko do lakh se zyada mat do", dict(max_rupees_per_creator=200000)), ("risk kam karo", dict(risk="safer")),
    ("बजट आठ लाख कर दो", dict(budget=800000)), ("बजट 8 लाख कर दो", dict(budget=800000)), ("बजट ₹८,००,००० कर दो", dict(budget=800000)), ("बजट दो लाख कर दो", dict(budget=200000)), ("बजट साढ़े सात लाख रुपये कर दो", dict(budget=750000)), ("बजट डेढ़ करोड़ करो", dict(budget=15000000)), ("बजट नौ लाख पचास हज़ार करो", dict(budget=950000)),
    ("बजट 2 लाख बढ़ा दो", dict(budget=1200000)), ("बजट 2 लाख कम करो", dict(budget=800000)), ("बजट 20 प्रतिशत कम करो", dict(budget=800000)), ("कम से कम छह क्रिएटर्स चाहिए", dict(min_creators=6)), ("एक क्रिएटर को दो लाख से ज़्यादा मत दो", dict(max_rupees_per_creator=200000)), ("रिस्क कम करो", dict(risk="safer")), ("बड़े क्रिएटर्स मत लो", dict(max_big_creators=0)),
    ("गेमर बॉय को हटा दो", dict(remove=["GamerBoy"])), ("मीडियाटेक को हटाओ", dict(remove=["MediaTek"])), ("विपिन यादव को हटा दो", dict(remove=["Vipin Yadav"])), ("ज़्यादा से ज़्यादा 2 पोस्ट पर क्रिएटर", dict(max_posts_per_creator=2)), ("बजट दोगुना कर दो", dict(budget=2000000)),
    ("बजट एक लाख बाईस हज़ार कर दो", None), ("half the budget", dict(budget=500000)), ("Which creator is the riskiest?", dict(kind="question")), ("why two posts?", dict(kind="question")), ("What happens if we have fifteen lakh?", dict(budget=1500000)),
]
FIX = [("remove mumbo jumbo", "remove Mumbo Jumbo", []), ("why mambo jumbo", "why Mumbo Jumbo", ["Mumbo Jumbo"]), ("tell me about ultimate fails", "tell me about LeUltimateFails", ["LeUltimateFails"]), ("drop bush radicle", "drop Bushradical", ["Bushradical"]), ("remove word", "remove Ward", ["Ward"]), ("why not gizmo's lip", "why not GizmoSlip", ["GizmoSlip"]),
       ("Why living big in a tiny?", "Why Living Big In A Tiny?", []), ("is vipin yadav's price fair", "is Vipin Yadav's price fair", []), ("remove tee jack survival", "remove TJack Survival", ["TJack Survival"]), ("add five minute tech", "add 5-Minute Tech", []), ("remove mumbo jumbo and media tech", "remove Mumbo Jumbo and MediaTek", ["MediaTek"])]
KEEP = ["add soap as a topic", "add soup as a topic", "avoid gaming", "give me a word about the plan", "I want fewer creators", "remove beauty", "why is the budget so high", "what is the total reward", "add survival as a topic", "play it safe", "add outdoor life", "remove pewdiepie", "use media creators", "the boy in the video", "explain the group forecast", "no more than two posts each", "approve"]
APPROVE = ["approve", "looks good approve it", "OK go ahead", "yes, approve the plan", "theek hai final kar do", "lock it in please", "approve the current plan", "अप्रूव कर दो", "मंजूर है", "confirm", "three creators, sorry I mean approve it"]
DENY = ["don't approve this", "should I approve this?", "looks good but too expensive", "budget 8 lakh", "please confirm the posting dates", "before I approve explain the risk", "why did you approve ward", "looks good, remove Ward"]
SAID = [("₹9,96,000", "nine lakh ninety-six thousand rupees"), ("17,20,000 views", "seventeen lakh twenty thousand views"), ("₹40,000 a post", "forty thousand rupees a post"), ("low 5,48,000–79,20,000", "low five lakh forty-eight thousand to seventy-nine lakh twenty thousand"), ("18-30", "18 to 30"), ("35%", "35 percent"), ("12.5%", "twelve point five percent"), ("1.27 times", "one point two seven times"),
        ("₹8 lakh", "eight lakh rupees"), ("9.9 lakh views", "nine point nine lakh views"), ("₹1", "one rupee"), ("₹1 crore", "one crore rupees"), ("₹1,00,00,000", "one crore rupees"), ("from 2019-06-10", "from 10 June 2019"), ("“skincare” 🎉 & *beauty*", "skincare and beauty"), ("under 1% in 28 days", "under 1 percent in 28 days"), ("₹1,000, allowing", "one thousand rupees, allowing"), ("in 2019.", "in 2019.")]
LONG = "Done: budget is now ₹8,00,000. The new plan spends ₹7,96,000 on 9 creators and expects about 14,20,000 views (low 9,10,000, high 21,00,000). The previous plan expected about 17,20,000. Added: Aa, Bb, Cc, Dd, Ee, Ff, Gg."

STUB = """window.recs = []; window.said = []; window.cancels = 0; window.asked = 0;
window.SpeechRecognition = window.webkitSpeechRecognition = class { constructor() { recs.push(this); this.on = 0; } start() { this.on = 1; } stop() { this.stopped = 1; setTimeout(() => this.end(), 5); } abort() { this.aborted = 1; this.end(); }
 end() { if (this.on) { this.on = 0; this.onend?.({}); } } hear(t, last) { const r = [{transcript: t}]; r.isFinal = !!last; this.onresult({results: [r]}); } fail(e) { this.onerror({error: e}); this.end(); } };
window.SpeechSynthesisUtterance = class { constructor(t) { this.text = t; } };
window.VOICES = [{name: 'Microsoft Zira', lang: 'en-US', localService: true}, {name: 'Microsoft Hemant', lang: 'hi-IN', localService: true}, {name: 'Microsoft Heera', lang: 'en-IN', localService: true}, {name: 'Microsoft Neerja Online (Natural)', lang: 'en-IN', localService: false}];
window.slow = 30; window.mute = false; { let q = null, late = performance.now() + (window.lateBy || 0);
Object.defineProperty(window, 'speechSynthesis', {configurable: true, value: {getVoices: () => performance.now() < late ? [] : VOICES, resume() {}, cancel() { cancels++; const u = q; q = null; if (u) setTimeout(() => u.onerror?.({error: 'interrupted'})); }, speak(u) { said.push(u); if (mute) return; q = u; setTimeout(() => u.onstart?.()); setTimeout(() => { if (q === u) { q = null; u.onend?.(); } }, slow); }}}); }"""
HOOK = """window.got = []; window.log = []; window.errs = []; window.seen = []; Voice.on({names: () => %s, words: () => %s, text: (t, x) => { got.push([t, x]); return window.answer?.(t); }, approve: t => log.push(['approve', t]), consent: () => log.push(['consent']), state: (s, w) => log.push([s, w]), interim: t => seen.push(t), error: (m, k) => errs.push([k, m]), level: v => window.lv = v}); Voice.button(document.getElementById('mic'));"""


def main():
    import json
    bad = []
    def ok(name, x, note=""): print(("ok   " if x else "FAIL ") + name + ("" if x else f"   {note}"), flush=True); x or bad.append(name)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge")

        def page(stub=STUB, consent=True, **kw):
            g = b.new_context(**kw).new_page(); g.errors = []; g.on("pageerror", lambda e: g.errors.append(str(e))); g.route("http://voice.test/", lambda r: r.fulfill(content_type="text/html", body="<button id=mic>m</button><input id=box><button id=other>o</button><button id=arg data-voice>d</button><p id=p>text</p>"))
            g.goto("http://voice.test/"); g.evaluate(stub); g.add_script_tag(path=str(ROOT / "web/voice.js")); g.evaluate(HOOK % (json.dumps(NAMES), json.dumps(TOPICS)))
            if consent: g.evaluate("Voice.allow(true)")
            return g
        g = page(); ev = g.evaluate; clear = lambda: ev("Voice.cancel(); Voice.hush(); recs.length = said.length = got.length = log.length = errs.length = seen.length = 0; cancels = 0; slow = 30; mute = false; window.answer = null")
        state = lambda: ev("Voice.state"); until = lambda js, ms=4000: g.wait_for_function(js, timeout=ms)
        fixed = lambda t: ev("t => Voice.repair(Voice.normalise(t))", t)

        print("-- what was said, and what the chat rules make of it")
        kw = dict(known=NAMES, limits=Limits(), topics=TOPICS, current=9)
        ok("the phrase from the brief is exact", fixed("बजट आठ लाख कर दो")["text"] == "budget 8 lakh kar do", fixed("बजट आठ लाख कर दो"))
        for q, want in SPOKEN:
            t = fixed(q)["text"]; r, _ = understand(t, **kw); r = {k: v for k, v in r.items() if v not in (None, [], "same")}
            have = {k: r.get(k) for k in want or {}}; extra = {k for k in r if k not in ("kind", "creators") and k not in (want or {})}
            ok(f"{q}  ->  {t}", have == (want or {}) and not extra, r)
        print("-- names")
        for q, want, names in FIX: r = fixed(q); ok(f"{q}  ->  {want}", r["text"] == want and [f["name"] for f in r["fixes"]] == names, r)
        for q in KEEP: r = fixed(q); ok(f"left alone: {q}", not r["fixes"] and not any(n in r["text"] and n not in q for n in NAMES), r)
        r = ev("Voice.repair('remove gamer toy', ['GamerBoy', 'GamerJoy'])"); ok("two names equally close: neither is chosen", not r["fixes"] and r["text"] == "remove gamer toy", r)
        r = ev("Voice.repair('remove mambo jumbo', [])"); ok("no names on screen: nothing changes", r["text"] == "remove mambo jumbo")
        ok("empty and odd input is harmless", ev("[Voice.normalise(''), Voice.normalise(null), Voice.normalise('constructor lakh __proto__'), Voice.speakable(null), Voice.brief('')].length") == 5)

        print("-- text made speakable")
        for q, want in SAID: r = ev("t => Voice.speakable(t)", q); ok(f"{q}  ->  {want}", r == want, r)
        r = ev("t => Voice.brief(t)", LONG); ok("two sentences, then the rest is on screen", r.endswith("21,00,000). The rest is on screen."), r)
        r = ev("t => Voice.brief(t)", "Added: Aa, Bb, Cc, Dd, Ee, Ff, Gg."); ok("a long list is cut", r == "Added: Aa, Bb, Cc. The rest is on screen.", r)
        ok("a short answer is read whole", ev("Voice.brief('Nothing has changed.')") == "Nothing has changed." and "Tiny... is in. Good." in ev("Voice.brief('Living Big In A Tiny... is in. Good.')"))

        print("-- approving")
        for q in APPROVE: ok(f"to the dialog: {q}", ev("t => Voice.approves(Voice.normalise(t))", q))
        for q in DENY: ok(f"not an approval: {q}", not ev("t => Voice.approves(Voice.normalise(t))", q))
        random.seed(1); words = "yes ok please now the plan is all for me we i let's do with and to in you go kar final version happy from side a hereby everything very really start run ship current by at once".split(); acts = ["approve", "approved", "go ahead", "looks good", "lock it in", "ship it", "accept it", "accept the plan", "confirmed", "green light", "good to go", "proceed", "signed off", "manzoor", "thik hai", "theek hai", "final kar do", "approval", "i accept"]
        many = [" ".join(random.sample(words, random.randint(0, 4)) + [random.choice(acts)] + random.sample(words, random.randint(0, 4))) for _ in range(4000)]; many = [t for t in many if approves(t)]
        missed = [t for t, x in zip(many, ev("l => l.map(t => Voice.approves(t))", many)) if not x]; ok(f"everything the server would take as an approval goes to the dialog ({len(many)} phrases)", len(many) > 1000 and not missed, missed[:5])
        clear(); ev("Voice.start()"); ev("recs[0].hear('looks good approve it', true)"); ev("recs[0].end()"); ok("a spoken approval opens the hook and sends nothing", ev("log.some(x => x[0] === 'approve')") and ev("got.length") == 0 and state() == "idle")

        print("-- listening")
        clear(); ev("Voice.start()"); ok("listening", state() == "listening" and ev("recs[0].lang") == "en-IN" and ev("recs[0].interimResults")); ev("recs[0].hear('budget eight')"); ev("recs[0].hear('budget eight lakh')"); ok("words show while speaking", ev("seen") == ["budget eight", "budget eight lakh"])
        ev("window.answer = () => new Promise(f => window.reply = f); 0"); until("got.length === 1", 3500); ok("silence ends it, and the text arrives once, repaired", ev("got[0][0]") == "budget 8 lakh" and ev("got[0][1].heard") == "budget eight lakh" and state() == "thinking", ev("got")); ev("reply()"); until("Voice.state === 'idle'"); ok("then idle", True)
        clear(); ev("Voice.set({lang: 'hi-IN'}); Voice.start()"); ok("Hindi can be chosen", ev("recs[0].lang") == "hi-IN"); ev("Voice.cancel(); Voice.set({lang: 'xx'})"); ok("cancel sends nothing", ev("got.length") == 0 and state() == "idle"); ev("Voice.set({lang: 'en-IN'})")
        for e, s in (("not-allowed", "blocked"), ("audio-capture", "blocked"), ("network", "idle"), ("no-speech", "idle")): clear(); ev("Voice.start()"); ev("e => recs[0].fail(e)", e); ok(f"{e}: {s}, with a plain message", state() == s and ev("errs.length") == 1 and len(ev("errs[0][1]")) > 15, ev("log"))
        clear(); ev("Voice.start()"); ev("recs[0].stop = () => {}"); ev("recs[0].hear('undo')"); until("got.length === 1", 6000); ok("a recogniser that never ends is given up on", state() == "idle")
        clear(); g.mouse.move(*[g.locator("#mic").bounding_box()[k] + 5 for k in "xy"]); g.mouse.down(); g.wait_for_timeout(500); ok("press and hold listens", state() == "listening"); ev("recs[0].hear('undo')"); g.wait_for_timeout(1900); ok("a pause while holding does not end it", state() == "listening"); g.mouse.up(); until("got.length === 1"); ok("letting go sends it", ev("got[0][0]") == "undo" and ev("recs.length") == 1)
        clear(); g.click("#mic"); g.wait_for_timeout(100); ok("a tap keeps listening", state() == "listening"); ev("recs[0].hear('undo')"); g.click("#mic"); until("got.length === 1"); ok("a second tap sends it", ev("recs.length") == 1)
        clear(); g.focus("#mic"); g.keyboard.press("Enter"); ok("the button works from the keyboard", state() == "listening"); g.keyboard.press("Escape"); ok("Escape cancels", state() == "idle" and ev("got.length") == 0)
        clear(); ev("document.activeElement.blur()"); g.keyboard.down("Space"); g.wait_for_timeout(350); ok("holding Space listens", state() == "listening"); ev("recs[0].hear('undo')"); g.keyboard.up("Space"); until("got.length === 1"); ok("letting Space go sends it", True)
        clear(); g.keyboard.press("Space"); g.wait_for_timeout(300); ok("a quick Space does nothing", ev("recs.length") == 0)
        clear(); g.focus("#box"); g.keyboard.down("Space"); g.wait_for_timeout(350); g.keyboard.up("Space"); ok("Space in a text box types a space", ev("recs.length") == 0 and g.input_value("#box") == " "); g.focus("#other"); g.keyboard.down("Space"); g.wait_for_timeout(350); g.keyboard.up("Space"); ok("Space on a button presses the button", ev("recs.length") == 0)
        clear(); ev("Voice.on({ready: () => false}); Voice.start()"); ok("nothing starts while the app is busy", ev("recs.length") == 0); ev("Voice.on({ready: null})"); ev("Voice.on({ready: () => true})")
        clear(); ev("Voice.on({text: () => { throw Error('x') }}); Voice.start(); recs[0].hear('undo', true); recs[0].end()"); g.wait_for_timeout(30); ok("a fault in the app does not stick", state() == "idle"); ev("Voice.on({text: (t, x) => { got.push([t, x]); return window.answer?.(t); }})")
        clear(); ev("Voice.start()"); g.wait_for_timeout(200); ok("a calm pulse without the microphone", 0 < ev("lv") < 1); ev("Voice.cancel()"); g.wait_for_timeout(50); ok("and it stops", ev("lv") == 0)

        print("-- speaking")
        clear(); r = ev("Voice.say('The budget is ₹8,00,000.')"); ok("a reply is read in the best Indian English voice", r and ev("said[0].text") == "The budget is eight lakh rupees." and "Neerja" in ev("said[0].voice.name") and state() == "idle", ev("said.map(u => u.voice?.name + u.text)"))
        clear(); ev("Voice.set({speak: 'off'})"); ok("voice replies can be off", not ev("Voice.say('hello')") and ev("said.length") == 0); ev("Voice.set({speak: 'on', rate: 1.3})"); ev("Voice.say('hello')"); ok("speed is used", ev("said[0].rate") == 1.3); ev("Voice.set({rate: 99})"); clear(); ev("Voice.say('hello')"); ok("and kept sensible", ev("said[0].rate") == 1.5); ev("Voice.set({rate: 1})")
        clear(); ev("t => Voice.say(t, {full: true})", LONG * 3); ok("long speech goes in short pieces and loses nothing", all(len(t) <= 171 for t in ev("said.map(u => u.text)")) and " ".join(ev("said.map(u => u.text)")) == ev("t => Voice.speakable(t)", LONG * 3), ev("said.map(u => u.text)"))
        for how, act in (("a tap", lambda: g.click("#p")), ("typing", lambda: g.keyboard.press("a")), ("starting to talk", lambda: ev("Voice.start()")), ("the microphone button", lambda: g.click("#mic")), ("hush", lambda: ev("Voice.hush()"))):
            clear(); ev("slow = 5000; window.r = Voice.say('One long answer.').then(x => window.end = x); 0"); until("said.length === 1"); act(); g.wait_for_timeout(60); ok(f"{how} stops the voice at once", ev("window.end") is False and ev("cancels") >= 1 and state() != "speaking" and (state() == "listening") == ("talk" in how or "micro" in how), state())
        clear(); ev("slow = 5000; Voice.say('One.'); 0"); until("said.length === 1"); ev("slow = 20"); ev("Voice.say('Two.')"); ok("a new reply replaces the old one", ev("said.at(-1).text") == "Two." and state() == "idle")
        clear(); ev("Voice.start()"); ok("it does not talk over the person", not ev("Voice.say('hello')")); clear()
        ev("mute = true; window.end = null; Voice.say('Stuck.').then(x => window.end = x); 0"); until("window.end === true", 8000); ok("a stuck queue is cleared by itself", state() == "idle")

        print("-- the debate")
        T = [dict(agent="Planner", key="planner", text="Next is ₹40,000 a post."), dict(agent="Influencer Intel", key="intel", text="I forecast 17,20,000 views."), dict(agent="Campaign Auditor", key="auditor", text="A doubt is not proof."), dict(agent="Trend Scout", key="trend", text="It is growing."), dict(agent="Planner", key="planner", text="Decided.")]
        show = "(i, t) => (window.turns ||= []).push([i, t?.agent])"
        clear(); r = ev(f"T => Voice.debate(T, {show})", T); ok("every turn is spoken and highlighted in order", r and ev("turns.map(x => x[0])") == [0, 1, 2, 3, 4, -1] and ev("said[1].text") == "I forecast seventeen lakh twenty thousand views.")
        v = ev("said.map(u => [u.voice.name, u.pitch, u.rate].join())"); ok("each agent sounds different, and the same each time", len(set(v)) == 4 and v[0] == v[4], v)
        clear(); ev("window.all = VOICES; VOICES = [VOICES[0]]"); ev(f"T => Voice.debate(T, {show})", T); v = ev("said.map(u => [u.pitch, u.rate].join())"); ok("with one voice, pitch and speed tell them apart", len(set(v)) == 4, v); ev("VOICES = all")
        clear(); ev("turns = []; slow = 5000"); ev(f"T => {{ Voice.debate(T, {show}).then(x => window.end = x); }}", T); until("said.length === 1"); g.click("#p"); g.wait_for_timeout(50); ok("a tap ends the debate", ev("window.end") is False and ev("turns.at(-1)[0]") == -1 and ev("said.length") == 1)
        clear(); ev("slow = 5000; document.getElementById('arg').onclick = () => Voice.state === 'speaking' ? Voice.hush() : Voice.debate([{agent: 'Planner', text: 'Hello.'}])".replace("onclick = ", "onclick = ") + "; 0"); g.click("#arg"); until("said.length === 1"); g.click("#arg"); g.wait_for_timeout(250); ok("its own button stops it and does not start it again", state() == "idle" and ev("said.length") == 1)
        ok("no script errors", not g.errors, g.errors)

        print("-- consent, late voices, old browsers")
        g = page(consent=False); ev = g.evaluate; g.click("#mic"); ok("without consent nothing listens; the app is asked once per click", ev("recs.length") == 0 and ev("log.filter(x => x[0] === 'consent').length") == 1 and not ev("Voice.consent"))
        ok("before consent only voices on this computer are used", ev("Voice.voice") == dict(name="Microsoft Heera", online=False)); ev("Voice.allow(true); Voice.start()"); ok("after consent it listens", ev("recs.length") == 1 and ev("localStorage.getItem('voice-ok')") == "yes" and ev("Voice.voice.online"))
        ev("Voice.allow(false)"); ok("consent can be taken back, which stops it", ev("Voice.state") == "idle" and not ev("localStorage.getItem('voice-ok')") and not g.errors)
        g = page("window.lateBy = 500;" + STUB); ev = g.evaluate; ev("Voice.say('hello')"); ok("voices that load late are waited for", "Neerja" in ev("said[0].voice.name"))
        none = "for (const k of ['SpeechRecognition', 'webkitSpeechRecognition', 'speechSynthesis', 'SpeechSynthesisUtterance']) Object.defineProperty(window, k, {configurable: true, value: undefined});"
        g = page(none); ev = g.evaluate; ok("an old browser says so and does nothing", ev("Voice.state") == "unsupported" and not ev("Voice.canListen || Voice.canSpeak") and ev("Voice.start()") is False and ev("Voice.say('x')") is False and ev("Voice.voice") is None)
        g.click("#mic"); g.keyboard.press("Space"); r = ev(f"T => Voice.debate(T, {show})", T[:2]); ok("and still shows the debate turn by turn", r and ev("turns.map(x => x[0])") == [0, 1, -1] and ev("Voice.state") == "unsupported" and not g.errors, g.errors)
        g = page(reduced_motion="reduce", user_agent="Mozilla/5.0 (Linux; Android 14) Chrome/130"); g.evaluate("Voice.start()"); ok("on Android it listens for one phrase at a time", g.evaluate("recs[0].continuous") is False)
        b.close()
    print("size", (ROOT / "web/voice.js").stat().st_size, "bytes"); print("problems:", bad or "none"); sys.exit(bool(bad))


if __name__ == "__main__":
    main()
