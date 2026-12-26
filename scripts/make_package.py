"""Builds the round 1 ZIP: python scripts/make_package.py dev|final. Run make_report.py, make_slides.py and make_video.py first."""
import json, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
S = sys.argv[1] if len(sys.argv) > 1 else "dev"
LIVE = sys.argv[2] if len(sys.argv) > 2 else None          # a public address of the prototype, if there is one
git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def main():
    assert not git("status", "--porcelain"), "commit everything first, so that the package matches the repository"
    head, url = git("rev-parse", "HEAD"), git("remote", "get-url", "origin").removesuffix(".git")
    assert head == git("rev-parse", "origin/main"), "push first, so that judges can open this commit"
    frozen = json.loads((ROOT / "FREEZE.json").read_text(encoding="utf8")) if (ROOT / "FREEZE.json").exists() else None
    link = f"Spend It Right\nEnCode 2027, Udgam, IIT Guwahati\n\nRepository: {url}\nCommit: {head}\n" + ("" if frozen else "\nRehearsal version: the final test has not been run yet.\n")
    live = (f"Live prototype: {LIVE}\nIt is always on and needs no account. It replays plans, answers and results recorded from the real system for a set of goals.\n\n" if LIVE else "") + """To run the full app, which plans any goal, on your own computer (Windows, Python 3.13, 16 GB of memory):

1. Get the code:            git clone """ + url + """
2. Follow "Set up" in README.md, including Ollama and the model qwen3.5:4b.
3. Build data and models:   python scripts/reproduce.py dev
4. Start the app:           python -m spendright.server
5. Open:                    http://127.0.0.1:8000

The dataset is 3.6 GB and is downloaded by step 3. If the language model is not running, the app still works with written rules.
The demo video shows one brief from input to approved plan.
"""
    files = {"presentation.pdf": ROOT / "reports" / f"presentation_{S}.pdf", "report.pdf": ROOT / "reports" / f"report_{S}.pdf", "demo_video.mp4": next(f for f in (ROOT / "dist" / "Spend-It-Right-Final.mp4", ROOT / "reports" / "demo_video.mp4") if f.exists())}
    out = ROOT / "dist" / f"Spend_It_Right_round1_{S}.zip"
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("github_link.txt", link); z.writestr("live_prototype.txt", live)
        for n, f in files.items(): z.write(f, n)
        for f in git("ls-files", "spendright", "web", "scripts", "tests", "docs", "README.md", "requirements.txt").splitlines():
            if f not in ("docs/pitch.md", "docs/video_script.md"): z.write(ROOT / f.strip('"'), f"prototype/{f}")
    print(out, round(out.stat().st_size / 1e6, 1), "MB")
    for i in zipfile.ZipFile(out).infolist():
        if not i.filename.startswith("prototype/"): print("  ", i.filename, i.file_size)


if __name__ == "__main__":
    main()
