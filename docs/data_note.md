# Data note (Day 3)

## Source

| | |
|---|---|
| Dataset | YouNiverse: Large-Scale Channel and Video Metadata from English-Speaking YouTube |
| Where | Zenodo, record 4650046 (doi:10.5281/zenodo.4650046) |
| Authors | Manoel Horta Ribeiro and Robert West, EPFL (ICWSM 2021) |
| Licence | Creative Commons Attribution 4.0 (CC BY 4.0). We credit the authors in the report and the app's README. |
| Dates covered | Videos from May 2005 to November 2019. We use 1 January 2017 to 29 September 2019. |
| Collected | 29 October to 23 November 2019 by the dataset's authors. We scraped nothing. |

Files used: `df_channels_en.tsv.gz` (channel list and follower counts), `df_timeseries_en.tsv.gz` (weekly follower and view totals) and the first 3.0 GB of the 13.6 GB `yt_metadata_en.jsonl.gz` (one row per video).

**Why only the first 3 GB?** The file is ordered by channel ID, which is an arbitrary code unrelated to size, topic or success. Its start is therefore close to a random sample of channels. We checked 871 of those channels against the full list of 136,470: the share in each follower band differed by at most 1.8 percentage points.

## Size

| Requirement | Minimum | Ours |
|---|---|---|
| Creators | 300 | 8,000 (drawn at random from 13,610 that qualified) |
| Posts per creator | 40 | 40 or more, all before 15 April 2019 |
| Months covered | 12 | 12 or more before 15 April 2019 |
| Price bands | 3 of 5 | 4 of 5 |
| Date, title, result | all | all; the result measure is **views** |

Total: 2,645,995 posts. By band: 3,925 creators with 10,000 to 49,999 followers, 2,477 with 50,000 to 249,999, 1,137 with 250,000 to 999,999, and 461 with 1,000,000 or more.

**How creators were chosen.** We checked activity and history before 15 April 2019, ahead of the main rehearsal and final scoring windows. Creators needed at least 40 posts since January 2017, at least 12 months between first and last, at least 5 in the previous 180 days, and no more than 3,000 posts in total (to leave out automated channels; this one count covers the whole period). We left out Music, News & Politics, Nonprofits & Activism, and Film & Animation, because those channels are mostly labels, broadcasters and organisations rather than creators a brand would hire.

**Company channels.** 1,268 of the 8,000 channels belong to companies (MediaTek, Ducati, Parks Canada), which a brand cannot hire. A language model labelled every channel from its name, category and four titles published before 15 April 2019. It got 37 of 39 channels we checked by hand right. These channels still help train the models, but they are left out of every plan and every baseline. The list is frozen with the code.

**Scored brief.** Beginner camera (goal: launch awareness; audience: first-time camera buyers; topics: photography, camera; avoid violent or adult content). We wrote it in the sample format and chose it because it was then the steadiest of 21 products on tuning and rehearsal dates, before opening the final test. Its rehearsal score is therefore a selected result.

**Fit rule**, the same for every plan and baseline: (1) not a company channel; (2) at least 50% of a creator's posts in the last 90 days (30 at most) are close in meaning to a brief topic, and no more than 10% contain a term to avoid; (3) if more than 160 creators remain, the 160 closest; (4) a language model reads six of their titles from before the test period and says whether they suit the topics. Its answers are saved, so each creator always gets the same answer.

## Split (cannot change without a mentor's approval)

Results were collected over 26 days, so we count back 30 days from the **first** collection day, the strictest reading of the rule.

| Part | Dates |
|---|---|
| Training | up to 9 June 2019 (posts from 2017 only feed history) |
| Tuning | 10 June to 4 August 2019 |
| Final test | 5 August to 29 September 2019 |
| Plan dates | 5, 12, 19 and 26 August, 2 September 2019 |

- Random seed: **2027**
- We reserved 800 creators (10%) for evaluation and listed them in `docs/unseen_creators.txt`. In rehearsal, 716 of them had eligible posts (13,751 posts in total). The other group contributed 129,497 eligible posts from 6,476 creators.
- The final test posts (139,290) sit in a separate file that the code refuses to open until a commit is frozen on Day 12.
- Until then we rehearse on the same pipeline moved 8 weeks earlier (train to 14 April, tune 15 April to 9 June, test 10 June to 4 August 2019).

## Known gaps

1. **It is old.** The data ends in 2019, so topics and creators reflect that year.
2. **No creators under 10,000 followers.** The authors only collected channels above that size.
3. **View counts are a single snapshot.** They were read once, in October and November 2019. As the rules allow, we use final results of earlier posts published at least 7 days before the prediction date.
4. **Follower counts are a later snapshot** (September 2019). They are used only for the rate card and the most-followed baseline. The models use weekly historical counts recorded at least 7 days before each prediction. 7,847 of the 8,000 creators have them.
5. **English only**, and automatic language detection lets a few other channels through.
6. **Deleted videos are missing**, which makes the past look slightly better than it was.
7. **No audience data.** We make no claims about viewers' age or location.
8. **YouTube only.** Results may not carry over to other platforms.
9. **Titles can change.** The dataset records titles as collected in late 2019. A creator may have renamed a video after publication. We cannot reconstruct the original title, so a title may carry some hindsight.
