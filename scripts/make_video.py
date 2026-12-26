"""Records the demo video from the running app: python scripts/make_video.py. Needs the server running, Microsoft Edge, ffmpeg and Windows speech.

Figures in the narration come from a live run of the same steps, so the words always match the screen.
Use --silent to time captions for a human voiceover without Windows speech.
Slow waits for the language model are cut out of the recording.
"""
import base64, json, subprocess, sys, urllib.request, wave
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from spendright.config import DATA
OUT, URL, FPS = ROOT / "reports" / "demo_video.mp4", "http://127.0.0.1:8000", 20


def api(path, **body):
    r = urllib.request.urlopen(urllib.request.Request(URL + path, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=200).read().decode()
    rows = [json.loads(x) for x in r.splitlines()]
    return next((x["done"] for x in rows if "done" in x), rows[-1])


lk = lambda n: f"{n / 1e7:.1f} crore" if n >= 1e7 else f"{n / 1e5:.0f} lakh"
W = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()


def script():
    p = api("/api/plan", sample="sunscreen", budget=1_000_000)
    f = api("/api/tamper", session=p["id"], cid=p["lines"][0]["cid"], kind=0)
    a = api("/api/say", session=p["id"], message="back at least nine creators")
    assert a["plan"] and a["plan"]["ok"]
    api("/api/approve", session=p["id"])
    r = api("/api/replay", session=p["id"])
    rec = json.loads(urllib.request.urlopen(URL + "/api/record").read()); t = p["total"]; x, y = r["race"][0]["total"], r["race"][1]["total"]
    result = "The auditor flags the change." if f["caught"] else "This time, the auditor misses the change."
    return [("start", "You have ten lakh rupees to launch a product. Which creators would you pay, and how would you know if you chose well?"),
            ("brief", "Here is our brief. Launch a sunscreen for first-time buyers through skincare, beauty and outdoor creators."),
            ("plan", f"Spend It Right recommends {W[t['creators']]} creators and {W[t['posts']]} posts. It forecasts about {lk(t['expected'])} views and shows a range around that estimate."),
            ("why", "Open a recommendation to see the evidence behind it. We use aliases here to protect creators."),
            ("argue", "The three agents compare recent performance, topic trends and warning signs. The planner records the decision, so the manager can question it."),
            ("fake", f"Now we simulate a spike in views. {result} A warning is a reason to investigate, never proof."),
            ("chat", "The manager asks for at least nine creators. Watch the list change while the budget stays the same."),
            ("approve", "Once the manager approves, the app seals a copy of the plan for comparison."),
            ("replay", "The Time Machine plays back the next twenty-eight days of real posts. How did our choices compare with paying the most-followed creators?"),
            ("debrief", f"Our plan earned about {lk(x)} views, against {lk(y)}. The debrief shows what to change next time."),
            ("record", f"Across {rec['campaigns']} rehearsal campaigns, we beat follower count {round(100 * rec['most']['wins'])} percent of the time. The advantage over our simpler planner is still uncertain.")]


def hide_names(page):
    """Replace names in the recording only, including selectors, explanations and debate lines."""
    aliases = {}

    def collect(obj):
        if isinstance(obj, dict):
            if obj.get("name") and "cid" in obj:
                aliases.setdefault(obj["name"], f"Creator {len(aliases) + 1:02d}")
            for v in obj.values(): collect(v)
        elif isinstance(obj, list):
            for v in obj: collect(v)

    def mask(obj):
        if isinstance(obj, list): return [mask(x) for x in obj]
        if isinstance(obj, dict): return {k: mask(v) for k, v in obj.items()}
        if isinstance(obj, str):
            if obj in aliases: return aliases[obj]
            for name in sorted(aliases, key=len, reverse=True):
                if len(name) > 3: obj = obj.replace(name, aliases[name])
        return obj

    def intercept(route):
        response = route.fetch(timeout=200_000)
        rows = [json.loads(line) for line in response.text().splitlines() if line.strip()]
        collect(rows)
        body = "".join(json.dumps(mask(row)) + "\n" for row in rows)
        route.fulfill(response=response, body=body)

    page.route("**/api/**", intercept)


def speak(lines, TMP):
    ps = "Add-Type -AssemblyName System.Speech;$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;$s.SelectVoice('Microsoft Zira Desktop');$s.Rate=0;" + "".join(
        f"$s.SetOutputToWaveFile('{TMP / (k + '.wav')}');$s.Speak('{t.replace(chr(39), chr(39) * 2)}');" for k, t in lines) + "$s.Dispose()"
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
    def secs(k):
        with wave.open(str(TMP / f"{k}.wav")) as w: return w.getnframes() / w.getframerate()
    return {k: secs(k) for k, _ in lines}


def record(TMP, silent):
    lines = script()
    long = {k: max(5, len(t.split()) / 2.35) for k, t in lines} if silent else speak(lines, TMP)
    print("Scene durations", {k: round(v, 1) for k, v in long.items()}, flush=True)
    pictures = TMP / "pictures"
    pictures.mkdir()
    frames, starts, last = [], {}, {"d": None}
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge"); c = b.new_context(viewport=dict(width=1536, height=784), device_scale_factor=1.25); g = c.new_page(); cdp = c.new_cdp_session(g)
        def got(e): last["d"] = e["data"]; cdp.send("Page.screencastFrameAck", dict(sessionId=e["sessionId"]))
        cdp.on("Page.screencastFrame", got)
        hide_names(g)
        g.goto(URL); g.evaluate("localStorage.setItem('look','{\"mode\":\"light\",\"contrast\":0}')"); g.reload(); g.wait_for_selector(".shapes"); cdp.send("Page.startScreencast", dict(format="jpeg", quality=92, maxWidth=1920, maxHeight=980))
        import time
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
        assert g.locator(".who .nm").first.inner_text().startswith("Creator ")
        g.evaluate("document.getElementById('main').scrollTop = 0")
        g.wait_for_timeout(700)
        g.screenshot(path=pictures / "plan.png")
        nav("agents"); idle(); g.evaluate("() => { window.Voice.debate = async (t, f) => { for (let i = 0; i < t.length; i++) { f(i); await new Promise(r => setTimeout(r, 1500)); } f(-1); }; }")
        g.click("[data-a=argue]"); g.wait_for_selector("#stage .say"); idle(); scene("argue")          # paced for the film; in the app each line is spoken
        ease(".fake"); roll(.6); g.click("[data-a=tamper]"); roll(.8); idle(); ease(".fake"); scene("fake")
        g.screenshot(path=pictures / "fake it.png")
        nav("plan"); g.evaluate("document.getElementById('msg').value='';document.querySelector('.snack')?.remove()"); starts["chat"] = len(frames) / FPS; n0 = len(frames); g.click("#msg")
        for ch in "back at least nine creators": g.keyboard.type(ch); roll(.07)
        roll(.4); g.click("#send"); roll(1); g.wait_for_selector("text=Done: at least 9 creators", timeout=120_000); idle(); roll(max(.5, long["chat"] + .5 - (len(frames) - n0) / FPS))
        scene("approve", (.12, lambda: g.click("#float [data-a=approve]")), (.72, lambda: g.click("#yes"))); idle()
        nav("time"); roll(.5); g.click("[data-a=replay]"); g.wait_for_selector("#race", timeout=120_000); idle(); scene("replay")
        g.wait_for_selector("#debrief:not([hidden])", timeout=30_000); g.locator("#debrief .hero").evaluate("e=>e.scrollIntoView({behavior:'smooth',block:'start'})"); scene("debrief", (.6, lambda: g.locator("#debrief .list").evaluate("e=>e.scrollIntoView({behavior:'smooth',block:'center'})")))
        g.locator("#debrief .hero").evaluate("e=>e.scrollIntoView({block:'start'})")
        g.wait_for_timeout(700)
        g.screenshot(path=pictures / "debrief.png")
        nav("record"); scene("record"); roll(.6); b.close()
    if not frames or len(frames) > 120 * FPS: raise ValueError("Demo must run for at most two minutes")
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
    voice = ROOT / "dist" / "voiceover"
    voice.mkdir(parents=True, exist_ok=True)
    demo = TMP / "demo.mp4"
    audio = [] if silent else ["-map", "[a]", "-c:a", "aac", "-b:a", "160k"]
    graph = vid.rstrip(";") if silent else vid + mix
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", "%05d.jpg",
                    *([] if silent else inp), "-filter_complex", graph, "-map", "[v]", *audio, "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart", str(demo)], cwd=TMP, check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(demo), "-map", "0:v:0", "-c:v", "copy",
                    "-an", "-movflags", "+faststart", str(voice / "video_without_voice.mp4")], check=True)
    import shutil
    shutil.copyfile(demo, OUT)
    for shot in pictures.glob("*.png"): shutil.copyfile(shot, OUT.parent / "pictures" / shot.name)
    cues = [(stamp(starts[k])[3:10].replace(",", "."), k.capitalize(), t) for k, t in lines]
    (ROOT / "docs" / "video_script.md").write_text("# Demo video script\n\nStart the recording with the video. Read each line at its cue.\n\n" +
        "\n\n".join(f"**{time} · {name}**\n\n{text}" for time, name, text in cues) + "\n", encoding="utf8")
    (voice / "script.txt").write_text("VOICEOVER SCRIPT\n\nStart recording at 00:00. Wait for each cue.\n\n" +
        "\n\n".join(f"{time}  {name}\n{text}" for time, name, text in cues) + "\n", encoding="utf8")
    print(OUT, round(len(frames) / FPS, 1), "seconds,", len(frames), "frames")


if __name__ == "__main__":
    with TemporaryDirectory(dir=DATA) as folder:
        record(Path(folder), "--silent" in sys.argv)
