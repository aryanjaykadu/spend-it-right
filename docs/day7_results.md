# Day 7 results | Spend It Right

**Rehearsal only.** We trained through 14 April 2019, tuned from 15 April to 9 June and scored from 10 June to 4 August. The final eight weeks remain locked. The published formula gives **40 of 40** on this rehearsal. This is a self-assessment.

| Measure | Baselines | Our result | Points |
|---|---|---|---:|
| Later posts, 129,497 | Usual 0.827, Qwen 1.172* | **0.669**, or 0.663* | 12/12 |
| Unseen creators, 13,751 posts | Usual 0.775, Qwen 1.185* | **0.631**, or 0.726* | 6/6 |
| 80% post ranges | Width 3.00 | **79.0%** inside, width 2.05 | 4/4 |
| Trend Scout, hits in top 10 | Last month 1.8, random 2.0 | **6.0** | 4/4 |
| Campaign Auditor, caught out of 10 | Jump rule 2.30 | **8.85** | 4/4 |
| Camera, five dates, lakh views | Most followed 25.6, simple planner 43.2 | **48.2** | 10/10 |

Lower forecast error is better. We measured mean absolute error in log views relative to each creator’s usual result. The starred comparisons use the same 100 random posts per group. Qwen answered all 200. With only three past posts visible, we scored 0.779 against the usual baseline’s 0.775, a statistical tie.

**Brief selection matters.** We chose the camera brief after comparing 21 products on tuning and rehearsal dates, which can flatter its result. Against our simple planner it won clearly on three of five rehearsal dates, and the other two were close to level. Sunscreen and snack also won in total. The gaming headset lost, with 1.26 crore views against 1.34 crore.

**Across 105 campaigns**, the written decision rule beat follower count 102 times (97%), with 2.18 times the views in a typical campaign. Against our simple planner, the typical gain was **2.7%**. The 95% interval of −3.8% to +8.7% includes zero. We resampled products, and the five start dates overlap.

**Whole-plan ranges missed the target.** Only 69 of 105 totals (65.7%) fell inside the 80% range. Coverage was 77.8% in the earlier 415-campaign study. The rehearsal results did not change any model settings.

Full results and limitations are in [the rehearsal report](../reports/report_dev.pdf).
