"""python -m spendright.train dev|final - trains every agent without touching that split's test weeks."""
import sys, time
import joblib
from .auditor import Auditor
from .config import *
from .engine import Engine, Fusion
from .intel import Intel
from .store import load
from .text import TextIndex
from .trends import TrendScout


def main(name, parts=("intel", "text", "trends", "auditor", "fusion")):
    split, st, t0 = SPLITS[name], load(), time.time()
    (WORK / "models").mkdir(parents=True, exist_ok=True)
    log = lambda *a: print(f"[{time.time() - t0:5.0f}s]", *a, flush=True)
    seen = [int(c) for c in st.cids if not st.C[int(c)]["unseen"]]
    if "intel" in parts:
        Intel().fit(st, split, log).save(split); log("Influencer Intel saved")
    if "text" in parts:
        TextIndex().build(st, seen, split.test_start).save(split); log("text index saved")
    if "trends" in parts:
        TrendScout().fit(st, TextIndex.load(split), split).save(split); log("Trend Scout saved")
    if "auditor" in parts:
        Auditor().fit(st, TextIndex.load(split), split).save(split); log("Campaign Auditor saved")
    if "fusion" in parts:
        eng = Engine(st, split, (TextIndex.load(split), Intel.load(split), TrendScout.load(split), Auditor.load(split), Fusion()))
        f = eng.fusion.fit(eng, split)
        joblib.dump(f, WORK / "models" / f"fusion_{split.name}.joblib"); log(f"fusion: beta {f.beta:.4f} (se {f.beta_se:.4f}), scale {f.scale:.3f}")


if __name__ == "__main__":
    main(sys.argv[1], tuple(sys.argv[2].split(",")) if len(sys.argv) > 2 else ("intel", "text", "trends", "auditor", "fusion"))
