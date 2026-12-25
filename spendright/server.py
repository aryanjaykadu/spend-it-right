"""python -m spendright.server [dev|final] - the web app on http://127.0.0.1:8000"""
import json, os, queue, sys, threading, traceback
from dataclasses import replace
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from .brief import SAMPLES
from .campaigns import PRODUCTS
from .config import *
from .engine import Engine
from .service import Session
from .store import load, unlocked

# Until the Day 12 freeze the app runs on rehearsal dates, whose outcomes are open. After it, on the real test dates.
SPLIT = SPLITS[os.environ.get("SPENDRIGHT_SPLIT", "final" if unlocked() else "dev")]
app = FastAPI(title="Spend It Right")
app.mount("/static", StaticFiles(directory=ROOT / "web"), name="static")
state, sessions, lock = {}, {}, threading.Lock()


def engine():
    if "eng" not in state:
        # Every plan uses only what was known before its date. Outcomes are read only by the replay.
        state["eng"] = Engine(load(include_final_test=SPLIT.name == "final" and unlocked()), SPLIT)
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
    cid: int = 0
    kind: int = Field(0, ge=0, le=2)


def stream(work):
    """Run work(note) in a thread and send its progress notes, then its result, one JSON object per line."""
    q = queue.Queue()

    def run():
        try:
            with lock:
                q.put(dict(done=work(lambda s: q.put(dict(step=s)))))
        except ValueError as e:
            q.put(dict(error=str(e)))
        except Exception:
            traceback.print_exc()
            q.put(dict(error="Something went wrong while planning. The details are in the server window."))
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


@app.get("/api/info")
def info():
    last = engine().store.last_day
    dates = [dict(date=iso(d), ends=iso(d + 27), replay=d + 27 <= last) for d in SPLIT.plan_dates]
    return dict(creators=len(engine().people), posts=int(np.isin(engine().store.cid, engine().people).sum()), dates=dates, budget=BUDGET,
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
    return dict(plan=s.result, sealed=dict(approved=s.approved, seal=s.seal, can_replay=s.result["can_replay"]) if s.approved else None)


@app.post("/api/say")
def say(p: SayIn):
    s = find(p)
    return stream(lambda note: s.say(p.message, note))


@app.post("/api/approve")
def approve(p: SayIn):
    s = find(p)
    if not s.result or not s.result["ok"]: raise HTTPException(409, "There is no valid plan to approve.")
    return s.approve()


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
    if len(sys.argv) > 1: SPLIT = SPLITS[sys.argv[1]]
    print("Loading data and models (about half a minute)...", flush=True)
    engine()
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", 8000)), log_level="warning")


if __name__ == "__main__":
    main()
