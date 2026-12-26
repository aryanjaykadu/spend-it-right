"""Records the demo video from the running app: python scripts/make_video.py. Needs the server running, Microsoft Edge, ffmpeg and Windows speech.

Figures in the narration come from a live run of the same steps, so the words always match the screen.
Slow waits for the language model are cut out of the recording.
"""
import base64, json, subprocess, sys, urllib.request, wave
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from spendright.config import DATA
TMP, OUT, URL, FPS = DATA / "video", ROOT / "reports" / "demo_video.mp4", "http://127.0.0.1:8000", 20


def api(path, **body):
    r = urllib.request.urlopen(urllib.request.Request(URL + path, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=200).read().decode()
    rows = [json.loads(x) for x in r.splitlines()]
    return next((x["done"] for x in rows if "done" in x), rows[-1])


lk = lambda n: f"{n / 1e7:.1f} crore" if n >= 1e7 else f"{n / 1e5:.0f} lakh"
W = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()


def script():
    p = api("/api/plan", sample="sunscreen", budget=1_000_000); a = api("/api/say", session=p["id"], message="back at least nine creators")
    assert a["plan"] and a["plan"]["ok"]
    f = api("/api/tamper", session=p["id"], cid=p["lines"][0]["cid"], kind=0); api("/api/approve", session=p["id"]); r = api("/api/replay", session=p["id"])
    rec = json.loads(urllib.request.urlopen(URL + "/api/record").read()); t = p["total"]; x, y = r["race"][0]["total"], r["race"][1]["total"]
    assert f["caught"] and x > y, "pick another example: this one does not tell the story"
    return [("start", "A brand has ten lakh rupees to spend on creators. Most teams guess, by follower count. Spend It Right works it out."),
            ("brief", "We give it a brief in plain words. Sunscreen, for first-time buyers, through skincare, beauty and outdoor creators."),
            ("plan", f"We get a full plan. {W[t['creators']].capitalize()} creators, {W[t['posts']]} posts, and about {lk(t['expected'])} expected views, with a low and a high estimate."),
            ("why", "Every creator comes with evidence. Their latest results, the reasons, and any doubts."),
            ("argue", "Three agents built this, and you can hear them argue. One sees a strong forecast. One doubts the numbers. The planner rules, and the reason is on record."),
            ("fake", "Can we trust the numbers? Let's fake them. The auditor catches it, and the money moves away."),
            ("chat", "Now the manager changes a rule, just by asking. Back at least nine creators. The plan is rebuilt, inside every limit."),
            ("approve", "When it looks right, a person approves it. The plan is sealed, and nothing is spent without them."),
            ("replay", "Now, the part we are proudest of. These weeks have already happened. So we play them back, and race the plan against the most-followed creators, on real results."),
            ("debrief", f"{lk(x)} views, against {lk(y)}. And it tells the manager what to do differently next time."),
            ("record", f"Across {rec['campaigns']} test campaigns, it beat the most-followed plan {round(100 * rec['most']['wins'])} percent of the time. Spend It Right. Don't trust us. Replay it.")]


def speak(lines):
    ps = "Add-Type -AssemblyName System.Speech;$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;$s.SelectVoice('Microsoft Zira Desktop');$s.Rate=0;" + "".join(
        f"$s.SetOutputToWaveFile('{TMP / (k + '.wav')}');$s.Speak('{t.replace(chr(39), chr(39) * 2)}');" for k, t in lines) + "$s.Dispose()"
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
    def secs(k):
        with wave.open(str(TMP / f"{k}.wav")) as w: return w.getnframes() / w.getframerate()
    return {k: secs(k) for k, _ in lines}


def main():
    TMP.mkdir(exist_ok=True)
    for f in TMP.glob("*"): f.unlink()
    lines = script(); long = speak(lines); print({k: round(v, 1) for k, v in long.items()}, "total", round(sum(long.values()) + .5 * len(long), 1))
    frames, starts, last = [], {}, {"d": None}
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge"); c = b.new_context(viewport=dict(width=1536, height=784), device_scale_factor=1.25); g = c.new_page(); cdp = c.new_cdp_session(g)
        def got(e): last["d"] = e["data"]; cdp.send("Page.screencastFrameAck", dict(sessionId=e["sessionId"]))
        cdp.on("Page.screencastFrame", got)
        g.goto(URL); g.evaluate("localStorage.setItem('look','{\"mode\":\"light\",\"contrast\":0}')"); g.reload(); g.wait_for_selector(".shapes"); cdp.send("Page.startScreencast", dict(format="jpeg", quality=92, maxWidth=1920, maxHeight=980))
        import time
        g.add_init_script("addEventListener('DOMContentLoaded', () => { const s = document.createElement('style'); s.textContent = '.help~.two .card:first-child .nm{filter:blur(6px)}'; document.head.append(s); })")          # a doubt is not proof, so the name is blurred
        def roll(s):
            """Records s seconds. Frames are repeated where the browser is slower than the frame rate, so video time equals real time."""
            t0, n0 = time.time(), len(frames)
            while (gone := time.time() - t0) < s:
                g.wait_for_timeout(15)
                while last["d"] and len(frames) - n0 < min(time.time() - t0, s) * FPS: frames.append(last["d"])
            while last["d"] and len(frames) - n0 < round(s * FPS): frames.append(last["d"])
        idle = lambda: g.wait_for_function("document.getElementById('load').hidden", timeout=120_000)
        nav = lambda t: g.click(f".nav[data-t={t}]")
        ease = lambda sel, block="center": g.locator(sel).first.evaluate(f"e=>e.scrollIntoView({{behavior:'smooth',block:'{block}'}})")
        def scene(k, *acts):
            """Plays the actions spread over the narration of scene k."""
            starts[k] = len(frames) / FPS; n0 = len(frames); need = long[k] + .5
            for at, f in acts:
                roll(max(0, at * need - (len(frames) - n0) / FPS)); f()
            roll(max(0, need - (len(frames) - n0) / FPS))
        g.evaluate("sessionStorage.clear()"); g.reload(wait_until="commit"); roll(1.7)          # the logo draws itself
        g.wait_for_selector(".shapes"); scene("start")
        scene("brief", (.15, lambda: ease("#text", "start")), (.8, lambda: g.hover("[data-a=make]"))); g.click("[data-a=make]"); roll(1.6); g.wait_for_selector("text=Who to pay", timeout=120_000); idle()
        scene("plan", (.62, lambda: ease(".who", "start")))
        scene("why", (.05, lambda: g.click("summary >> nth=0")), (.2, lambda: ease(".more")))
        nav("agents"); idle(); g.evaluate("() => { window.Voice.debate = async (t, f) => { for (let i = 0; i < t.length; i++) { f(i); await new Promise(r => setTimeout(r, 1500)); } f(-1); }; }"); g.evaluate("""() => { const f = window.fetch; window.fetch = async (u, o) => { const r = await f(u, o); if (u !== '/api/debate') return r; const t = await r.text(), n = JSON.parse(t.trim().split('\\n').pop()).done?.name; return new Response(n ? t.replaceAll(n, 'this creator') : t, {headers: r.headers}); }; }""")          # the film does not name the person
        g.click("[data-a=argue]"); g.wait_for_selector("#stage .say"); idle(); scene("argue")          # paced for the film; in the app each line is spoken
        ease(".fake"); roll(.6); g.click("[data-a=tamper]"); roll(.8); idle(); ease(".fake"); scene("fake")
        nav("plan"); g.evaluate("document.getElementById('msg').value='';document.querySelector('.snack')?.remove()"); starts["chat"] = len(frames) / FPS; n0 = len(frames); g.click("#msg")
        for ch in "back at least nine creators": g.keyboard.type(ch); roll(.07)
        roll(.4); g.click("#send"); roll(1); g.wait_for_selector("text=Done: at least 9 creators", timeout=120_000); idle(); roll(max(.5, long["chat"] + .5 - (len(frames) - n0) / FPS))
        scene("approve", (.12, lambda: g.click("#float [data-a=approve]")), (.72, lambda: g.click("#yes"))); idle()
        nav("time"); roll(.5); g.click("[data-a=replay]"); g.wait_for_selector("#race", timeout=120_000); idle(); scene("replay")
        g.wait_for_selector("#debrief:not([hidden])", timeout=30_000); g.locator("#debrief .hero").evaluate("e=>e.scrollIntoView({behavior:'smooth',block:'start'})"); scene("debrief", (.6, lambda: g.locator("#debrief .list").evaluate("e=>e.scrollIntoView({behavior:'smooth',block:'center'})")))
        nav("record"); scene("record"); roll(.6); b.close()
    for i, d in enumerate(frames): (TMP / f"{i:05d}.jpg").write_bytes(base64.b64decode(d))
    stamp = lambda s: f"{int(s // 3600):02d}:{int(s % 3600 // 60):02d}:{int(s % 60):02d},{int(s % 1 * 1000):03d}"
    srt, n = [], 0
    for k, t in lines:                                    # captions of at most two short lines, timed by their share of the sentence
        words, parts = t.split(), [[]]
        for w in words:
            if len(" ".join(parts[-1] + [w])) > 88: parts.append([])
            parts[-1].append(w)
        at, size = starts[k], len(t)
        for q in parts:
            d = long[k] * len(" ".join(q)) / size; n += 1; srt.append(f"{n}\n{stamp(at)} --> {stamp(at + d)}\n{' '.join(q)}\n"); at += d
    (TMP / "c.srt").write_text("\n".join(srt), encoding="utf8")
    inp = [x for k, _ in lines for x in ("-i", f"{k}.wav")]
    mix = "".join(f"[{i + 1}:a]adelay={int(starts[k] * 1000)}:all=1[a{i}];" for i, (k, _) in enumerate(lines)) + "".join(f"[a{i}]" for i in range(len(lines))) + f"amix=inputs={len(lines)}:normalize=0,loudnorm=I=-16:TP=-1.5[a]"
    vid = "[0:v]scale=1920:980,pad=1920:1080:0:0:color=0x1c1b22,subtitles=c.srt:force_style='FontName=Segoe UI,FontSize=12,PrimaryColour=&H00FFFFFF,BorderStyle=1,Outline=0,Shadow=0,Alignment=2,MarginV=8'[v];"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", "%05d.jpg", *inp, "-filter_complex", vid + mix, "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(OUT)], cwd=TMP, check=True)
    (ROOT / "docs" / "video_script.md").write_text("# Demo video script\n\nThis is the narration in `reports/demo_video.mp4`. Record it in your own voices if you can.\n\n" + "\n".join(f"{i}. **{k.capitalize()}** ({starts[k]:.0f}s): {t}" for i, (k, t) in enumerate(lines, 1)) + "\n", encoding="utf8")
    print(OUT, round(len(frames) / FPS, 1), "seconds,", len(frames), "frames")


if __name__ == "__main__":
    main()
