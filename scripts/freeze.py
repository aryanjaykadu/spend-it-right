"""Day 12: record the commit that the final test will run on, and unlock the final 8 weeks.

Refuses to run with uncommitted changes. After this, do not change any code or model:
training on, or tuning to, the final test data means disqualification.
"""
import hashlib, json, subprocess, sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from spendright.config import ROOT, WORK

git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def main():
    if (ROOT / "FREEZE.json").exists():
        sys.exit("Already frozen: " + (ROOT / "FREEZE.json").read_text())
    try:
        dirty, commit = git("status", "--porcelain"), git("rev-parse", "HEAD")
    except (subprocess.CalledProcessError, FileNotFoundError):
        sys.exit("This folder has no git commit yet. Commit your code first.")
    if dirty:
        sys.exit("Commit these changes first:\n" + dirty)
    models = sorted((WORK / "models").glob("*_final.joblib"))
    if len(models) < 5:
        sys.exit("Train the final models first: python -m spendright.train final")
    if "--yes" not in sys.argv:
        sys.exit(f"This unlocks the final test for commit {commit}. Submit that commit ID first, then run again with --yes.")
    rec = dict(commit=commit, frozen=datetime.now().isoformat(timespec="seconds"), models={m.name: hashlib.sha256(m.read_bytes()).hexdigest() for m in models})
    (ROOT / "FREEZE.json").write_text(json.dumps(rec, indent=1))
    print("Frozen at", commit, "\nNow run: python -m spendright.evaluate final")


if __name__ == "__main__":
    main()
