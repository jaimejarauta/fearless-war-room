# Fearless War Room

Before a best-of-5, War Room tells a League of Legends coach what the opponent keeps repeating and which of our champions to play early and which to save for games 3 to 5, with the number of games behind each finding.

Example, Team Liquid's last 40 games: they won all 6 games where they picked Naafiri, and took the first Herald in 29 of 39 games (74%) but the first Void Grubs in 15 of 40 (38%). Small samples, so read them as leads, not rules.

Pre-series scouting and a Fearless draft planner for League of Legends coaches, built on the official GRID data (1,697 games from the LoL feeds, after rollbacks and invalid sessions are dropped, LCK/LEC/LTA/LCS 2025-26). Entry for the Cloud9 x JetBrains hackathon, category 2.

![Scout screen on synthetic demo data](docs/img/scout.png)

## What it answers

- **Scout:** what does this opponent repeat? Picks, bans and first picks, by side and by patch, with the number of games next to every finding and a 95% interval on pick and ban rates.
  - Early game: first dragon, Herald, grubs, tower and Baron, and where their jungler is at 1:30, 2:30 and 3:15.
  - Players: pools by role.
  - Fearless: their record and picks by game number (later games have few series, so read the counts), and game 3 against game 1 of the same series.
- **Series plan:** which of our champions to spend early and which to hold for games 3 to 5. Inside each role, the champions the opponent picks or bans most often are marked contested: if they take one first, it is gone for us. A champion in our plan is never also suggested as a ban. One they rarely touch is the reserve. Each role also reports how many champions we have 2+ games on, and warns when a best-of-5 would force off-pool picks.
- **Draft board:** "Load a played series" opens the board at game 3, 4 or 5 of a real Fearless series with the earlier picks already locked, so the pool pinch shows without entering 20 or 40 champions. The 20-step draft, a live win probability with the champions and team strength driving it, and ban or pick suggestions on our turns. Ban suggestions use the opponent's habits and our own record against each champion, so they differ by team. Locking a game removes its picks for the rest of the series, and the pool pinch shows how much of each opposing player's top five is already gone.
- **Series brief:** `warroom brief <ours> <theirs>` prints the same findings as Markdown: what they repeat, objective timing and early jungle position, ban suggestions that fit our plan, and our champions by role as early, hold or contested. `--demo` briefs say they are synthetic.
- **Model check:** the out-of-time backtest below.

![Series plan](docs/img/plan.png)
![Draft board](docs/img/draft.png)

## Example

`warroom brief "Cloud9" "Team Liquid"` on the real data (excerpt, last 40 games of the opponent):

```
- In the 23 series that reached game 3 (both games recorded), they won game 3 in 12 and game 1 in 14. Series that ended earlier are left out, so this says little about whether they get worse later in a series.
- Consider banning Ryze, Lee Sin, Ornn: they pick them often, they do well with them or we do badly against them, and we do not plan to play them.
- Their jungler is most often on: own top side at 1:30 (10 of 21), own bot side at 2:30 (4 of 10), own top side at 3:15 (12 of 37). Counts are games with a position reading near that time.
- In 19 games their first big objective was the dragon (median 7:48). In those games their jungler is near the pit 60 to 90 seconds before it in 6 of 13 games with a reading. That is where he was then, not where he was heading.

| Role | Early (they contest it) | Hold (for the last three games) | Contested, expect it gone |
| top  | Gnar (3-1), Varus (1-0) | Camille (2-1), Kennen (1-0), Aatrox (1-0) | -   |
```

![Series brief](docs/img/brief.png)

`warroom brief --html Cloud9 "Team Liquid" > brief.html` writes the page above. It is one file, needs no network and prints. Bar lengths are scaled to the widest interval on the page, so compare bars within one brief. Each square is one of our games on a champion, filled if we won; past ten games the ten squares keep the same win share and the label gives the real record. The border style (solid, dashed, dotted) repeats the words early, hold and contested, so the page does not rely on colour.

## Quickstart

The official data is licensed to registered hackathon participants only: register on Devpost before using it (see docs/DATA.md). `--demo` needs no data, so try it first:

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -e '.[dev]'   # Python 3.12+
warroom serve --demo                # http://127.0.0.1:8780, synthetic data, says so in the header
warroom brief --demo "Alpha Esports" "Bravo Gaming" > brief.md
```

With the official data:

```bash
# Official data goes next to the repo, never inside it (licence, see below)
git clone --depth 1 --filter=blob:none --sparse https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git ../stl-hackathon-2026-grid-starter
git -C ../stl-hackathon-2026-grid-starter sparse-checkout set lol meta     # about 400 MB

warroom build      # streams the LoL feeds into a git-ignored cache, about 75 s
warroom serve      # http://127.0.0.1:8780
warroom brief "Cloud9" "Team Liquid" > brief.md   # series brief to paste to the players
```

`warroom serve --demo` runs on synthetic data and says so in the header; the Scout, plan and draft screenshots above come from it. The brief screenshot is rendered from the real feed. `pytest` needs no GRID file.

## How it works

1. **Ingest** (`warroom/ingest.py`): one streaming pass per GRID feed (zstd JSON Lines; never loaded whole). Pick/ban events come in true draft order; objective events are timed against the game start from `meta/games.csv`; results, patch, sides and rosters come from the `meta/` tables. Games rolled back by `series-!started-game` and invalid sessions are dropped. Roster order in `meta/rosters.csv` is not always top-jng-mid-bot-sup, so each player's role is inferred per game by fitting every player's champion history across the whole cache (a flex champion takes the role of whoever picked it). A cache built before this change keeps the old labels: run `warroom build` again to rebuild it.
2. **Fearless detection** (`warroom/fearless.py`): a series is Fearless when no champion is picked twice across 3+ games; the per-team profile also counts 2-game sweeps with no repeat. `FearlessSeries` applies the hard-Fearless lock and computes pool pinch.
3. **Scouting statistics** (`warroom/scout.py`, `stats.py`): Wilson intervals on the pick, ban and objective rates (shown on the pick and ban tables), empirical-Bayes shrinkage on small win-rate samples.
4. **Draft win-probability model** (`warroom/model.py`): L2 logistic regression on a chronological Elo difference (updated only after each game is featurised, so no leakage), the blue-side edge (the model's intercept, since it always scores from blue's side) and a signed champion vector (blue picks +1, red picks -1). A half-finished draft just has fewer non-zero entries, so the same model scores the draft live and exposes per-champion logit contributions. Regularisation of both this model and the Elo baseline is chosen on the latest slice of the training data.
5. **Recommendations** (`warroom/recommend.py`): ban score = opponent pick probability x (model champion strength + opponent comfort + how we fare against the champion), skipping champions with fewer than 3 games; pick score is only our own comfort plus model strength. On the draft board, the roles our picked champions fill are found by assigning them to distinct roles to maximise their role frequencies, so a flex pick is placed where the team needs it. A flex pick can still land in the wrong role, and the coach can set it by hand. The other side's roles are guesses and are not shown. Locked Fearless champions are never suggested.
6. **Series plan** (`recommend.plan_series`): for each role, our best champions by comfort plus model strength, tagged early, hold or contested from how often the opponent picks or bans them (never hold one whose contest score is above 0.25: how often they pick it plus half of how often they ban it).
7. **App** (`warroom/app.py`, `web/index.html`): stdlib HTTP server and one dependency-free HTML page. No network calls, no LLM at runtime, no paid API.

### Backtest (train on the first 70% of games, test on the next 30%, from 2025-09-13)

| Model | Log loss | Brier | Accuracy |
|---|---|---|---|
| Always blue base rate | 0.6911 | 0.2490 | 53.3% |
| Elo + side (regularisation tuned the same way) | 0.6474 | 0.2266 | 65.3% |
| Elo + side + draft (this tool) | 0.6458 | 0.2266 | 63.1% |

The draft model scores 0.0016 lower log loss per game than an equally tuned Elo + side model, with a 95% bootstrap interval of -0.0142 to +0.0197, which spans zero: **no measurable gain** on this data. The UI also reports log loss when only the first 0 to 10 picks are visible (the live case); bans are not model inputs, so the gauge moves on picks. Team strength dominates a single game; the tool's value is the evidence-backed scouting, the Fearless handling and an explainable view of the draft, not a claimed predictive edge.

## Limits

- The draft adds no measurable predictive gain over team strength (see the backtest). The model is there to explain a draft, not to call a winner.
- Ban impact in percentage points is a heuristic score, not a calibrated probability.
- The plan's contest score adds how often the opponent picks a champion to half of how often they ban it. It is a ranking aid, not a rate.
- The Scout windows differ by panel: the main findings use the last N games with the side filter, the by-side table splits the last N games of both sides, and the Fearless table uses all history. Each panel says which.
- Fearless detection is inferred from picks, not from event metadata. Two games with no repeat is weaker evidence than three.
- Objective timings exist only where the feed carries them; some rates show no sample.
- Jungle positions are logged when a player acts, so each reading is a sample near the time, not a path. Many games have none at a given minute, and every line says how many it rests on.
- The series plan ranks our champions; it does not simulate the opponent's replies.

## Data licence

The GRID data is licensed only for this hackathon: it is **never committed here** (`.gitignore` blocks the data formats and `cache/`, and a test asserts nothing like that is tracked). The Scout, plan and draft screenshots come from synthetic fixtures; the brief screenshot shows findings computed from the real feed, with no raw data. Not endorsed by Riot Games; no Riot artwork is used.

## JetBrains tools

Open the folder in PyCharm, set the project interpreter to a virtual environment where `pip install -e '.[dev]'` has run, and use the shared run configurations in `.idea/runConfigurations` (Tests; Serve War Room also needs the cache from `warroom build`), `warroom.http` holds one-click requests for the PyCharm HTTP Client (start Serve War Room, then run them), and `.junie/guidelines.md` briefs Junie. See [docs/AI_WORKFLOW_STORY.md](docs/AI_WORKFLOW_STORY.md) for exactly how each tool and AI agent was used.

## Layout

`warroom/` package, `web/index.html` UI, `tests/`, `docs/` (rules, data notes, idea, video script, Devpost text, AI workflow story).

MIT licensed.
