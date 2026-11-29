# Fearless War Room

Pre-match scouting and a Fearless Draft organiser for League of Legends coaches, built on the official GRID esports data. Entry for the **Cloud9 x JetBrains "Sky's The Limit" hackathon, Category 2 (LoL Macro Scouting and Draft Management)**.

A coach picks an opponent and gets, in seconds and without spreadsheets:

- **Scout**: evidence-backed insights ("picks Rakan in 9/40 games, 95% CI 12-38%, wins 7/9: priority ban candidate"), pick/ban tables with confidence bars, first-objective macro tendencies (dragon, Herald, grubs, tower, Baron, first blood with median times), player champion pools by role, and how drafting changes in Fearless games 1 to 5.
- **Draft board**: a 20-step draft (6 bans, 6 picks, 4 bans, 4 picks; choose which side has first selection) with a **live win probability** and an explanation of what drives it, ban/pick recommendations on our turns (each with sample size), and a **Fearless series tracker**: lock a finished game and the picked champions disappear for the rest of the series, while the **pool pinch** panel shows how much of each opposing player's top-5 is already gone.
- **Model**: an honest out-of-time backtest of the win-probability model (below).

![scout](docs/img/scout.png)
![draft board](docs/img/draft.png)

## Quickstart

```bash
# 1. Get the official data NEXT TO this repo (never inside it: licence, see below)
git clone --depth 1 --filter=blob:none --sparse https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git ../stl-hackathon-2026-grid-starter
git -C ../stl-hackathon-2026-grid-starter sparse-checkout set lol meta     # ~400 MB; no API key needed

# 2. Install (Python 3.12+, 3.14 preferred; ~120 MB RAM)
python3 -m venv .venv && source .venv/bin/activate && pip install -e '.[dev]'

# 3. Stream the 745 LoL feeds into a git-ignored cache (about 75 s) and open the UI
warroom build            # reads ../stl-hackathon-2026-grid-starter, or set STL_DATA_DIR / --data
warroom serve            # http://127.0.0.1:8780
```

No data yet? `warroom serve --demo` runs the whole tool on **synthetic** data (clearly badged, not real matches). `pytest` runs 30 tests on synthetic fixtures; no GRID file is needed or committed.

## How it works

1. **Ingest** (`warroom/ingest.py`): one streaming pass per GRID feed (zstd JSON Lines; never loaded whole). Pick/ban events come in true draft order; objective events are timed against the game start from `meta/games.csv`; results, patch, sides and rosters come from the `meta/` tables. Games rolled back by `series-!started-game` and invalid sessions are dropped. Roster order in `meta/rosters.csv` is not always top-jng-mid-bot-sup, so roles are re-assigned per game by matching champions to their usual roles.
2. **Fearless detection** (`warroom/fearless.py`): a series is Fearless when no champion is picked twice across 3+ games; the per-team scouting profile also counts 2-0 sweeps (2 games with no repeat). `FearlessSeries` applies the hard-Fearless lock and computes pool pinch.
3. **Scouting statistics** (`warroom/scout.py`, `stats.py`): Wilson intervals on every rate, empirical-Bayes shrinkage on small win-rate samples.
4. **Draft win-probability model** (`warroom/model.py`): L2 logistic regression on a chronological Elo difference (updated only after each game is featurised, so no leakage), a side flag and a signed champion vector (blue picks +1, red picks -1). A half-finished draft just has fewer non-zero entries, so the same model scores the draft live and exposes per-champion logit contributions. Regularisation of both this model and the Elo baseline is chosen on the latest slice of the training data.
5. **Recommendations** (`warroom/recommend.py`): ban score = opponent pick probability x (model champion strength + opponent comfort), skipping champions with fewer than 3 games; pick score uses our own comfort and model strength. Locked Fearless champions are never suggested.
6. **App** (`warroom/app.py`, `web/index.html`): stdlib HTTP server and one dependency-free HTML page. No network calls, no LLM at runtime, no paid API.

### Backtest (train on the first 70% of 1,697 games, test on the next 510, from 2025-09-13)

| Model | Log loss | Brier | Accuracy |
|---|---|---|---|
| Always blue base rate | 0.6911 | 0.2490 | 53.3% |
| Elo + side (regularisation tuned the same way) | 0.6474 | 0.2266 | 65.3% |
| Elo + side + draft (this tool) | 0.6457 | 0.2266 | 63.1% |

Draft adds +0.0017 log loss per game over a equally tuned Elo + side, 95% bootstrap CI -0.0141 to +0.0198: **no measurable gain** on this data. The UI also reports log loss when only the first 0 to 10 picks are visible (the live case); bans are not model inputs, so the gauge moves on picks. Team strength dominates a single game; the tool's value is the evidence-backed scouting, the Fearless handling and an explainable view of the draft, not a claimed predictive edge.

## Data licence

The GRID data is licensed only for this hackathon: it is **never committed here** (`.gitignore` blocks `*.zst`, `*.jsonl`, `*.parquet`, `*.sqlite`, `cache/`, and a test asserts nothing like that is tracked). The repo contains code, synthetic fixtures and screenshots of aggregate results. Teams and players in the screenshots are real pro teams from the dataset; it is not endorsed by Riot Games. No Riot artwork is used (champions are text tiles).

## JetBrains tools

Open the folder in PyCharm: the shared run configurations in `.idea/runConfigurations` (Serve War Room, Tests) work out of the box, and `.junie/guidelines.md` briefs Junie. See [docs/AI_WORKFLOW_STORY.md](docs/AI_WORKFLOW_STORY.md) for exactly how each tool and AI agent was used.

## Layout

`warroom/` package, `web/index.html` UI, `tests/` (30 tests), `docs/` (rules, data notes, idea, video script, Devpost text, AI workflow story).

MIT licensed.
