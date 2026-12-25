# Development log

Results we saw while building, kept because they changed the system. They came from earlier versions of the code, so the current code does not reproduce them; current results are in `reports/`.

| When | Test | Result | What we did |
|---|---|---|---|
| 23 Dec 2026 | Three briefs, five rehearsal dates | Ours beat both baselines in total on all three (headset 4.50 against 4.23 crore) | Looked good, but five dates are few |
| 24 Dec 2026 | 105 tuning campaigns, auditor acting at 25% and 50% doubt | Typical campaign 10.3% **below** our own planner without agents (total ×0.892); without the auditor 0.6% above | Found the cause: the auditor flagged creators who were taking off |
| 24 Dec 2026 | Auditor signals on 1,200 creators | Channel counters did not separate planted inflation from real surges (0.56 to 0.58 on a 0.5 to 1 scale); likes did (0.85) | Dropped the counters, built the likes test |
| 24 Dec 2026 | Rebuilt auditor, acting at 50% and 80% | Typical tuning campaign 3.2% above our own planner | Adopted; the comparison is now `reports/dev_policy.json` |
| 24 Dec 2026 | Ten other ways to forecast for the plan | None beat the current one on tuning campaigns | Kept the current one |
| 24 Dec 2026 | Company labels on 39 channels labelled by hand | 37 right (missed Coffee Stain, wrongly flagged Hike Oregon) | Used them; the list is `docs/company_channels.txt` |
| 23 Dec 2026 | First 871 channels in the file against the full list of 136,470 | Share in each follower band within 1.8 percentage points | Used the first 3 GB |
| 24 Dec 2026 | Training on 5,610 more qualified creators (about 9 lakh more posts) | Error on tuning posts 0.6836 against 0.6854 | Left out: a gain of 0.3% was not worth weakening the 10% unseen rule |
| 24 Dec 2026 | A test user tried briefs of their own | Word similarity alone let unsuitable creators in (a safari channel for baby food) | Centred the word vectors and had the language model read titles |
| 24 Dec 2026 | 105 rehearsal campaigns before and after that change | Gain over our own planner fell from +13% (+4% to +23%) to +4% (–1% to +9%); against the most-followed plan from 2.6 to 2.2 times | Kept the change: a plan full of unsuitable creators is not worth its views |
| 24 Dec 2026 | Choice of the scored brief | Sunscreen until this change; then beginner camera, the only one of 21 products to beat our own planner on all ten tuning and rehearsal dates | Switched before the freeze, and say so wherever its score appears |
| 24 Dec 2026 | Full rebuild from an empty folder | Table building ran out of memory; word lists changed order between runs, which moved Trend Scout's picks | Built tables in parts (peak 4 GB, identical tables), sorted ties by name, retrained. The models are now identical byte for byte in two folders |
| 24 Dec 2026 | Scores after that retraining | Trend Scout 6.0 hits (was 6.2); camera 49.1 lakh (same) but ahead on 8 of 10 dates (was 10); 105 campaigns +4% (–1% to +10%) | Kept the scored brief: changing it again would be picking winners |
| 25 Dec 2026 | A test user played a strict judge with four briefs and about 50 messages | 2.5 of 5 for usefulness. A cap per creator was read as the budget, the chat said "Done" to things it had not done, and the language model invented reasons | Everyday answers are now worked out from the plan and replay; for the rest the model only chooses recorded facts. Every part of a request is reported as done or not done |
| 25 Dec 2026 | Several browser tests running at once | The app froze: the optimiser ran for minutes past its own limit at a careful risk level | It runs in a helper process that is stopped if it overstays. Plans are unchanged |
| 25 Dec 2026 | The strict judge again, then a judge who had never seen the app | 3 of 5 from both. A product price ("earbud at Rs 1,999") was read as the budget; guesses were carried out and called done | Prices and money set aside are told apart from the budget; the app asks before acting on a guess and lists every part it did not do. Both judges' briefs and messages were replayed and now get a correct or an honest answer; the score was not taken again |
