"""Measures the sounds and touch patterns in web/feel.js in a real browser; needs no server. Run: python tests/feel.py [folder for the picture sheet]"""
import sys
from pathlib import Path

import numpy as np
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "C:/Users/aryan/rebuild-test/agent_sound")
RATE = 48000
PEAK = dict(tap=-20, toggle=-20, plan=-14, seal=-14, win=-14)  # asked for; everything else only has to sit between -30 and -13
STUB = "window.buzz = []; Object.defineProperty(navigator, 'vibrate', {configurable: true, value: p => { buzz.push(p); return true; }});"
SPY = """window.made = []; { const A = window.AudioContext; window.AudioContext = class extends A { constructor(o) { super(o); made.push(this); } };
window.starts = 0; const s = OscillatorNode.prototype.start; OscillatorNode.prototype.start = function (t) { starts++; return s.call(this, t); }; }"""
RENDER = """async ([list, secs]) => { const c = new OfflineAudioContext(1, secs * 48000, 48000); for (const [n, at, size] of list) Feel.render(c, n, size, at);
const d = new Uint8Array((await c.startRendering()).getChannelData(0).buffer); let s = ''; for (let i = 0; i < d.length; i += 32768) s += String.fromCharCode(...d.subarray(i, i + 32768)); return btoa(s); }"""
SHEET = """rows => { document.body.style.cssText = 'margin:0;background:#fff;font:14px sans-serif'; for (const [name, wave, grid, w, h] of rows) {
const c = document.createElement('canvas'); c.width = 1300; c.height = 104; c.style.display = 'block'; document.body.append(c); const g = c.getContext('2d'); g.font = '14px sans-serif'; g.fillStyle = '#222'; g.fillText(name, 6, 18);
g.strokeStyle = '#ddd'; g.strokeRect(150.5, 2.5, 560, 98); g.strokeStyle = '#e4512b'; g.beginPath(); wave.forEach(([a, b], i) => { g.moveTo(150.5 + i, 51 - b * 190); g.lineTo(150.5 + i, 51.5 - a * 190); }); g.stroke();
const o = document.createElement('canvas'); o.width = w; o.height = h; const m = new ImageData(w, h); grid.forEach((v, i) => m.data.set([255 - v, 255 - v * .8, 255 - v * .45, 255], i * 4)); o.getContext('2d').putImageData(m, 0, 0); g.drawImage(o, 730, 2, 560, 98); } }"""


def main():
    import base64
    bad = []
    def ok(name, x): print(("ok   " if x else "FAIL ") + name, flush=True); x or bad.append(name)
    db = lambda x: 20 * np.log10(max(float(np.abs(x).max()), 1e-9))
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge")

        def page(*init, **kw):
            g = b.new_context(**kw).new_page(); g.errors = []; g.on("pageerror", lambda e: g.errors.append(str(e)))
            for i in init: g.add_init_script(i)
            g.goto("about:blank"); g.set_content("<button>x</button>"); g.add_script_tag(path=str(ROOT / "web/feel.js")); return g
        render = lambda g, items, secs=1.5: np.frombuffer(base64.b64decode(g.evaluate(RENDER, [items, secs])), "<f4")

        g = page(STUB, SPY); names = g.evaluate("Feel.names"); rows = []
        ok("all 14 names are there", sorted(names) == sorted("tap toggle open close send reply plan change caught seal tick win lose error".split()))
        for n, size in [(n, None) for n in names if n != "tick"] + [("tick", 0), ("tick", .5), ("tick", 1)]:
            x = render(g, [[n, .05, size]]); label = n if size is None else f"{n} {size}"
            loud = np.flatnonzero(np.abs(x) > 1e-3); a, z = int(loud[0]), int(loud[-1]); heard = np.flatnonzero(x); d, step = db(x), float(np.abs(np.diff(x)).max())
            ms = (z - a) / RATE * 1000; whole = (heard[-1] - heard[0]) / RATE * 1000
            ok(f"{label}: peak {d:.1f} dBFS, {ms:.0f} ms above -60 dBFS, {whole:.0f} ms in all", abs(d - PEAK[n]) <= 1 if n in PEAK else -30 <= d <= -13)
            # A click is a jump at an edge: the first and last quarter millisecond must stay tiny
            edge = max(db(x[heard[0]:heard[0] + 12]), db(x[heard[-1] - 12:heard[-1] + 1]))
            ok(f"{label}: starts and ends near zero (edges {edge:.0f} dBFS)", edge < -45 and step < .05)
            if n == "plan": ok("plan lasts about 700 ms", 600 <= whole <= 800)
            y = x[int(.03 * RATE):int(1.13 * RATE)]; cut = np.array_split(y, 560); win = 2048; frames = [np.abs(np.fft.rfft(y[i:i + win] * np.hanning(win))) for i in range(0, len(y) - win, 256)]
            s = 20 * np.log10(np.array(frames).T[:128] + 1e-6); s = np.clip((s - s.max() + 60) / 60, 0, 1)[::-1] * 255
            rows.append([f"{label} {d:.1f} dB", [[float(c.min()), float(c.max())] for c in cut], s.astype(int).ravel().tolist(), s.shape[1], s.shape[0]])
        for label, items in (("12 loud sounds at once", [[["plan", "seal", "win"][i % 3], .05, None] for i in range(12)]), ("12 mixed sounds 30 ms apart", [[names[i], .05 + i * .03, 1] for i in range(12)])):
            x = render(g, items, 2); ok(f"{label} do not clip (peak {db(x):.1f} dBFS)", db(x) < -1); ok(f"{label} make no jump (largest step {np.abs(np.diff(x)).max():.3f})", np.abs(np.diff(x)).max() < .12)
        x = render(g, [["tick", .05 + i * .45, (i * 7 % 20) / 19] for i in range(20)], 10); ok(f"20 posts in 9 seconds stay soft (peak {db(x):.1f} dBFS)", db(x) < -18)

        # The live path, with a real click
        ok("nothing starts before a gesture", g.evaluate("(Feel.play('plan'), made.length + buzz.length)") == 0 and not g.evaluate("Feel.ready()"))
        g.click("button"); g.wait_for_function("Feel.ready()", timeout=5000); g.evaluate("starts = 0")
        played = g.evaluate("async () => { const r = {}; for (const n of Feel.names) { const s = starts; Feel.play(n, .5); await new Promise(k => setTimeout(k, 60)); r[n] = starts - s; } return r; }")
        ok("every name plays live", all(played.values())); buzz = g.evaluate("buzz"); flat = [v if isinstance(v, list) else [v] for v in buzz]
        ok("every name has a touch pattern, 5 to 50 ms a pulse and under 250 ms in all", len(buzz) == 14 and all(5 <= q <= 50 for v in flat for q in v[::2]) and all(sum(v) < 250 for v in flat))
        ok("a bigger post is felt more", g.evaluate("async () => { const w = () => new Promise(k => setTimeout(k, 60)); buzz.length = 0; Feel.play('tick', 0); await w(); Feel.play('tick', 1); return buzz[1] > buzz[0]; }"))
        g.wait_for_timeout(60); ok("a repeat within 40 ms is dropped", g.evaluate("(buzz.length = 0, Feel.play('tap'), Feel.play('tap'), buzz.length)") == 1)
        g.wait_for_timeout(60); ok("off is silent and still", g.evaluate("async () => { Feel.set({sound: 'off', haptics: 'off'}); buzz.length = starts = 0; for (const n of Feel.names) Feel.play(n); await new Promise(k => setTimeout(k, 400)); return starts + buzz.length === 0 && made[0].state === 'suspended'; }"))
        ok("on again plays again", g.evaluate("async () => { Feel.set({sound: 'on', haptics: 'on'}); Feel.play('reply'); await new Promise(k => setTimeout(k, 1300)); return starts > 0 && buzz.length === 1; }"))
        g.wait_for_timeout(6200); ok("the audio sleeps after a few quiet seconds", g.evaluate("made[0].state") == "suspended")
        ok("and wakes for the next sound", g.evaluate("async () => { starts = 0; Feel.play('reply'); await new Promise(k => setTimeout(k, 1300)); return starts > 0 && made[0].state === 'running'; }"))
        g.wait_for_timeout(6800); asleep = g.evaluate("made[0].state") == "suspended"; g.evaluate("(starts = 0, document.querySelector('button').onclick = () => Feel.play('tap'))"); g.click("button", delay=90); g.wait_for_timeout(400); ok("a tap on a sleeping page is still heard", asleep and g.evaluate("starts > 0"))
        ok("a hidden page stays quiet", g.evaluate("(Object.defineProperty(document, 'hidden', {configurable: true, value: true}), starts = 0, buzz.length = 0, Feel.play('plan'), starts + buzz.length)") == 0)
        ok("odd calls are ignored", g.evaluate("(delete document.hidden, Feel.play('nope'), Feel.play(), Feel.play('toString'), Feel.play('tick', NaN), Feel.play('tick', -9), Feel.set(), Feel.set(null), Feel.set({sound: 7}), true)")); ok("no page errors", not g.errors)

        ALL = "async () => { for (const n of Feel.names) Feel.play(n, .5); await new Promise(k => setTimeout(k, 200)); return true; }"
        g = page(STUB, SPY, reduced_motion="reduce"); g.click("button"); g.evaluate(ALL); ok("reduced motion: no vibration, sound still plays", g.evaluate("buzz.length === 0 && starts > 0") and not g.errors)
        g = page("delete window.AudioContext; delete window.webkitAudioContext;", STUB); g.click("button"); g.evaluate(ALL); ok("no AudioContext: no harm, touch still works", g.evaluate("buzz.length === 14 && !Feel.ready()") and not g.errors)
        g = page("delete Navigator.prototype.vibrate;", SPY); g.click("button"); g.evaluate(ALL); ok("no vibrate: no harm, sound still plays", g.evaluate("!('vibrate' in navigator) && starts > 0") and not g.errors)
        g = page("window.AudioContext = class { constructor() { throw Error('no'); } }; navigator.__proto__.vibrate = () => { throw Error('no'); };"); g.click("button"); g.evaluate(ALL); ok("features that throw: no harm", not g.errors)
        g = page("delete Navigator.prototype.vibrate; HTMLInputElement.prototype.switch = false; window.heard = 0; addEventListener('DOMContentLoaded', () => { document.body.onclick = document.onclick = () => heard++; });"); g.evaluate("document.onclick = () => heard++"); g.click("button")
        r = g.evaluate("(heard = 0, Feel.play('tap'), (i => i && [heard, i.checked, i.tabIndex, getComputedStyle(i.parentNode).display, i.parentNode.ariaHidden])(document.querySelector('input[switch]')))")
        ok("the iOS switch flips once, hidden, and the app does not hear it (simulated, not Safari)", r == [0, True, -1, "none", "true"] and not g.errors)

        OUT.mkdir(parents=True, exist_ok=True); g = b.new_page(viewport=dict(width=1300, height=104 * len(rows))); g.evaluate(SHEET, rows); g.screenshot(path=str(OUT / "sheet.png")); b.close()
    print(f"picture sheet: {OUT / 'sheet.png'} (left: level over 1.1 s, right: pitch up to 3 kHz)\nproblems:", bad or "none"); sys.exit(bool(bad))


if __name__ == "__main__":
    main()
