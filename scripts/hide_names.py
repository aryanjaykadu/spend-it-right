"""python scripts/hide_names.py - replaces creators' names inside the titles kept in reports/*.json. Run it after every evaluation."""
import re, sys
from pathlib import Path
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from spendright.config import REPORTS, WORK

names = sorted({n.strip() for n in pl.read_parquet(WORK / "creators.parquet")["name"].to_list() if n and (len(n) >= 9 or " " in n.strip() and len(n) >= 6)}, key=len, reverse=True)
for f in REPORTS.glob("*.json"):
    s = f.read_text(encoding="utf8")
    t = re.sub(r'("title": ")((?:[^"\\]|\\.)*)"', lambda m: m.group(1) + hide(m.group(2)) + '"', s) if (hide := lambda x: next((hide(re.sub(rf"(?i)(?<!\w){re.escape(n)}(?!\w)", "[creator]", x)) for n in names if re.search(rf"(?i)(?<!\w){re.escape(n)}(?!\w)", x)), x)) else s
    if t != s: f.write_text(t, encoding="utf8"); print("names hidden in", f.name)
