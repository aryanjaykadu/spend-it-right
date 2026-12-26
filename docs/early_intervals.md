# Can past campaigns improve the 80% range?

**Keep the current simulator.** Across 315 earlier campaigns, two trained corrections widened the average range and still missed more outcomes. The simulator itself covered only 76.2%, short of the 80% target. We did not change the app or its models.

## Results

We kept the creator choices and expected views fixed. A miss below the low estimate matters to a manager who needs a minimum audience. We report those misses separately.

| Method | Inside | Below | Above | Mean scaled width | Mean scaled interval score |
|---|---:|---:|---:|---:|---:|
| Current simulator | 240/315 (76.2%) | 42 | 33 | 1.341 | 3.502 |
| Common correction for all campaigns | 234/315 (74.3%) | 52 | 29 | 1.452 | 3.654 |
| Correction based on the plan | 232/315 (73.7%) | 51 | 32 | 1.559 | 3.800 |

The interval score adds the width to ten times the distance outside the interval. An outcome inside the interval incurs no extra penalty. For each campaign we divide both width and score by the original expected views before averaging. Lower scores reward precise ranges that avoid large misses. Mean scores in raw views were 10.54 million, 11.01 million and 13.34 million respectively.

## What the corrections learn

The simulator produces a low and high estimate for each plan. The first correction learns one adjustment for each endpoint from previous errors in log views. The lower endpoint uses the 10th percentile of the error relative to the low estimate. The upper endpoint uses the 90th percentile of the error relative to the high estimate.

The second method learns those adjustments with two linear quantile regressions. Inputs are the original range's log width and asymmetry, the concentration of expected views across creators, and the estimated share of posts likely to go unpublished weighted by each creator's expected contribution. Each fit uses only prior campaigns to standardise the inputs. Both methods keep the point forecast inside the interval.

## Timing and exclusions

We used 415 campaigns from the earlier planner study. The first 100 provide initial history. For each later block we held one fitted rule fixed across all five start dates, waiting for the complete 28-day outcome and a seven-day reporting lag on the last possible post. This excludes the preceding block's last start date from each fit. Before solving, we removed all actual results and checked every candidate against the frozen list of 800 unseen channels.

| Block | Eligible training campaigns | Last training outcome | First scored start | Last scored outcome | Scored campaigns |
|---|---:|---|---|---|---:|
| e3 | 80 | 16 Dec 2018 | 24 Dec 2018 | 17 Feb 2019 | 105 |
| e2 | 184 | 10 Feb 2019 | 18 Feb 2019 | 14 Apr 2019 | 105 |
| e1 | 289 | 7 Apr 2019 | 15 Apr 2019 | 9 Jun 2019 | 105 |

The cached forecasts come from earlier planner experiments, including an initial tuning block. These are exploratory tests. The policy and simulator were previously studied on these dates, and campaigns share creators and overlapping weeks. We cannot treat them as 315 independent trials.

**Sensitivity check.** Dropping the initial tuning block entirely leaves 210 scored campaigns. The common correction covered 159 instead of 155, with narrower intervals and a better raw score, but its scaled score rose from 4.408 to 4.523. The plan-specific fit covered 155 and scored 4.588. There is no consistent improvement across periods and measures.

## Reproduce

Use the archived creator table and the four earlier study caches from the lab. From the repository root in PowerShell, run

```powershell
& "$HOME\encode-data\venv\Scripts\python.exe" scripts/early_intervals.py "$HOME\encode-lab\data-plan\work"
```

The script reads only the four earlier campaign files and creator metadata. It writes `reports/early_intervals.json` with every fold, raw and scaled results, and the sensitivity check. No fitted correction is saved.
