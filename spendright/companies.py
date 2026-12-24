"""Marks channels run by companies (MediaTek, Fortnite), which a brand cannot hire as creators. Run once: python -m spendright.companies

The language model reads each channel's name, category and four titles from before 15 April 2019, so no test information is used.
The answers are saved and frozen; the same list applies to every plan and every baseline.
"""
import sys, time
from concurrent.futures import ThreadPoolExecutor
import polars as pl
from .config import *
from .llm import LLMError, Meter, ask, obj

FILE = WORK / "companies.parquet"
RULE = """Decide who runs each YouTube channel in the numbered list.
"company": the official channel of a business, product, game publisher, shop, brand, tourist board, government body or TV network, made to promote itself.
"creator": a person, couple, family, friends or independent studio making videos under their own name or nickname, even if popular or sponsored.
Judge from the name and video titles. If unsure, say creator. Answer for every number, in order."""
WHO = dict(type="string", enum=["company", "creator"])


def judge(batch, meter=None):
    """batch: list of (name, category, titles). Returns True for each company; anything unreadable counts as a creator."""
    text = "\n".join(f"{i}. {n} [{c}] titles: " + " | ".join(t[:60] for t in ts) for i, (n, c, ts) in enumerate(batch, 1))
    try:
        r = ask(RULE, text, obj(**{str(i): WHO for i in range(1, len(batch) + 1)}), meter, 16 * len(batch))
        return [r[str(i)] == "company" for i in range(1, len(batch) + 1)]
    except (LLMError, KeyError):
        return [None] * len(batch)


def main(size=10, workers=4):
    C = pl.read_parquet(WORK / "creators.parquet")
    P = pl.read_parquet(WORK / "posts_open.parquet", columns=["cid", "day", "title"]).filter(pl.col("day") < ELIGIBILITY_CUT)
    T = {k[0]: g["title"].to_list() for k, g in P.group_by("cid", maintain_order=True).tail(4).group_by("cid")}
    rows = [(c, n, k, T.get(c, [])) for c, n, k in C.select("cid", "name", "category").iter_rows()]
    done = dict(pl.read_parquet(FILE).select("cid", "company").iter_rows()) if FILE.exists() else {}
    rows = [r for r in rows if r[0] not in done]
    m, t = Meter(), time.time()
    parts = [rows[i:i + size] for i in range(0, len(rows), size)]
    save = lambda: pl.DataFrame(dict(cid=list(done), company=list(done.values()))).write_parquet(FILE)
    with ThreadPoolExecutor(workers) as ex:
        for n, (part, ans) in enumerate(zip(parts, ex.map(lambda p: judge([r[1:] for r in p], m), parts)), 1):
            done.update({r[0]: bool(a) for r, a in zip(part, ans) if a is not None})
            if n % 25 == 0:
                save(); print(f"{len(done):,} channels, {sum(done.values())} companies, {time.time() - t:.0f}s", flush=True)
    save()
    bad = C.filter(pl.col("cid").is_in([c for c, x in done.items() if x]))["channel"].to_list()
    (ROOT / "docs" / "company_channels.txt").write_text("\n".join(sorted(bad)) + "\n", encoding="utf8")
    print("finished", len(done), "of", len(C), "companies:", sum(done.values()), m.cost())


if __name__ == "__main__":
    main()
