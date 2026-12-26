"""python scripts/make_demo.py <running app> <folder> - an always-on copy of the app for a plain web host.

It asks the running app what a manager would ask, saves the true answers, and copies the page with a small player (web/src/demo.js)
that gives those answers back. Nothing is written by hand: every plan, reason and replay comes from the real system.
"""
import json, re, shutil, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOALS = {"sunscreen": None, "headset": None, "snack": None,
         "sunscreen-students": "We are launching a sunscreen for college students and we have 10 lakh.", "phone": "I want to promote a budget phone to students, 10 lakh",
         "dogs": "We sell dog treats and want young pet owners. We have 10 lakh.", "stroller": "We have a baby stroller to launch, 10 lakh", "earbuds": "Wireless earbuds for gym goers with 10 lakh",
         "yoga": "A yoga mat for beginners, 10 lakh", "maths": "Online maths tuition for school students, 10 lakh"}
ASK = ["Why this creator?", "Why not this creator?", "How sure is this?", "Who is risky?", "What are the limits?", "What would change the plan?", "Which creator is best?", "How much does it cost?", "Why these topics?", "What did you leave out?", "What can you do?"]


def main(app, out):
    def call(path, **body):
        r = urllib.request.Request(app + path, json.dumps(body).encode() if body else None, {"Content-Type": "application/json"})
        try: s = urllib.request.urlopen(r, timeout=300).read().decode()
        except urllib.error.HTTPError as e: return dict(error=json.loads(e.read()).get("detail", "Not possible."))
        x = json.loads(s.strip().splitlines()[-1])
        return dict(error=x["error"]) if "error" in x else x.get("done", x)

    def details(i, p, deep):
        """Everything a manager can open on this version of the plan."""
        lines, gone = p["lines"], p["rejected"]
        say = lambda m: call("/api/say", session=i, message=m)
        d = dict(plan=p, dial=call("/api/dial", session=i), without=call("/api/without", session=i), ask={}, debate={"": call("/api/debate", session=i, cid=None)}, tamper={})
        for m in [f"Why {x['name']}?" for x in lines] + [f"Why not {x['name']}?" for x in gone] + (ASK if deep else ASK[:5]):
            r = say(m)
            if "plan" in r and r["plan"]: call("/api/undo", session=i); continue          # a question must not change the plan
            d["ask"][m] = r
        for x in lines + gone[:4]: d["debate"][x["cid"]] = call("/api/debate", session=i, cid=x["cid"])
        for x in lines[:None if deep else 3]:
            for k in range(3): d["tamper"][f"{x['cid']}/{k}"] = call("/api/tamper", session=i, cid=x["cid"], kind=k)
        d["approve"] = call("/api/approve", session=i); d["replay"] = call("/api/replay", session=i)
        return d

    def goal(key):
        t = time.time(); start = dict(sample=key, budget=1_000_000) if GOALS[key] is None else dict(text=GOALS[key])
        first = call("/api/plan", **start)
        if "error" in first: raise SystemExit(f"{key}: {first['error']}")
        S = {"": details(first["id"], first, True)}
        nxt = call("/api/next", session=first["id"])
        if "error" not in nxt: S["next"] = details(nxt["id"], nxt, False); S[""]["next"] = "next"
        L = first["lines"]; n = max(len(L), first["limits"]["min_creators"]) + 2
        edges = ["Cut the budget to ₹6,00,000", "Cut the budget to ₹8,00,000", f"Back at least {n} creators"] + [f"Remove {x['name']}" for x in L[:4]] + [("risk", k) for k in range(5) if k != first["risk_level"]]

        def walk(path, todo, depth):
            for e in todo:
                i = call("/api/plan", **start)["id"]
                for q in path: call(*(("/api/risk",) if isinstance(q, tuple) else ("/api/say",)), session=i, **(dict(level=q[1]) if isinstance(q, tuple) else dict(message=q)))
                r = call("/api/risk", session=i, level=e[1]) if isinstance(e, tuple) else call("/api/say", session=i, message=e)
                if not r.get("plan") or not r["plan"].get("ok"): S.setdefault("|".join(map(label, path)), {}).setdefault("ask", {})[label(e)] = r; continue
                k = "|".join(map(label, [*path, e])); S[k] = dict(details(i, r["plan"], False), reply={a: b for a, b in r.items() if a != "plan"})
                if depth: walk([*path, e], [x for x in edges[:3] if x != e and not (x.startswith("Cut") and str(e).startswith("Cut"))][:1], depth - 1)
        label = lambda e: f"risk {e[1]}" if isinstance(e, tuple) else e
        walk([], edges, 1 if key in ("sunscreen", "sunscreen-students") else 0)
        (out / "data").mkdir(parents=True, exist_ok=True)
        (out / "data" / f"{key}.json").write_text(json.dumps(S, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
        print(f"{key}: {len(S)} versions, {time.time() - t:.0f} s", flush=True)

    with ThreadPoolExecutor(3) as pool: list(pool.map(goal, GOALS))
    info = call("/api/info"); info["dates"] = info["dates"][:1]
    (out / "data" / "start.json").write_text(json.dumps(dict(info=info, record=call("/api/record"), goals={k: v or info["samples"][k] for k, v in GOALS.items()}), ensure_ascii=False), encoding="utf8")


def page(out):
    """The same page, with addresses that work in any folder and the player in front."""
    shutil.copytree(ROOT / "web", out / "static", dirs_exist_ok=True, ignore=shutil.ignore_patterns("src", "sw.js", "index.html", "manifest.webmanifest", "node_modules"))
    shutil.copy(ROOT / "web" / "src" / "demo.js", out / "static" / "demo.js")
    h = (ROOT / "web" / "index.html").read_text(encoding="utf8").replace('"/static/', '"static/').replace('"/manifest', '"manifest').replace('<script src="static/material.js">', '<script src="static/demo.js"></script><script src="static/material.js">')
    (out / "index.html").write_text(h, encoding="utf8")
    m = (ROOT / "web" / "manifest.webmanifest").read_text(encoding="utf8").replace('"/static/', '"static/'); m = re.sub(r'"(start_url|scope|id)":\s*"/[^"]*"', r'"\1": "./"', m)
    (out / "manifest.webmanifest").write_text(m, encoding="utf8"); (out / ".nojekyll").write_text("")
    a = out / "static" / "app.js"; s = a.read_text(encoding="utf8").replace(". Creator names are made up", ". Recorded demo, creator names are made up").replace("'/static/", "'static/").replace("'serviceWorker' in navigator", "false"); a.write_text(s, encoding="utf8")


if __name__ == "__main__":
    out = Path(sys.argv[2])
    if "--page" not in sys.argv: main(sys.argv[1], out)
    page(out)
