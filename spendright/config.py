"""Every date, seed, price and limit in one place. Frozen with the Day 3 data note."""
import os
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

DATA = Path(os.environ.get("ENCODE_DATA", Path.home() / "encode-data"))
RAW, WORK = DATA / "raw", DATA / "work"
ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"
SEED = 2027
EPOCH = date(1970, 1, 1)


def day(d) -> int:
    """Date (or ISO string) -> integer days since 1970."""
    return ((date.fromisoformat(d) if isinstance(d, str) else d) - EPOCH).days


def iso(n) -> str:
    return (EPOCH + timedelta(days=int(n))).isoformat()


# Results were collected 2019-10-29 .. 2019-11-23. The rules say to count back from 30 days before
# collection; we use the earliest collection day, so every scored post had at least 30 days of views.
FIRST_CRAWL = day("2019-10-29")
END = FIRST_CRAWL - 30                 # 2019-09-29, last usable day
HISTORY_START = day("2017-01-01")
TRAIN_START = day("2018-01-01")        # 2017 only feeds history features
RESULT_LAG = 7                         # rule 4: only results of posts at least 7 days old
USUAL_N = 10                           # rule 6
WEEK = 7


@dataclass(frozen=True)
class Split:
    name: str
    test_start: int

    @property
    def tune_start(self): return self.test_start - 56
    @property
    def test_end(self): return self.test_start + 55          # inclusive
    @property
    def plan_dates(self): return [self.test_start + 7 * i for i in range(5)]
    @property
    def tune_plan_dates(self): return [self.tune_start + 7 * i for i in range(5)]


FINAL = Split("final", END - 55)       # test 2019-08-05 .. 2019-09-29
DEV = Split("dev", END - 55 - 56)      # rehearsal: identical pipeline, 8 weeks earlier
# Earlier rehearsals, each 8 weeks before the last. Used only to choose planner settings (scripts/plan_study.py).
EARLIER = {f"e{i}": Split(f"e{i}", DEV.test_start - 56 * i) for i in (1, 2, 3)}
SPLITS = {"final": FINAL, "dev": DEV, **EARLIER}
# Creators are chosen using only posts before the earliest tuning window of either split.
ELIGIBILITY_CUT = DEV.tune_start       # 2019-04-15

EXCLUDED_CATEGORIES = {"Music", "News & Politics", "Nonprofits & Activism", "Film & Animation", "Movies", "Shows", "Trailers"}
CATEGORIES = ["Autos & Vehicles", "Comedy", "Education", "Entertainment", "Gaming", "Howto & Style", "People & Blogs", "Pets & Animals",
              "Science & Technology", "Sports", "Travel & Events"]          # fixed order: the models know categories by position
MIN_POSTS, MIN_SPAN_DAYS, MAX_POSTS = 40, 365, 3000
MAX_CREATORS = 8000
UNSEEN_SHARE = 0.10

BUDGET = 1_000_000
RATE_CARD = [(10_000, 5_000), (50_000, 12_000), (250_000, 40_000), (1_000_000, 120_000), (float("inf"), 300_000)]
BANDS = ["Under 10,000", "10,000 to 49,999", "50,000 to 249,999", "250,000 to 999,999", "1,000,000 or more"]


def band(followers) -> int:
    return next(i for i, (top, _) in enumerate(RATE_CARD) if followers < top)


def price(followers) -> int:
    return RATE_CARD[band(followers)][1]


@dataclass(frozen=True)
class Limits:
    budget: int = BUDGET
    min_creators: int = 4
    max_mega: int = 2            # creators with 1,000,000+ followers
    max_posts: int = 3           # per creator
    max_share: float = 0.35      # of the budget, per creator
    max_creators: int | None = None      # not in the rules, but managers ask for it
    max_rupees: int | None = None        # a cap per creator given in rupees; it does not move with the budget

    @property
    def cap(self):
        """The most one creator may be paid."""
        return min(self.max_share * self.budget, self.max_rupees or float("inf"))
