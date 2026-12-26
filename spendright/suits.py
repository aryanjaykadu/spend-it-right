"""Does a creator really suit the brief? The language model reads their titles and says yes or no.

Word similarity alone let a safari channel into a baby food plan. This second look applies to the whole candidate list, before any plan
or baseline is made, and answers are saved so the same creator always gets the same answer for the same topics. The answers behind our
published results are in docs/title_answers.json, so a rebuild repeats them exactly. `python -m spendright.suits` writes that file.
"""
import json, threading
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from .config import *
from .llm import LLMError, ask, obj

RULE = """A brand wants to pay YouTube creators to promote a product. For each numbered channel, decide from its name and recent video titles whether it suits the campaign.
"yes": the channel is clearly about one of the wanted topics, so its viewers would care about the product.
"no": it is mainly about something else, only touches the topic by chance, or regularly shows something the brand wants to avoid.
Judge what the titles are really about, not single words. Answer for every number."""
FILE, SAVED, SIZE = WORK / "cache" / "suits.json", ROOT / "docs" / "title_answers.json", 8
_lock, _known = threading.Lock(), {}


def _load():
    if not _known:
        _known[""] = True
        for f in (FILE, SAVED):                      # the published answers win
            if f.exists(): _known.update(json.loads(f.read_text(encoding="utf8")))


def titles(store, cid, before, n=6):
    """Six titles spread over the last 24 posts."""
    s = store.before(int(cid), before)
    return [store.title[i][:70] for i in range(max(s.start, s.stop - 24), s.stop)[::4]][-n:]


def suits(store, ask_for, cids, before, note=lambda s: None, meter=None):
    """Returns (yes/no per creator, how many could not be checked because the language model did not answer)."""
    _load()
    topics, avoid = ask_for
    key = lambda c: f"{iso(before)}|{','.join(topics)}|{','.join(avoid)}|{store.C[int(c)]['channel']}"
    todo = [int(c) for c in cids if key(c) not in _known]
    parts = [todo[i:i + SIZE] for i in range(0, len(todo), SIZE)]
    head = f"Wanted topics: {', '.join(topics)}\nAvoid: {', '.join(avoid) or 'nothing named'}\n\n"
    done = [0]

    def read(part):
        text = head + "\n".join(f"{i}. {store.C[c].get('real') or store.C[c]['name']}: " + " | ".join(titles(store, c, before)) for i, c in enumerate(part, 1))
        try:
            r = ask(RULE, text, obj(**{str(i): dict(type="string", enum=["yes", "no"]) for i in range(1, len(part) + 1)}), meter, 16 * len(part))
            got = {key(c): r[str(i)] == "yes" for i, c in enumerate(part, 1)}
        except (LLMError, KeyError):
            return
        with _lock:
            _known.update(got); done[0] += len(part)
        note(f"Reading titles: {done[0]} of {len(todo)} creators")
    if parts:
        with ThreadPoolExecutor(4) as ex: list(ex.map(read, parts))
        with _lock:
            FILE.parent.mkdir(exist_ok=True); FILE.write_text(json.dumps(_known, ensure_ascii=False), encoding="utf8")
    ans = [_known.get(key(c)) for c in cids]
    return np.array([a is not False for a in ans], bool), sum(a is None for a in ans)


def main():
    """Keeps the answers for the briefs we test on; answers to other people's briefs stay on this computer."""
    from .campaigns import PRODUCTS
    from .evaluate import BRIEFS
    asked = {"|".join((",".join(sorted(t.lower() for t in b.topics)), ",".join(sorted(a.lower() for a in b.avoid)))) for b in [*PRODUCTS.values(), *BRIEFS.values()]}
    _load()
    out = {k: v for k, v in sorted(_known.items()) if k and k.split("|", 1)[1].rsplit("|", 1)[0] in asked}
    SAVED.write_text(json.dumps(out, indent=0, ensure_ascii=False), encoding="utf8", newline="\n")
    print(len(out), "answers saved")


if __name__ == "__main__":
    main()
