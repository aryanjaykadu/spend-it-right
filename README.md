# Spend It Right

An AI system for the EnCode / Live2.ai challenge. It takes a campaign brief and a budget, and returns a spending plan a brand manager can question, change and approve.

**Try it now:** https://aryanjaykadu.github.io/spend-it-right/ is an always-on demo. It replays plans, answers and replays recorded from the real system for a set of goals (`scripts/make_demo.py`). To plan any goal, run the app as described below.

## Set up

You need Python 3.13, about 10 GB of free disk space, 16 GB of memory and [Ollama](https://ollama.com).

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
ollama pull qwen3.5:4b
$env:ENCODE_DATA = "D:\encode-data"
```

The last line is for PowerShell and is optional: `ENCODE_DATA` is where the dataset and models go. Without it, a folder called `encode-data` in your home folder is used. Keep it outside OneDrive or Google Drive.

On a computer with 16 GB of memory, start Ollama with its prompt cache off. It otherwise keeps old prompts and grows by several gigabytes. Quit Ollama first, then in a second window:

```
$env:LLAMA_ARG_CACHE_RAM = "0"
ollama serve
```

## System design

```mermaid
flowchart LR
  G[Manager's goal in a sentence] --> R[Language model reads it, picks topics from a fixed list, says what it assumed]
  R --> F[Creators who fit]
  F --> I[Influencer Intel: trained forecast with a range]
  F --> T[Trend Scout: topic growth]
  F --> A[Campaign Auditor: doubt about the numbers]
  I & T & A --> S[Disagreements settled, reason recorded]
  S --> P[Optimiser: who, how many posts, how much]
  P --> C[Manager questions, changes, approves]
  C --> P
  C --> M[Time Machine: 28 days of real posts, debrief, next plan]
```

| Part | Code |
|---|---|
| Reading goals and messages | `spendright/llm.py`, `understand.py`, `brief.py`, `suits.py` |
| Three agents | `intel.py`, `trends.py`, `auditor.py` (inputs in `features.py`) |
| Settling and planning | `engine.py`, `planner.py`, `solver.py` |
| Answers, debate, replay | `answers.py`, `service.py`, `debate.py`, `replay.py` |
| Web app | `server.py`, `web/` |

Every figure comes from the models, the data or the manager. Prices, brands and campaigns are simulated.

## Reproduce the results

```
python scripts/reproduce.py dev
```

This downloads the data, builds the tables, trains every agent, runs every test on the rehearsal weeks, and runs the 105-campaign backtest. Results go to `reports/`. The labels of company channels and the language model's yes or no on each creator's titles are included in `docs/`, so the scores come out the same every time.

## Run the app

```
python -m spendright.server
```

Then open http://127.0.0.1:8000. It treats a past date as today, so the Time Machine can show what really happened. Creators' names are made up and links hidden. After the freeze it uses the final test dates.

**As an app.** In Edge or Chrome, open Customise and choose *Install Spend It Right*; it then opens in its own window with its own icon. To use it on a phone on the same Wi-Fi, start it with `python -m spendright.server --phone` and open the address it prints, which holds a key that changes at every start. On an iPhone, use Share, then *Add to Home Screen*. The planning still runs on your computer. Sounds and vibration can be switched off in Customise; iPhones may not allow web apps to vibrate.

**On the internet.** `python -m spendright.server --public` is meant for a tunnel such as `cloudflared tunnel --url http://127.0.0.1:8000`. It needs no key, so creators get made-up names, links to their videos are hidden, and only six visitors can wait at once. The planning still runs on your computer.

**By voice.** Tap the microphone to question or change the plan by speaking, and choose *Hear the agents argue* on the Agents page to listen to the three agents debate one creator, using only recorded figures. Speech recognition is the browser's own service: it needs internet and may send the recording to Google, Microsoft or Apple. Typing always works.

If the language model is not running, the app still works: written rules read the brief, settle disagreements and answer with plain figures.

## Report, video and checks

These need `pip install playwright pypdf`, Microsoft Edge and, for the video, ffmpeg and Windows. Start the app before recording the video or running the walkthrough, browser edge cases and customisation tests.

```
python scripts/make_report.py dev
python scripts/make_slides.py dev
python scripts/make_video.py
python tests/walkthrough.py pictures
python tests/browser_edges.py
python tests/compare_changes.py
python tests/customise.py
python tests/feel.py sound-check
python tests/voice.py
```

The [editable PowerPoint](reports/Spend-It-Right.pptx) includes speaker notes. For a matching PDF and layout file, run `python scripts/make_slides.py dev --layout dist/deck.json` after creating the dist folder. To regenerate the PowerPoint, run `node scripts/pitch.mjs dist/deck.json reports/Spend-It-Right.pptx "path/to/Groww Arrive Final Submission.pdf"`. This optional step requires Node, @oai/artifact-tool and the local presentation helpers under SKILLS/container_tools. Set RUNTIME_PYTHON to the Python executable for those helpers. The regular PDF build is independent of the PowerPoint tools.

The web and mobile planners include **Compare changes** after a revision. Inspect the previous spend, forecast and allocations, then undo the revision if needed. The comparison lasts until you reload, undo or start a new plan.

The optional [Android companion](android/README.md) lets a judge pick a strategy offline and reveal the outcome of any of 105 historical campaigns. For new briefs, open the laptop planner from the app on trusted Wi-Fi.

For a silent recording, run `python scripts/make_video.py --silent`. The recorder replaces creator names with aliases, refreshes the three report screenshots and writes the captioned demo, a silent copy and a timed script in `dist/voiceover/`. Rebuild the report and slides after changing the screenshots. To add your own narration, run `python scripts/add_voice.py path-to-recording.wav`.

## How it works

| Part | File | What it does |
|---|---|---|
| Trend Scout | `spendright/trends.py` | Forecasts four-week growth for 400 topics from weekly post counts, including the same weeks in earlier years (LightGBM) |
| Influencer Intel | `spendright/intel.py` | Predicts a post's result against the creator's usual result, with an 80% range (LightGBM plus a ridge model on titles, trained by us) |
| Campaign Auditor | `spendright/auditor.py` | Estimates the chance of inflated results, missing history or unrelated posts; `spendright/brief.py` checks fit with the brief |
| Planner | `spendright/planner.py` | Chooses creators and posts with an exact optimiser that treats every limit as a hard rule |
| Engine | `spendright/engine.py` | Combines the agents, finds disagreements and records how each was settled |
| Message reader | `spendright/understand.py` | Reads changes to money and limits by exact rules, in English and Hinglish |
| Time Machine | `spendright/replay.py` | Seals the approved plan, replays 28 days of real results, writes the lessons and compares the next plan |
| Language model | `spendright/llm.py` | Reads the brief and creators' titles, settles disagreements, and picks which recorded facts answer a question. It writes neither figures nor claims about creators in chat |
| Answers | `spendright/answers.py` | Works out everyday questions from the plan and the replay, and prints facts word for word |
| Solver guard | `spendright/solver.py` | Runs the optimiser in a helper process and stops it if it overstays its time |
| App | `spendright/server.py`, `web/` | The page the manager uses |

**Risk.** Each post is valued at 70% of the expected result plus 30% of the low estimate, times one minus the auditor's doubt. Of two creators with the same expected result, the steadier one wins. The careful end of the risk dial optimises the worst fifth of simulated outcomes for the whole plan.

**Interface.** Material 3, using Google's own web components, icons, colour engine and Roboto Flex, bundled in `web/` so it works offline. **Customise** (top right) changes colour, light or dark, contrast, text size, spacing, corners, movement, the question panel and the order of the plan page; choices stay in the browser. To rebuild the bundle: `cd web/src`, `npm install`, `npm run build`.

## The final test

The last 8 weeks (5 August to 29 September 2019) sit in a separate file that the code will not open until the code and models are frozen. We ran it once: `python scripts/freeze.py --yes`, then `python -m spendright.evaluate final`. `FREEZE.json` holds the commit and the fingerprints of the models. Nothing in the models or scoring changed afterwards.

## Declared tools

- **Data:** YouNiverse by Manoel Horta Ribeiro and Robert West, CC BY 4.0, doi:10.5281/zenodo.4650046. See `docs/data_note.md`.
- **Models:** LightGBM, scikit-learn ridge regression and truncated SVD, all trained by us; Qwen 3.5 4B (Apache 2.0) through Ollama.
- **Libraries:** see `requirements.txt`; Material Web, Material Color Utilities and Material Symbols (Apache 2.0), Roboto Flex (OFL), Lit (BSD).
- **AI assistance:** Claude Code and ChatGPT (OpenAI Codex) for code assistance and help with the written materials; OpenAI ImageGen for the cover image. The team provided the slide template, photos and IIT Patna seal, and recorded the demo video.

Past posts suggest what may work; they do not prove what will.
