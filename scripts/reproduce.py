"""One command for the main results: python scripts/reproduce.py [dev|final]

Downloads the data (about 3.6 GB), builds the tables, trains every agent and runs every test in the appendix.
'final' needs the Day 12 freeze (scripts/freeze.py) before the last step.
"""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from spendright.config import RAW, WORK

split = sys.argv[1] if len(sys.argv) > 1 else "dev"
run = lambda *a: (print("\n>>", *a, flush=True), subprocess.run([sys.executable, "-u", *a], cwd=ROOT, check=True))

if not (WORK / "stats.json").exists():
    run("scripts/download_data.py")
    run("-m", "spendright.build")
if not (ROOT / "docs" / "company_channels.txt").exists():
    run("-m", "spendright.companies")            # about 35 minutes with the local language model
for name in dict.fromkeys(("dev", split)):       # the 105 campaigns always use the rehearsal models
  if not (WORK / "models" / f"fusion_{name}.joblib").exists():
    run("-m", "spendright.train", name)
run("-m", "pytest", "-q", "tests")
for part in ("intel", "trends", "auditor", "plan", "llm"):      # one process each, so that memory is freed in between
    run("-m", "spendright.evaluate", split, part)
run("-m", "spendright.campaigns", "prepare")
run("-m", "spendright.campaigns")
run("-m", "spendright.policy")
