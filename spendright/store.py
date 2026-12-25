"""Loading the clean tables, with the lock on the final test."""
import json
from functools import cached_property, lru_cache
import numpy as np
import polars as pl
from .config import *

LOCK = ROOT / "FREEZE.json"


class FinalTestLocked(RuntimeError):
    pass


def from_histories(store, hists):
    """A small store holding the given histories (possibly tampered with). Text still comes from the original index."""
    cids = [h["cid"] for h in hists]
    P = pl.concat([pl.DataFrame(dict(cid=np.full(len(h["day"]), h["cid"]), day=h["day"], views=h["views"], likes=h["likes"], duration=h["dur"], src=h["src"], category=[str(x) for x in h["cat"]])) for h in hists])
    P = P.with_columns(pl.lit("").alias("title"), pl.lit("").alias("tags")).sort("cid", "day", maintain_order=True)
    return Store(store.creators.filter(pl.col("cid").is_in(cids)), P, store.weekly.filter(pl.col("cid").is_in(cids)))


def company_list():
    """Channels run by companies, kept as text with the code so that it is frozen and shared with it."""
    f = ROOT / "docs" / "company_channels.txt"
    return set(f.read_text(encoding="utf8").split()) if f.exists() else set()


def check_freeze():
    """The final weeks open only for the exact code and models that were frozen."""
    import hashlib, subprocess
    rec = json.loads(LOCK.read_text())
    changed = subprocess.run(["git", "diff", "--name-only", rec["commit"], "--", "spendright", "docs/company_channels.txt", "docs/unseen_creators.txt"], cwd=ROOT, capture_output=True, text=True)
    if changed.returncode or changed.stdout.strip():
        raise FinalTestLocked("The code differs from the frozen commit: " + (changed.stdout or changed.stderr).strip())
    for n, h in rec["models"].items():
        if hashlib.sha256((WORK / "models" / n).read_bytes()).hexdigest() != h:
            raise FinalTestLocked(f"The model {n} differs from the frozen one.")


def unlocked():
    return LOCK.exists() and bool(json.loads(LOCK.read_text()).get("commit"))


class Store:
    """Posts sorted by creator and day, held as arrays, with a slice per creator."""

    def __init__(self, creators, posts, weekly, tags=None):
        self.creators = creators
        self.C = {r["cid"]: dict(r, name=r["name"].replace("\ufffd", "").strip() or r["name"]) for r in creators.iter_rows(named=True)}
        self.cids = np.array(sorted(self.C))
        self.weekly = weekly
        self.cid = posts["cid"].to_numpy()
        self.day = posts["day"].to_numpy().astype(np.int64)
        self.views = posts["views"].to_numpy().astype(np.float64)
        self.likes = posts["likes"].to_numpy().astype(np.float64)
        self.duration = posts["duration"].to_numpy().astype(np.float64)
        self.title = posts["title"].to_list()
        self._tags = tags or posts["tags"].to_list      # only training reads tags, so they are fetched when first asked for
        self.video = posts["video"].clone() if "video" in posts.columns else None
        names = {}
        self.category = [names.setdefault(x, x) for x in posts["category"].to_list()]      # one copy of each name
        self.src = posts["src"].to_numpy() if "src" in posts.columns else np.arange(len(posts))   # row in the text index
        self.start = {int(c): int(i) for c, i in zip(*np.unique(self.cid, return_index=True))}
        ends = np.searchsorted(self.cid, self.cids, side="right")
        self.end = {int(c): int(e) for c, e in zip(self.cids, ends)}
        self.last_day = int(self.day.max()) if len(self.day) else 0
        self.w = {int(k[0]): (g["day"].to_numpy(), g["views"].to_numpy(), g["subs"].to_numpy())
                  for k, g in weekly.group_by("cid")}

    @cached_property
    def tags(self):
        return self._tags()

    def span(self, cid):
        return slice(self.start.get(cid, 0), self.end[cid] if cid in self.start else 0)

    def before(self, cid, d):
        s = self.span(cid)
        return slice(s.start, s.start + int(np.searchsorted(self.day[s], d)))


@lru_cache(maxsize=2)
def load(include_final_test=False):
    creators = pl.read_parquet(WORK / "creators.parquet")
    creators = creators.with_columns(pl.col("channel").is_in(list(company_list())).alias("company"))      # a brand cannot hire a company's own channel
    f = WORK / "posts_open.parquet"
    posts = pl.read_parquet(f, columns=None if include_final_test else [c for c in pl.read_parquet_schema(f) if c != "tags"])
    if include_final_test:
        if not unlocked():
            raise FinalTestLocked("The final 8 weeks are locked. Commit your code, then run scripts/freeze.py (Day 12).")
        check_freeze()
        posts = pl.concat([posts, pl.read_parquet(WORK / "posts_locked.parquet")]).sort("cid", "day", "video")
    st = Store(creators, posts, pl.read_parquet(WORK / "weekly.parquet"), None if include_final_test else lambda: pl.read_parquet(f, columns=["tags"])["tags"].to_list())
    st.last_day = END if include_final_test else FINAL.test_start - 1
    return st
