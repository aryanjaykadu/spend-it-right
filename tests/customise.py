"""Everything the Customise panel promises, in a real browser. Start the server first, then: python tests/customise.py [folder for pictures]"""
import json, os, re, sys, time
from itertools import permutations
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = os.environ.get("APP_URL", "http://127.0.0.1:8000")
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else None
OWN = ("#ffff00", "#000000", "#ffffff")
PARTS = {"result": "Expected result", "who": "Who to pay", "left": "Strongest left out", "change": "What would change it"}
# Added to the saved plan so there is always every kind of warning to look for
MUST = ("THIN WARNING", "FIRST NOTE", "SECOND NOTE", "No creators found for zebra yoga", "What changed since the last campaign")

JS = r"""
window.tt = (() => {
  const css = (e, p) => getComputedStyle(e, p), q = (s, r = document) => [...r.querySelectorAll(s)];
  const rgba = s => { const n = (s.match(/-?[\d.]+(?:e-?\d+)?/g) || []).map(Number), k = s.startsWith('color(') ? 255 : 1; return s === 'transparent' || n.length < 3 ? [0, 0, 0, 0] : [n[0] * k, n[1] * k, n[2] * k, n[3] ?? 1]; };
  const over = (a, b) => [0, 1, 2].map(i => a[i] * a[3] + b[i] * (1 - a[3])).concat(1);
  const lum = c => { const [r, g, b] = c.map(v => { v = Math.min(Math.max(v / 255, 0), 1); return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * r + .7152 * g + .0722 * b; };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
  const up = e => e.assignedSlot || e.parentElement || e.getRootNode().host || null;
  const under = e => { const l = []; for (let x = e; x; x = up(x)) { const c = rgba(css(x).backgroundColor); if (c[3]) { l.push(c); if (c[3] >= 1) break; } } return l.reduceRight((b, c) => over(c, b), [255, 255, 255, 1]); };
  const walk = function* (r) { for (const e of r.children || []) { yield e; if (e.shadowRoot) yield* walk(e.shadowRoot); yield* walk(e); } };
  const say = e => { const h = e.getRootNode().host, n = x => x.localName + (x.id ? '#' + x.id : '') + (typeof x.className === 'string' && x.className ? '.' + x.className.trim().split(/\s+/).join('.') : ''), p = up(e); return (h ? n(h) + ' > ' : p ? n(p) + ' > ' : '') + n(e); };
  // Every piece of visible text whose contrast is too low, worst first, one line for each kind of element
  const faint = roots => { const bad = {}; let seen = 0; for (const s of roots) for (const r of q(s)) for (const e of walk({children: [r]})) {
      const t = [...e.childNodes].filter(n => n.nodeType === 3 && n.data.trim()).map(n => n.data.trim()).join(' '); if (!t || /^(STYLE|SCRIPT|TITLE)$/i.test(e.tagName) || !e.checkVisibility({visibilityProperty: true, opacityProperty: true})) continue;
      let dead = false, op = 1; for (let x = e; x; x = up(x)) { if (x.disabled || x.getAttribute?.('aria-disabled') === 'true') dead = true; op *= +css(x).opacity; } const b = e.getBoundingClientRect(); if (dead || b.width < 2 || b.height < 2) continue; seen++;
      const c = css(e), g = under(e), f = rgba(e instanceof SVGElement ? c.fill : c.color); f[3] *= op; const v = ratio(over(f, g), g), z = parseFloat(c.fontSize), need = z >= 24 || z >= 18.66 && +c.fontWeight >= 700 ? 3 : 4.5;
      if (v < need - .005) { const k = say(e); if (!bad[k] || bad[k].v > v) bad[k] = {v: +v.toFixed(2), need, t: t.slice(0, 40), fg: c.color, bg: g.slice(0, 3).map(Math.round).join()}; } } return {seen, bad}; };
  const wide = () => { const out = [], m = document.getElementById('main'), u = document.getElementById('tune'); if (u.scrollWidth > u.clientWidth + 1) out.push('panel ' + u.scrollWidth + ' over ' + u.clientWidth); if (document.documentElement.scrollWidth > innerWidth) out.push('page ' + document.documentElement.scrollWidth); if (m.scrollWidth > m.clientWidth + 1) { const r = m.getBoundingClientRect(), L = q('#view *,#bar *').filter(e => e.getBoundingClientRect().right > r.left + m.clientWidth + 1 && e.checkVisibility()); out.push('main ' + m.scrollWidth + ' over ' + m.clientWidth + ' at ' + (L.length ? say(L.at(-1)) : '?')); }
    for (const e of q('#float .tools,#ask,.tune:not([hidden])')) { const b = e.getBoundingClientRect(); if (b.width && (b.left < -1 || b.right > innerWidth + 1)) out.push(say(e) + ' ' + Math.round(b.left) + ' to ' + Math.round(b.right)); } return out; };
  const click = s => { const e = q(s)[0]; if (!e) throw Error('nothing matches ' + s); (e.shadowRoot?.querySelector('button,input') || e).click(); };
  const own = c => { const h = document.getElementById('hue'); h.value = c; h.dispatchEvent(new Event('input', {bubbles: true})); h.dispatchEvent(new Event('change', {bubbles: true})); };
  const moving = () => [document, ...[...walk(document)].map(e => e.shadowRoot).filter(Boolean)].flatMap(d => d.getAnimations()).filter((a, i, l) => l.indexOf(a) === i).filter(a => a.playState === 'running' && a.effect.getComputedTiming().duration > 0).map(a => say(a.effect.target) + (a.effect.pseudoElement || '') + ' ' + (a.animationName || a.transitionProperty || 'script'));
  const heads = () => q('#view h2,#view .hero>small').map(e => e.textContent), box = s => { const b = q(s)[0]?.getBoundingClientRect(); return b && {x: b.left, y: b.top, r: b.right, b: b.bottom, w: b.width, h: b.height}; };
  const probe = () => { const c = q('#view .card:not(.hero)')[0], s = n => css(document.documentElement).getPropertyValue('--md-sys-color-' + n).trim(), on = under(c), t = q('.nm')[0]; return {primary: s('primary'), all: 'primary primary-container secondary secondary-container tertiary tertiary-container surface surface-container'.split(' ').map(s).join(), quiet: ratio(rgba(css(q('#view .row small')[0]).color), under(q('#view .row small')[0])), hero: ratio(rgba(css(q('.hero')[0]).color), under(q('.hero')[0])), dark: lum(under(q('#main')[0])) < .2, zoom: +css(q('#view')[0]).zoom, text: t.getBoundingClientRect().height, font: css(t).fontSize, radius: parseFloat(css(c).borderTopLeftRadius), pad: parseFloat(css(c).paddingTop), anim: css(c).animationName, main: box('#main'), sheet: css(q('#sheet')[0]).visibility === 'visible' ? box('#sheet') : null}; };
  return {faint, wide, click, own, moving, heads, box, probe, say};
})();
"""


def main():
    errors, t0 = [], time.time()
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge"); c = b.new_context(viewport=dict(width=1440, height=900)); c.add_init_script(JS); g = c.new_page()
        g.on("pageerror", lambda e: errors.append("page error: " + str(e)))
        idle = lambda: g.wait_for_function("document.getElementById('load').hidden", timeout=90_000)

        def ok(name, x, why=""):
            print(f"{time.time() - t0:4.0f}s " + ("ok   " if x else "FAIL ") + name + (f"  [{why}]" if why and not x else ""), flush=True)
            if not x: errors.append(name)
            return x

        snap = lambda n: OUT and (OUT.mkdir(parents=True, exist_ok=True), g.screenshot(path=OUT / f"{n}.png"))
        ev, rest = g.evaluate, lambda ms=60: g.wait_for_timeout(ms)
        saved = lambda: json.loads(ev("localStorage.getItem('look')") or "{}")
        click = lambda s: ev("s => tt.click(s)", s)
        pick = lambda k, i: click(f'#tune [data-k={k}][data-i="{i}"]')
        probe = lambda: (rest(), ev("tt.probe()"))[1]
        opened = lambda: ev("!document.getElementById('tune').hidden")

        def panel(on=True):
            if opened() != on: click("#look" if on else "#done")

        def load(look=None, raw=None, wait=20_000):  # start again with these saved settings
            ev("v => v === null ? localStorage.removeItem('look') : localStorage.setItem('look', v)", raw if raw is not None else json.dumps(look) if look is not None else None)
            g.reload(); g.wait_for_selector("text=Who to pay", timeout=wait); idle()

        def tab(t): click(f".nav[data-t={t}]"); idle()

        def plan_with_warnings(route):
            r = route.fetch(); d = r.json(); q = d["plan"]; x = q["lines"][0]
            q.update(thin=MUST[0], notes=[MUST[1], MUST[2]], unknown_topics=["zebra yoga"], since=dict(kept=[dict(name=x["name"], text="Kept", was=1000, now=2000)], dropped=[dict(name="Someone", why="Weaker value")], added=[]))
            route.fulfill(response=r, json=d)

        c.route("**/api/session/*", plan_with_warnings)
        g.goto(URL); g.wait_for_selector(".shapes"); ev("localStorage.clear()"); g.wait_for_function("document.querySelector('#text')"); g.click("[data-a=make]"); g.wait_for_selector("text=Who to pay", timeout=90_000); idle()
        load(dict(motion="off")); names = g.locator(".who .nm").all_inner_texts()

        # ---- each option changes something that can be measured
        panel(); base = probe(); ok("a plan and the panel are on screen", len(names) >= 3 and opened())
        def tries(k, n, f): return [(pick(k, i), f(probe()))[1] for i in range(n)]
        r = tries("mode", 3, lambda x: x["dark"]); ok("light and dark", r == [False, False, True], r); pick("mode", 0)
        g.emulate_media(color_scheme="dark"); rest(300); a = probe()["dark"]; pick("mode", 1); l = probe()["dark"]; g.emulate_media(color_scheme="light"); pick("mode", 0); ok("automatic follows the computer, light does not", a and not l, (a, l))
        r = tries("contrast", 3, lambda x: round(x["quiet"], 2)); ok("contrast gets stronger each step", r[0] < r[1] < r[2], r); pick("contrast", 0)
        r = tries("contrast", 3, lambda x: round(x["hero"], 2)); ok("also on the main result card", r[0] <= r[1] <= r[2], r); pick("contrast", 0)
        r = tries("style", 3, lambda x: x["all"]); ok("three different colour styles", len(set(r)) == 3, r); pick("style", 0)
        r = tries("size", 4, lambda x: round(x["text"], 1)); ok("text grows each step", r == sorted(set(r)) and r[3] > r[1] * 1.15, r); pick("size", 1)
        r = tries("density", 2, lambda x: x["pad"]); ok("compact is tighter", r[1] < r[0], r); pick("density", 0)
        r = tries("corners", 3, lambda x: x["radius"]); ok("corners get squarer each step", r[0] > r[1] > r[2], r); pick("corners", 0)
        r = tries("chat", 3, lambda x: "hidden" if not x["sheet"] else "left" if x["sheet"]["r"] <= x["main"]["x"] + 1 else "right" if x["sheet"]["x"] >= x["main"]["r"] - 1 else "overlaps"); ok("question panel right, left, hidden", r == ["right", "left", "hidden"], r); pick("chat", 0)
        ok("the pressed button matches each choice", ev("""() => [...document.querySelectorAll('#tune .seg')].every(s => s.querySelectorAll('[aria-pressed=true]').length === 1)"""))
        tints = ev("[...document.querySelectorAll('#tune [data-c]')].map(e => e.dataset.c)"); r = [(click(f'#tune [data-c="{x}"]'), probe()["primary"])[1] for x in tints]; ok(f"{len(tints)} swatches give different colours", len(set(r[1:])) == len(tints) - 1, r)
        ev("tt.own('#12a5b0')"); x = probe(); ok("an own brand colour is used and saved", x["primary"] not in r and saved()["colour"] == "#12a5b0", (x["primary"], saved()["colour"]))
        ok("the own colour button shows it", "18, 165, 176" in ev("getComputedStyle(document.querySelector('.sw.own')).backgroundColor"))

        # ---- ready-made looks, a refresh and Reset
        click('#tune [data-p=change][data-m="-1"]'); n = g.locator("#tune [data-look]").count(); got = []
        for i in range(n): click(f'#tune [data-look="{i}"]'); rest(900); x = probe(); got.append(dict(x, saved=saved())); snap(f"look {i}"); ok(f"look {i + 1} keeps your colour and page order", saved()["colour"] == "#12a5b0" and saved()["order"].index("change") == 2)
        ok("four looks that all differ", n == 4 and len({json.dumps(x["saved"], sort_keys=True) for x in got}) == 4)
        E, P, N, A = got; ok("Everyday is the normal setting", (E["zoom"], E["pad"], E["radius"], E["dark"]) == (base["zoom"], base["pad"], base["radius"], False))
        ok("Presentation: large, light, no side panel, more contrast", P["text"] > E["text"] * 1.15 and not P["dark"] and not P["sheet"] and P["quiet"] > E["quiet"], (P["text"], E["text"], P["dark"], P["sheet"], P["quiet"], E["quiet"]))
        ok("Night: dark and more vivid", N["dark"] and N["saved"]["style"] == "vivid"); ok("Analyst: smaller and tighter", A["text"] < E["text"] and A["pad"] < E["pad"] and A["radius"] < E["radius"])
        for k, i in dict(mode=2, contrast=1, style=2, size=2, density=1, corners=2, motion=2, chat=1).items(): pick(k, i)
        click("#tune [data-s=left]"); want, x = saved(), probe(); g.reload(); g.wait_for_selector("text=Who to pay"); idle(); y = probe(); same = {k: (x[k], y[k]) for k in x if x[k] != y[k]}
        ok("every setting survives a refresh", saved() == want and not same and PARTS["left"] not in ev("tt.heads()"), same or saved())
        panel(); snap("panel dark"); click("#reset"); rest(700); d = saved(); ok("Reset restores every setting", d == dict(mode="auto", contrast=0, colour="", style="clean", size="m", density="roomy", corners="round", motion="full", chat="right", sound="on", haptics="on", voice="on", lang="en-IN", pace="normal", order=list(PARTS), hide=[]), d)
        pick("motion", 2); y = probe(); same = {k: (base[k], y[k]) for k in base if base[k] != y[k]}; ok("and the page looks as it did at first", not same and all(h in ev("tt.heads()") for h in PARTS.values()), same)

        # ---- damaged saved settings
        O = list(PARTS); bad = {
            "null": "null", "a number": "7", "a string": '"dark"', "a list": "[1,2,3]", "cut off": '{"mode":"dark"', "empty": "", "wrong types": json.dumps(dict(mode=1, contrast="1", colour=5, style=[], size={}, density=None, corners=True, motion=0, chat=["left"], order="who", hide="result")),
            "out of range": json.dumps(dict(mode="purple", contrast=99, size="xxxl", colour="#12345", corners="-1", motion="fast")), "unknown keys": json.dumps(dict(foo=1, constructor=1, toString="x")), "own __proto__": '{"__proto__":{"mode":"dark"},"mode":"light"}',
            "html in strings": json.dumps(dict(mode="<img src=x onerror=window.hacked=1>", colour='#fff"><img src=x onerror=window.hacked=1>', order=["<img src=x onerror=window.hacked=1>"], hide=["<script>window.hacked=1</script>"])),
            "css in the colour": json.dumps(dict(colour="red;background:url(//x)")), "a colour in a list": json.dumps(dict(colour=["#ff0000"])), "all null": json.dumps(dict.fromkeys(["mode", "contrast", "colour", "style", "size", "density", "corners", "motion", "chat", "order", "hide"])),
            "duplicate sections": json.dumps(dict(order=["left", "left", "who", "who", "left"])), "missing sections": json.dumps(dict(order=["change"])), "empty order": json.dumps(dict(order=[])), "mixed junk in order": json.dumps(dict(order=[None, 1, {}, [], "who"])),
            "built-in names in order": json.dumps(dict(order=["constructor", "toString", "__proto__", "who"])), "lists in order": json.dumps(dict(order=[["who"], ["left"]])), "who hidden": json.dumps(dict(hide=["who", "result"])), "who hidden inside a list": json.dumps(dict(hide=[["who"]])), "everything hidden twice": json.dumps(dict(hide=O + O + ["constructor"]))}
        for name, raw in bad.items():
            before = len(errors)
            try:
                load(raw=raw, wait=5_000); h = ev("tt.heads()"); t = g.inner_text("#view"); panel(); rest(20); rows = ev("[...document.querySelectorAll('#tune .list .row')].map(e => e.innerText.trim())"); pick("mode", 1); rest(20); s = saved()
                why = [w for w, f in {"who to pay is not there once": h.count("Who to pay") != 1, "a section repeats": any(h.count(x) > 1 for x in PARTS.values()), "a warning is gone": any(m not in t for m in MUST), "code on the page": "native code" in t or "undefined" in t or "[object" in t, "the panel does not list 4 sections: " + str(rows): len(rows) != 4, "script ran": ev("window.hacked") is not None, "bad settings kept: " + str(s): sorted(map(str, s["order"])) != sorted(O) or not re.fullmatch(r"(#[0-9a-f]{6})?", str(s["colour"])), "page error": len(errors) > before}.items() if f]
            except Exception as x: why = [str(x).splitlines()[0], *errors[before:], "on screen: " + repr(g.inner_text("body")[:60])]
            ok(f"saved settings: {name}", not why, "; ".join(why))
        ok("every section still there after an order with gaps", (load(dict(order=["change"])), [h for h in ev("tt.heads()") if h in PARTS.values()])[1] == ["What would change it", "Expected result", "Who to pay", "Strongest left out"], ev("tt.heads()"))

        # ---- every order and every hidden set, through the real buttons: 24 x 8
        load(dict(motion="off")); panel()
        r = ev("""async ([orders, parts, must]) => { const bad = [], q = s => document.querySelector(s), order = () => [...document.querySelectorAll('#tune [data-m="-1"]')].map(e => e.dataset.p); let n = 0;
          for (const o of orders) { for (let i = 0; i < 4; i++) for (let k = 0; order().indexOf(o[i]) > i && k < 9; k++) tt.click(`#tune [data-p=${o[i]}][data-m="-1"]`);
            await new Promise(f => setTimeout(f)); for (let s = 0; s < 8; s++) { for (const [i, k] of ['result', 'left', 'change'].entries()) if ((JSON.parse(localStorage.look).hide || []).includes(k) !== !!(s >> i & 1)) { tt.click(`#tune [data-s=${k}]`); await new Promise(f => setTimeout(f)); } n++;
              const hide = ['result', 'left', 'change'].filter((k, i) => s >> i & 1), want = o.filter(k => !hide.includes(k)).map(k => parts[k]), got = tt.heads().filter(h => Object.values(parts).includes(h)), text = q('#view').innerText, lost = must.filter(m => !text.includes(m)), cards = [...document.querySelectorAll('#view .card')].filter(e => !e.checkVisibility());
              if (want.join() !== got.join() || lost.length || cards.length) bad.push({order: o.join(), hide: hide.join(), got: got.join(), lost: lost.join()}); } }
          return {n, bad}; }""", [list(map(list, permutations(O))), PARTS, MUST])
        ok(f"{r['n']} orders and hidden sets show who to pay and every warning", r["n"] == 192 and not r["bad"], (len(r["bad"]), r["bad"][:3]))

        # ---- fits every width at every text size
        load(dict(motion="off")); tab("agents"); click("[data-g=auditor]"); tab("risk"); g.wait_for_selector(".lv"); idle(); wide = {}
        for w in (320, 390, 768, 1024, 1440):
            g.set_viewport_size(dict(width=w, height=800)); rest()
            for i, z in enumerate(("small", "normal", "large", "largest")):
                panel(); pick("size", i); x = [y for y in ev("tt.wide()") if not y.startswith("main")]; x and wide.setdefault("panel: " + x[0], []).append(f"{w} {z}"); panel(False)
                for t in ("plan", "agents", "risk", "record"):
                    tab(t); t == "plan" and ev("document.querySelectorAll('details').forEach(d => d.open = true)"); rest(20)
                    for x in ev("tt.wide()"): wide.setdefault(f"{t}: {re.sub(r'[0-9]{3,4} over [0-9]{3,4} ', '', x)}", []).append(f"{w} {z}" + "".join(re.findall(r" [0-9]+ over [0-9]+", x)))
                    hit = ev("""() => { const a = tt.box('#ask'), t = tt.box('#float .tools'); return !!(a?.w && t?.w && a.x < t.r && t.x < a.r && a.y < t.b && t.y < a.b); }"""); hit and wide.setdefault(f"{t}: question button covers the toolbar", []).append(f"{w} {z}")
                    if w == 320 and i == 3: snap(f"320 largest {t}")
        for k, v in wide.items(): print(f"     {k}: at {', '.join(v)}")
        ok("nothing runs off the side at 5 widths, 4 text sizes, 4 pages", not wide, f"{len(wide)} kinds"); g.set_viewport_size(dict(width=1440, height=900)); rest()

        # ---- text can be read in every colour
        ok("the contrast check notices faint text", ev("() => { const e = document.createElement('p'); e.textContent = 'faint'; e.style.cssText = 'color:#888;background:#999'; document.querySelector('#view').append(e); const f = Object.values(tt.faint(['#view']).bad).some(x => x.t === 'faint'); e.remove(); return f; }"))
        load(dict(motion="off")); g.click("summary >> nth=0"); faint, n, combos = {}, 0, 0
        for t in ("plan", "agents", "risk", "record"):
            tab(t); panel(); rest(500)
            if t == "agents" and not g.locator(".ag.off").count(): click("[data-g=auditor]")
            for m in (1, 2):
                pick("mode", m)
                for s in range(3):
                    pick("style", s)
                    for col in (*tints, *OWN):
                        ev("x => x[0] ? tt.own(x[1]) : tt.click(`#tune [data-c=\"${x[1]}\"]`)", [col in OWN, col]); x = ev("x => tt.faint(x)", ["#rail", "#bar", "#view", "#float", "#sheet", "#tune"] if t == "plan" else ["#view"]); n += x["seen"]; combos += 1
                        for k, v in x["bad"].items(): f = faint.setdefault(k, dict(v, times=0, where="")); f["times"] += 1; v["v"] <= f["v"] and f.update(v, where=f"{t}, {col or 'campaign'}, {'light dark'.split()[m - 1]}, {('clean', 'vivid', 'soft')[s]}")
        for k, v in sorted(faint.items(), key=lambda x: x[1]["v"]): print(f"     {v['v']} needs {v['need']}: {k} \"{v['t']}\" {v['fg']} on {v['bg']}, {v['times']} times, worst at {v['where']}")
        ok(f"{n} pieces of text in {combos} colour settings are readable", n > 10_000 and not faint, f"{len(faint)} kinds of text")

        # ---- keyboard only
        load(dict(motion="off")); at = lambda: ev("(() => { let a = document.activeElement; return a.id || a.dataset.f || a.dataset.s || a.localName; })()"); k = g.keyboard; ev("document.activeElement.blur()")
        def until(f, key="Tab", n=80):
            for _ in range(n):
                if at() == f: return True
                k.press(key)
            return False
        ok("Tab reaches Customise", until("look")); k.press("Enter"); rest(); ok("Enter opens it and moves into it", opened() and ev("!!document.activeElement.closest('#tune')"), at())
        ok("the focused button is outlined", until("style1") and ev("(s => s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 2)(getComputedStyle(document.activeElement))")); k.press("Space"); rest(); ok("Space makes a choice and focus stays", saved()["style"] == "vivid" and at() == "style1", at())
        until("up-who"); k.press("Enter"); rest(); ok("a section moves up by keyboard", saved()["order"][0] == "who"); ok("focus stays in the panel after moving a section to the top", ev("!!document.activeElement.closest('#tune')"), at())
        ev("document.querySelector('[data-f=down-left]').focus()"); k.press("Enter"); rest(); ok("focus stays in the panel after moving a section to the bottom", saved()["order"][3] == "left" and ev("!!document.activeElement.closest('#tune')"), at())
        ev("document.querySelector('[data-f=down-result]').focus()"); until("change"); k.press("Space"); rest(); ok("a section is hidden by keyboard", saved()["hide"] == ["change"], saved()["hide"]); ok("focus stays on that switch", at() == "change", at())
        ev("document.querySelector('#done').focus()"); k.press("Escape"); rest(); ok("Escape closes it and focus returns", not opened() and at() == "look", at()); k.press("Enter"); rest(); k.press("Enter"); rest(); ok("Close by keyboard returns focus too", not opened() and at() == "look", at())

        # ---- movement
        def moves():
            seen = set(); ev("document.querySelector('#main').scrollTop = 0")
            def look(): seen.update(ev("tt.moving()"))
            for a in ("document.querySelector('details:not([open]) summary').click()", "tt.click('#look')", "tt.click('#tune [data-s=left]')", "tt.click('#tune [data-s=left]')", "tt.click('#done')", "tt.click('.nav[data-t=agents]')", "tt.click('.nav[data-t=record]')", "tt.click('.nav[data-t=plan]')"): ev(a); rest(30); look(); rest(30); look(); idle()
            return sorted({re.sub(r"\.[\w.-]+", "", x) for x in seen})
        inner = lambda l: [x for x in l if x.startswith("md-") and " > " in x]  # inside a Material component, where the page's own rules do not reach
        outer = lambda l: [x for x in l if x not in inner(l)]
        load({}); full = moves(); load(dict(motion="gentle")); gentle = moves(); load(dict(motion="off")); off = moves()
        ok("Full moves", len(full) > 3, full); ok("Gentle only fades cards", not any(x.split()[-1] in ("in", "slide") for x in gentle), gentle); ok("Off stops every animation of the page", not outer(off), outer(off)); ok("Off stops the buttons and switches too", not inner(off), inner(off))
        g.emulate_media(reduced_motion="reduce"); load({}); r = moves(); ok("the computer's reduced movement setting stops the page", not outer(r), outer(r)); ok("and the buttons and switches", not inner(r), inner(r)); g.emulate_media(reduced_motion="no-preference")

        load(dict(motion="off")); held = []; c.route("**/api/dial", held.append); ev("document.querySelector('.nav[data-t=risk]').click()"); rest(100); d = [(rest(120), ev("document.querySelector('#load path')?.getAttribute('d')"))[1] for _ in range(3)]; up = ev("!document.getElementById('load').hidden"); [x.continue_() for x in held]; idle(); c.unroute("**/api/dial")
        ok("Off: the waiting shape stands still", up and d[0] and len(set(d)) == 1, f"{len(set(d))} different shapes in 0.4 seconds"); tab("plan")
        ev("() => { window.shown = []; const f = () => { const t = document.getElementById('total')?.textContent; if (t && shown.at(-1) !== t) shown.push(t); window.raf = requestAnimationFrame(f); }; f(); }"); g.locator("#msg input").fill("budget 6 lakh"); g.click("#send"); g.wait_for_function("document.querySelector('#bar').innerText.includes('6,00,000')", timeout=60_000); rest(1200)
        d = ev("(cancelAnimationFrame(raf), shown)"); ok("Off: a changed total does not count up", len(d) <= 2, d); names = g.locator(".who .nm").all_inner_texts()

        # ---- question panel on each side; every answer comes from the real server
        load(dict(motion="off"))
        for side, i in (("right", 0), ("left", 1), ("hidden", 2)):
            panel(); pick("chat", i); panel(False); rest()
            if side == "hidden":
                ok("hidden: a button is offered", g.locator("#ask").is_visible()); g.click("#ask"); rest(100); snap("question panel hidden then opened")
            n = g.locator("#log .it").count(); g.locator("#msg input").fill(f"Why {names[0]}?"); g.click("#send"); g.wait_for_function("n => document.querySelectorAll('#log .it').length > n && !document.getElementById('send').disabled", arg=n, timeout=60_000); a, s = g.locator("#log .it").last.inner_text(), ev("tt.box('#sheet')")
            ok(f"{side}: a question is answered on screen", names[0].split()[0] in a and s["x"] >= 0 and s["r"] <= 1441, a[:80])
            if side == "hidden": g.click("#shut"); rest(100); ok("hidden: it closes again", not g.locator("#msg").is_visible())
            else:
                x = ev("[tt.box('#float .tools'), tt.box('#main')]"); ok(f"{side}: the toolbar stays over the plan", x[0]["x"] >= x[1]["x"] and x[0]["r"] <= x[1]["r"], x); snap(f"question panel {side}")

        # ---- printing
        for name, s in (("normal", dict(motion="off")), ("dark, largest, panel left", dict(motion="off", mode="dark", size="xl", chat="left")), ("dark, panel hidden", dict(motion="off", mode="dark", chat="off"))):
            load(s); panel(); ev("window.print = () => { window.printed = 1; }"); click("#float [data-a=print]"); ok(f"print ({name}): asks to print with every creator open", ev("window.printed && [...document.querySelectorAll('details')].every(d => d.open)"))
            g.emulate_media(media="print"); rest(); left = ev("['#rail', '#sheet', '#tune', '#float .tools', '#ask', '#look'].filter(s => document.querySelector(s)?.checkVisibility({visibilityProperty: true}) && tt.box(s).w > 0)"); ok(f"print ({name}): only the plan is on paper", not left, left)
            f = ev("tt.faint(['#view', '#bar'])"); ok(f"print ({name}): readable with backgrounds", not f["bad"], list(f["bad"].items())[:3])
            try:
                from pypdf import PdfReader
                import io
                pdf = g.pdf(format="A4"); OUT and (OUT / f"print {name}.pdf").write_bytes(pdf); pages = PdfReader(io.BytesIO(pdf)).pages; text = re.sub(r"\s+", " ", " ".join(x.extract_text() for x in pages)); lost = [x for x in (*names, *PARTS.values(), *MUST) if re.sub(r"\s+", "", x) not in text.replace(" ", "")]
                inks = set()
                for pg in pages: pg.extract_text(visitor_operand_before=lambda op, args, cm, tm, now=[(0, 0, 0)]: now.__setitem__(0, tuple(map(float, args))) if op == b"rg" else inks.add(now[0]) if op in (b"Tj", b"TJ") else None)
                lum = lambda q: sum(w * (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4) for w, v in zip((.2126, .7152, .0722), q)); pale = [q for q in inks if 1.05 / (lum(q) + .05) < 4.5]
                ok(f"print ({name}): the paper has every creator, section and warning", not lost, (len(pages), lost)); ok(f"print ({name}): ink is dark enough without backgrounds", inks and not pale, pale)
            except ImportError: print("skip the printed file: pypdf is not installed")
            g.emulate_media(media="screen")
        b.close()
    print(f"{time.time() - t0:.0f} seconds. problems:", errors or "none"); assert not errors


if __name__ == "__main__":
    main()
