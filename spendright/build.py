"""Raw YouNiverse -> clean tables. Run: python -m spendright.build

Writes creators.parquet, posts_open.parquet (before the final test) and posts_locked.parquet
(the final 8 weeks, readable only after the Day 12 freeze), plus weekly.parquet.
"""
import json, queue, threading, time, zlib
from collections import Counter
import numpy as np
import orjson
import polars as pl
from .config import *

FIELDS = ("day", "views", "likes", "dislikes", "duration", "title", "tags", "category", "video")


def read_lines():
    """Decompress the prefix segments in a helper thread and yield batches of JSON lines."""
    q = queue.Queue(maxsize=8)

    def work():
        z, tail = zlib.decompressobj(31), b""
        try:
            for seg in sorted((RAW / "prefix").glob("seg*")):
                with open(seg, "rb") as f:
                    while c := f.read(1 << 22):
                        lines = (tail + z.decompress(c)).split(b"\n")
                        tail = lines.pop()
                        q.put(lines)
            q.put(None)                  # the final, cut-off line is dropped
        except Exception as e:
            q.put(e)

    threading.Thread(target=work, daemon=True).start()
    while (x := q.get()) is not None:
        if isinstance(x, Exception):
            raise x
        yield x


def keep(posts):
    """Eligibility, decided only from posts published before ELIGIBILITY_CUT."""
    early = [p for p in posts if p[0] < ELIGIBILITY_CUT]
    if not MIN_POSTS <= len(early) or len(posts) > MAX_POSTS:
        return None
    days = [p[0] for p in early]
    if max(days) - min(days) < MIN_SPAN_DAYS or sum(d >= ELIGIBILITY_CUT - 180 for d in days) < 5:
        return None
    cat = Counter(p[7] for p in early).most_common(1)[0][0]
    return None if cat in EXCLUDED_CATEGORIES or not cat else cat


def main():
    t0 = time.time()
    WORK.mkdir(parents=True, exist_ok=True)
    followers = pl.read_csv(RAW / "df_channels_en.tsv.gz", separator="\t", infer_schema_length=20000, ignore_errors=True)
    known = {r[0]: (r[1], r[2]) for r in followers.select("channel", "name_cc", "subscribers_cc").iter_rows()}
    creators, cols, n_seen, n_rows, dropped = [], {f: [] for f in FIELDS + ("cid",)}, 0, 0, Counter()
    cur, posts = None, []

    def flush():
        nonlocal n_seen
        if cur is None:
            return
        n_seen += 1
        if cur not in known:
            dropped["not in channel list"] += 1
            return
        cat = keep(posts)
        if cat is None:
            dropped["too few posts, too short, inactive or excluded category"] += 1
            return
        cid = len(creators)
        creators.append((cid, cur, known[cur][0] or cur, int(known[cur][1]), cat))
        posts.sort(key=lambda p: (p[0], p[8]))
        for p in posts:
            for f, v in zip(FIELDS, p):
                cols[f].append(v)
            cols["cid"].append(cid)

    days = {}
    for lines in read_lines():
        for line in lines:
            r = orjson.loads(line)
            n_rows += 1
            if r["channel_id"] != cur:
                flush()
                cur, posts = r["channel_id"], []
            u = r["upload_date"][:10]
            if u not in days:
                days[u] = day(u)
            d = days[u]
            if HISTORY_START <= d <= END and r["view_count"] is not None:
                posts.append((d, int(r["view_count"]), r["like_count"], r["dislike_count"], r["duration"],
                              r["title"] or "", (r["tags"] or "")[:400], r["categories"], r["display_id"]))
    # The last channel is cut off by the prefix, so it is never flushed.
    print(f"read {n_rows:,} videos from {n_seen:,} channels in {time.time() - t0:.0f}s; kept {len(creators):,}", dict(dropped))

    C = pl.DataFrame(creators, schema=["cid", "channel", "name", "followers", "category"], orient="row")
    P = pl.DataFrame(cols, schema_overrides={"day": pl.Int32, "cid": pl.Int32, "likes": pl.Float64, "dislikes": pl.Float64, "duration": pl.Float64}, strict=False)
    rng = np.random.default_rng(SEED)
    if len(C) > MAX_CREATORS:
        C = C.filter(pl.col("cid").is_in(np.sort(rng.choice(len(C), MAX_CREATORS, replace=False)).tolist()))
    unseen = set(rng.choice(C["cid"].to_numpy(), round(len(C) * UNSEEN_SHARE), replace=False).tolist())
    C = C.with_columns(pl.col("cid").is_in(list(unseen)).alias("unseen"))
    P = P.filter(pl.col("cid").is_in(C["cid"].to_list())).sort("cid", "day", "video")
    C.write_parquet(WORK / "creators.parquet")
    P.filter(pl.col("day") < FINAL.test_start).write_parquet(WORK / "posts_open.parquet")
    P.filter(pl.col("day") >= FINAL.test_start).write_parquet(WORK / "posts_locked.parquet")

    W = (pl.read_csv(RAW / "df_timeseries_en.tsv.gz", separator="\t", columns=["channel", "datetime", "views", "delta_views", "subs"],
                     schema_overrides={"views": pl.Float64, "delta_views": pl.Float64, "subs": pl.Float64})
         .join(C.select("cid", "channel"), on="channel")
         .with_columns(pl.col("datetime").str.slice(0, 10).str.to_date().cast(pl.Int32).alias("day"))
         .filter(pl.col("day") >= HISTORY_START).select("cid", "day", "views", "delta_views", "subs")
         .unique(["cid", "day"]).sort("cid", "day"))
    W.write_parquet(WORK / "weekly.parquet")

    bands = Counter(BANDS[band(f)] for f in C["followers"])
    open_n = P.filter(pl.col("day") < FINAL.test_start).height
    stats = dict(videos_read=n_rows, channels_read=n_seen, creators=len(C), unseen=len(unseen), posts=P.height, posts_before_final_test=open_n,
                 posts_in_final_test=P.height - open_n, first_day=iso(P["day"].min()), last_day=iso(P["day"].max()), bands=dict(bands),
                 categories=dict(Counter(C["category"].to_list()).most_common()), weekly_rows=W.height, creators_with_weekly=W["cid"].n_unique())
    (WORK / "stats.json").write_text(json.dumps(stats, indent=1))
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "unseen_creators.txt").write_text("\n".join(sorted(C.filter("unseen")["channel"].to_list())) + "\n")
    print(json.dumps(stats, indent=1), f"\ntotal {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
