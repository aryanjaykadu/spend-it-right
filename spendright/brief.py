"""The brief, and the one fixed rule that decides which creators fit it."""
from dataclasses import asdict, dataclass, field
import numpy as np
from .config import *

FIT_SHARE = 0.50     # at least this share of recent posts must be on a brief topic
ON_TOPIC = 0.45      # a post is on topic when its words are at least this close in meaning to the topic
CLOSEST = 160        # the closest creators go on to have their titles read
AVOID_SHARE = 0.10   # and no more than this share may touch something to avoid
WINDOW, LATEST = 90, 30


@dataclass
class Brief:
    brand: str = ""
    goal: str = ""
    audience: str = ""
    topics: list = field(default_factory=list)
    avoid: list = field(default_factory=list)
    words: dict = field(default_factory=dict)      # concrete words for topics the data does not know by name

    def dict(self): return asdict(self)


SAMPLES = {
    "sunscreen": Brief("Sunscreen for daily use", "Reach first-time buyers", "Ages 18 to 30", ["skincare", "beauty", "outdoor life"], ["medical claims"]),
    "headset": Brief("Budget gaming headset", "Launch awareness", "Students", ["gaming", "technology reviews"], ["violent or adult content"]),
    "snack": Brief("High-protein snack", "Repeat purchase", "Working adults", ["fitness", "cooking", "daily routines"], ["extreme dieting"]),
}
# The brief whose spending plan is scored. Ours, in the same format as the samples; chosen on tuning and rehearsal weeks, before the final test.
SCORED = Brief("Beginner camera", "Launch awareness", "First-time camera buyers", ["photography", "camera"], ["violent or adult content"])
# Plain words for common brief phrases. Anything not listed is looked up directly in the learned topic vectors.
SEEDS = {
    "outdoor life": ["hiking", "camping", "beach", "travel"], "technology reviews": ["tech review", "smartphone", "headphones", "laptop"], "tech reviews": ["tech review", "smartphone", "headphones", "laptop"],
    "technology": ["tech review", "smartphone", "gadgets"], "tech": ["tech review", "smartphone", "gadgets"], "outdoor": ["hiking", "camping", "beach", "travel"], "outdoors": ["hiking", "camping", "beach", "travel"],
    "daily routines": ["morning routine", "night routine", "my morning"], "beauty": ["makeup", "beauty"], "cooking": ["recipe", "cooking"],
    "skincare": ["skincare", "skin care"], "fitness": ["workout", "fitness", "gym"], "gaming": ["gaming", "gameplay", "gamer"],
    "medical claims": ["cure", "doctor", "disease", "treatment", "medicine"], "violent or adult content": ["gore", "sexy", "nsfw", "horror", "murder"],
    "extreme dieting": ["weight fast", "diet pills", "starving", "crash diet", "water fast"],
}


SEEDS.update({"violent": ["gore", "horror", "murder"], "violence": ["gore", "horror", "murder"], "adult": ["sexy", "nsfw"], "adult content": ["sexy", "nsfw"], "violent or adult": SEEDS["violent or adult content"]})


def topic_vectors(brief, text):
    """One direction in meaning-space per topic. A topic with no word the data knows is left out, and the manager is told."""
    out = {}
    for t in brief.topics:
        k = t.lower().strip()
        words = [w for w in dict.fromkeys(x for w in SEEDS.get(k, [k]) + list(brief.words.get(k, [])) for x in (w, w[:-1] if w.endswith("s") else w)) if w in text.vocab]
        if words:
            m = text.away(np.array([text.vec[text.vocab[w]] for w in words])).mean(0)
            out[t] = m / max(np.linalg.norm(m), 1e-9)
    return out


def avoid_terms(brief, text):
    """Things to avoid are matched word for word, plus very close variants of words the data knows."""
    out = set()
    for t in brief.avoid:
        seeds = SEEDS.get(t.lower().strip(), [t])
        known = [s for s in seeds if s in text.vocab] or [w for s in seeds for w in s.split() if len(w) > 3 and w in text.vocab]
        for s in known:
            out.add(s)
            out.update(w for w in text.expand(s, k=6, floor=.85))
    return sorted(out)


def expand(brief, text):
    """(topic directions, words to avoid, what the title reader is asked)"""
    return topic_vectors(brief, text), avoid_terms(brief, text), (tuple(sorted(t.lower() for t in brief.topics)), tuple(sorted(a.lower() for a in brief.avoid)))


def recent_posts(store, text, d, cids):
    """The posts the fit rule looks at (last 90 days before day d, at most 30), with their meaning vectors."""
    rows, who = [], []
    for n, c in enumerate(cids):
        s = store.before(int(c), d)
        lo = max(s.start + int(np.searchsorted(store.day[s], d - WINDOW)), s.stop - LATEST)
        rows.append(np.arange(lo, s.stop)); who.append(np.full(s.stop - lo, n))
    rows, who = np.concatenate(rows), np.concatenate(who)
    return dict(cids=np.asarray(cids), rows=rows, who=who, n=np.maximum(np.bincount(who, minlength=len(cids)), 1),
                V=text.away(text.post_vectors(store.src[rows])) if len(rows) else np.zeros((0, 1), np.float32))


def fit_scores(store, text, on, off, d, cids=None, posts=None):
    """For each creator: share of recent posts on topic, and share touching something to avoid, using posts before day d."""
    q = posts or recent_posts(store, text, d, store.cids if cids is None else cids)
    m, rows = len(q["cids"]), q["rows"]
    if not len(rows) or not on:
        return np.zeros(m), np.zeros(m)
    close = (q["V"] @ np.array(list(on.values()), np.float32).T).max(1) >= ON_TOPIC
    ids = [text.vocab[w] for w in off]
    bad = np.asarray(text.M[store.src[rows]][:, ids].sum(1)).ravel() > 0 if ids else np.zeros(len(rows), bool)
    return np.bincount(q["who"], close, m) / q["n"], np.bincount(q["who"], bad, m) / q["n"]


def fits(on, off):
    return (on >= FIT_SHARE) & (off <= AVOID_SHARE)
