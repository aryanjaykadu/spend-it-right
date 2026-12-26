"""python -m spendright.server [dev|final] [--phone|--public] - the web app on http://127.0.0.1:8000

--phone also opens it to phones on the same Wi-Fi, behind a key that changes at every start. Without it, only this computer can connect.
Creators have made-up names and no links to their videos. Add --names to see the real ones on your own computer; never use that for anything you publish.
--public is for a tunnel that shows the app on the internet: no key, and a limit on waiting visitors.
"""
import json, os, queue, re, secrets, socket, sys, threading, traceback
from dataclasses import replace
import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel, Field
from .brief import SAMPLES
from .campaigns import PRODUCTS
from .config import *
from .debate import debate, spoken
from .engine import Engine
from .service import Session
from .store import load, unlocked

# Until the Day 12 freeze the app runs on rehearsal dates, whose outcomes are open. After it, on the real test dates.
SPLIT = SPLITS[os.environ.get("SPENDRIGHT_SPLIT", "final" if unlocked() else "dev")]
app = FastAPI(title="Spend It Right")
app.mount("/static", StaticFiles(directory=ROOT / "web"), name="static")
state, sessions, lock = {}, {}, threading.Lock()
KEY = secrets.token_hex(4)
HIDE = "--names" not in sys.argv or "--public" in sys.argv
PUBLIC, waiting, WAITING = "--public" in sys.argv, threading.Semaphore(6), "Several people are using the demo right now. Please try again in a minute."


@app.middleware("http")
async def guard(req: Request, go):
    """Other devices need the key once; it is then kept in a cookie."""
    if not PUBLIC and req.client and req.client.host not in ("127.0.0.1", "::1", "testclient"):
        if secrets.compare_digest(req.query_params.get("key", ""), KEY):
            r = RedirectResponse("/"); r.set_cookie("key", KEY, httponly=True, samesite="strict", max_age=86400); return r
        if not secrets.compare_digest(req.cookies.get("key", ""), KEY):
            return HTMLResponse("<!doctype html><meta name=viewport content='width=device-width'><p style='font:18px system-ui;padding:24px'>Open the full address shown in the server window, including the key.</p>", 403)
    r = await go(req)
    if not req.url.path.startswith("/api"): r.headers["Cache-Control"] = "no-cache"          # a new version is picked up at once
    return r


def address():
    """This computer's address on the local network. No data is sent."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try: s.connect(("192.0.2.1", 9)); return s.getsockname()[0]
        except OSError: return None


def disguise(store):
    """Made-up names, because an auditor's doubt must not stand next to a real person's name. The same creator always gets the same name."""
    first = "Amber Azure Birch Bronze Cedar Cobalt Copper Coral Crimson Crystal Ebony Emerald Flint Garnet Golden Granite Hazel Hickory Indigo Ivory Jasper Juniper Lilac Linen Maple Marble Mauve Olive Onyx Opal Pearl Pewter Quartz Russet Saffron Sage Scarlet Sepia Sienna Silver Slate Tawny Teal Thistle Topaz Umber Velvet Violet Walnut Willow Agate Alder Almond Apricot Ashen Basil Blossom Bramble Breezy Bright Brisk Cherry Chestnut Cinnamon Citrus Clover Cosmic Dapper Dusky Fern Frosty Gentle Ginger Glacier Harbour Heather Humble Jolly Lively Lucky Lunar Mango Meadow Mellow Merry Mighty Misty Noble Nutmeg Paprika Pebble Pepper Plucky Polar Rapid Rocky Rowan Rustic Sandy Snowy Solar Spruce Sunny Swift Velour Vivid Wandering Witty".split()
    last = "Avocet Badger Bison Bittern Condor Cormorant Crane Curlew Dormouse Dunlin Egret Eider Falcon Ferret Finch Gannet Gecko Gibbon Godwit Grebe Heron Hoopoe Ibex Ibis Jackal Jackdaw Kestrel Kite Lapwing Lemur Linnet Lynx Magpie Marmot Marten Merlin Mongoose Moorhen Narwhal Newt Ocelot Osprey Otter Pangolin Partridge Pelican Petrel Pipit Plover Polecat Puffin Quail Quokka Raven Redshank Robin Sandpiper Serval Shrike Siskin Skylark Starling Stoat Stork Tamarin Tapir Tern Turnstone Whimbrel Toucan Vole Wagtail Walrus Warbler Weasel Wigeon Wombat Woodcock Wren Yak".split()
    pairs = [f"{a} {b}" for a in first for b in last]
    for c, i in zip(sorted(store.C), np.random.default_rng(SEED).permutation(len(pairs))):
        r = store.C[c]; r["real"], r["name"] = r["name"], pairs[i]
    store.video = None
    return store


def veil(x):
    """Creators often write their own name in a title. It is replaced there too. Models still read the real titles."""
    if not HIDE or "eng" not in state: return x
    C, found = state["eng"].store.C, {}

    def look(v):
        if isinstance(v, dict):
            if isinstance(v.get("cid"), int) and v["cid"] in C: r = C[v["cid"]]; found[r.get("real", "")] = r["name"]
            for y in v.values(): look(y)
        elif isinstance(v, (list, tuple)):
            for y in v: look(y)
    look(x)
    found = {k.lower(): v for k, v in found.items() if len(k) >= 9 or " " in k and len(k) >= 5}
    if not found: return x
    find_ = re.compile("|".join(re.escape(k) for k in sorted(found, key=len, reverse=True)), re.I)

    def swap(v):
        if isinstance(v, str): return find_.sub(lambda m: found.get(m.group(0).lower(), "this creator"), v)
        if isinstance(v, dict): return {k: swap(y) for k, y in v.items()}
        return [swap(y) for y in v] if isinstance(v, (list, tuple)) else v
    return swap(x)


def engine():
    if "eng" not in state:
        # Every plan uses only what was known before its date. Outcomes are read only by the replay.
        st = load(include_final_test=SPLIT.name == "final" and unlocked())
        state["eng"] = Engine(disguise(st) if HIDE else st, SPLIT)
        state["eng"].day_view(SPLIT.test_start)
    return state["eng"]


class PlanIn(BaseModel):
    text: str = Field("", max_length=3000)
    sample: str | None = None
    budget: int | None = Field(None, ge=1000, le=10 ** 9)
    date: str | None = None


class SayIn(BaseModel):
    session: str
    message: str = Field("", max_length=1000)
    level: int = Field(1, ge=0, le=4)
    cid: int | None = 0
    voice: bool = False
    kind: int = Field(0, ge=0, le=2)


def stream(work):
    """Run work(note) in a thread and send its progress notes, then its result, one JSON object per line."""
    if PUBLIC and not waiting.acquire(blocking=False): raise HTTPException(503, WAITING)
    q = queue.Queue()

    def run():
        try:
            with lock:
                q.put(dict(done=veil(work(lambda s: q.put(dict(step=s))))))
        except ValueError as e:
            q.put(dict(error=str(e)))
        except Exception:
            traceback.print_exc()
            q.put(dict(error="Something went wrong while planning. The details are in the server window."))
        finally:
            if PUBLIC: waiting.release()
        q.put(None)
    threading.Thread(target=run, daemon=True).start()

    def lines():
        while (x := q.get()) is not None:
            yield json.dumps(x, ensure_ascii=False) + "\n"
    return StreamingResponse(lines(), media_type="application/x-ndjson")


def keep(s, r):
    sessions[s.id] = s
    while len(sessions) > 50: sessions.pop(next(iter(sessions)))
    return r


def find(p):
    s = sessions.get(p.session)
    if not s: raise HTTPException(404, "This plan has expired. Make a new one.")
    return s


@app.get("/")
def home():
    return FileResponse(ROOT / "web" / "index.html")


@app.get("/manifest.webmanifest")
def manifest():
    return FileResponse(ROOT / "web" / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/sw.js")
def worker():
    return FileResponse(ROOT / "web" / "sw.js", media_type="text/javascript")


@app.get("/api/info")
def info():
    last = engine().store.last_day
    dates = [dict(date=iso(d), ends=iso(d + 27), replay=d + 27 <= last) for d in SPLIT.plan_dates]
    return dict(public=HIDE, creators=len(engine().people), posts=int(np.isin(engine().store.cid, engine().people).sum()), dates=dates, budget=BUDGET,
                samples={k: f"{b.brand}. Goal: {b.goal.lower()}. Audience: {b.audience.lower()}, interested in {', '.join(b.topics)}. Avoid {', '.join(b.avoid)}." for k, b in SAMPLES.items()})


@app.post("/api/plan")
def make(p: PlanIn):
    def work(note):
        d = day(p.date) if p.date in [iso(x) for x in SPLIT.plan_dates] else SPLIT.test_start
        s = Session(engine(), d)
        note("Reading the brief")
        if p.sample in SAMPLES: s.brief = SAMPLES[p.sample]
        elif p.text.strip(): s.read(p.text)
        else: raise ValueError("Write a short brief first.")
        if p.budget: s.limits = replace(s.limits, budget=max(p.budget - s.aside, 5_000))
        r = s.build(note)
        return keep(s, r)
    return stream(work)


@app.get("/api/session/{sid}")
def session(sid: str):
    """The current plan again, so that refreshing the page loses nothing."""
    s = sessions.get(sid)
    if not s or not s.result: raise HTTPException(404, "This plan has expired. Make a new one.")
    return veil(dict(plan=s.result, sealed=dict(approved=s.approved, seal=s.seal, can_replay=s.result["can_replay"]) if s.approved else None))


@app.post("/api/say")
def say(p: SayIn):
    s = find(p)
    return stream(lambda note: spoken(s, p.message, note) if p.voice else s.say(p.message, note))


@app.post("/api/debate")
def argue(p: SayIn):
    s = find(p)
    return stream(lambda note: debate(s, p.cid))


@app.post("/api/approve")
def approve(p: SayIn):
    s = find(p)
    if not s.result or not s.result["ok"]: raise HTTPException(409, "There is no valid plan to approve.")
    return veil(s.approve())


@app.post("/api/without")
def without(p: SayIn):
    s = find(p)
    return stream(lambda note: s.without())


@app.post("/api/dial")
def dial(p: SayIn):
    s = find(p)
    return stream(lambda note: s.dial())


@app.post("/api/risk")
def risk(p: SayIn):
    s = find(p)
    return stream(lambda note: s.set_risk(p.level, note))


@app.post("/api/undo")
def undo(p: SayIn):
    s = find(p)
    return stream(s.undo)


@app.post("/api/tamper")
def tamper(p: SayIn):
    s = find(p)
    return stream(lambda note: s.tamper(p.cid, p.kind, note))


@app.post("/api/replay")
def replay(p: SayIn):
    s = find(p)
    return stream(s.run_replay)


@app.post("/api/next")
def follow(p: SayIn):
    s = find(p)
    return stream(lambda note: keep(*s.follow_up(note)))


@app.get("/api/record")
def record():
    f = REPORTS / "dev_campaigns.json"
    if not f.exists(): return dict(ok=False)
    both = json.loads(f.read_text(encoding="utf8")); r = both["rehearsal"]
    return dict(ok=True, campaigns=r["campaigns"], briefs=r["briefs"], inside=r["inside"], tuning=both["tuning"]["own"], own=r["own"], most=r["most"], per_brief={PRODUCTS[k].brand: v for k, v in r["per_brief"].items()})


def main():
    global SPLIT
    import uvicorn
    phone, args = "--phone" in sys.argv, [a for a in sys.argv[1:] if not a.startswith("--")]
    if args: SPLIT = SPLITS[args[0]]
    print("Loading data and models (about half a minute)...", flush=True)
    engine()
    port = int(os.environ.get("PORT", 8000))
    print(f"Open http://127.0.0.1:{port}", flush=True)
    if phone and (ip := address()): print(f"On a phone on the same Wi-Fi: http://{ip}:{port}/?key={KEY}", flush=True)
    uvicorn.run(app, host="0.0.0.0" if phone else "127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
