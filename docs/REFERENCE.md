# Technical reference

The README explains what War Room does. This file holds the detail behind it: how each part works, the model test, and the full list of limits.

## How it works

1. **Ingest** (`warroom/ingest.py`): one streaming pass per GRID feed (zstd JSON Lines; never loaded whole). Pick and ban events come in true draft order. Objective events are timed against the game start from `meta/games.csv`. Results, patch, sides and rosters come from the `meta/` tables. Games rolled back by `series-!started-game` and invalid sessions are dropped. Roster order in `meta/rosters.csv` is not always top-jng-mid-bot-sup, so each player's role is inferred per game by fitting every player's champion history across the whole cache (a flex champion takes the role of whoever picked it). A cache built before this change keeps the old labels: run `warroom build` again to rebuild it.
2. **Fearless detection** (`warroom/fearless.py`): a series counts as Fearless when no champion is picked twice across 3 or more games. The per-team profile also counts 2-game sweeps with no repeat. `FearlessSeries` applies the hard-Fearless lock and computes pool pinch: how much of each opposing player's top five champions is already gone.
3. **Scouting statistics** (`warroom/scout.py`, `stats.py`): Wilson 95% intervals on the pick, ban and objective rates (shown on the pick and ban tables), and empirical-Bayes shrinkage on small win-rate samples.
4. **Draft win-probability model** (`warroom/model.py`): L2 logistic regression on three kinds of input:
   - a chronological Elo difference, updated only after each game is turned into features, so no game sees its own result;
   - the blue-side edge (the model's intercept, since it always scores from blue's side);
   - a signed champion vector (blue picks +1, red picks -1).

   A half-finished draft just has fewer non-zero entries, so the same model scores the draft live and shows each champion's contribution. The regularisation of both this model and the Elo baseline is chosen on the latest slice of the training data.
5. **Recommendations** (`warroom/recommend.py`):
   - Ban score = opponent pick probability x (model champion strength + opponent comfort + how we fare against the champion), skipping champions with fewer than 3 games.
   - Pick score = our own comfort plus model strength.
   - On the draft board, the roles of our picked champions are found by assigning them to distinct roles that maximise their role frequencies, so a flex pick is placed where the team needs it. A flex pick can still land in the wrong role, and the coach can set it by hand. The other side's roles are guesses and are not shown.
   - Locked Fearless champions are never suggested.
6. **Series plan** (`recommend.plan_series`): for each role, our best champions by comfort plus model strength, tagged play early, save or expect competition from the opponent's contest score: how often they pick the champion plus half of how often they ban it. A champion with a contest score above 0.25 is never tagged hold.
7. **App** (`warroom/app.py`, `web/index.html`): a standard-library HTTP server and one dependency-free HTML page. No network calls, no language model at runtime, no paid API.

## Model test

The model is trained on the first 70% of games and tested on the next 30%, from 2025-09-13.

| Model | Log loss | Brier | Accuracy |
|---|---|---|---|
| Always blue base rate | 0.6911 | 0.2490 | 53.3% |
| Elo + side (regularisation tuned the same way) | 0.6474 | 0.2266 | 65.3% |
| Elo + side + draft (this tool) | 0.6458 | 0.2266 | 63.1% |

- Log loss and Brier score measure how close the predicted win chance is to the result. Lower is better.
- The draft model scores 0.0016 lower log loss per game than an equally tuned Elo + side model.
- The 95% bootstrap interval is -0.0142 to +0.0197. It spans zero, so the draft gives **no measurable gain** on this data.
- The Model check tab also reports log loss when only the first 0 to 10 picks are visible, which is the live case. Bans are not model inputs, so the win chance moves on picks only.
- Team strength decides most single games. The tool's value is the scouting with sample sizes, the Fearless handling and a readable view of the draft, not a better prediction.

## The printable brief

`warroom brief --html Cloud9 "Team Liquid" > brief.html` writes one page that needs no network and prints.

- Bar lengths are scaled to the widest interval on the page, so compare bars within one brief.
- Each square is one of our games on a champion, filled if we won. Past ten games, the ten squares keep the same win share and the label gives the real record.
- The border style (solid, dashed, dotted) repeats the words early, hold and contested, so the page does not rely on colour.

## Series simulator (`warroom/simulate.py`)

Plays the rest of a best-of-N 2,000 times with a fixed seed, starting from the board's locks.

- Opponent picks: one champion per role. The weight of a champion is its (champion, role) count in the opponent's last 40 games, shrunk toward the league's share of that role with a prior worth 8 games, so it can still pick off-history champions.
- Bans: each side draws five from its own bans over games with a full ban log. Bans last one game.
- Our picks: the five plan champions per role, early and contested first, save last. The comparison spends the best score first. When none of the five is open, the role takes a legal fallback (next champion from our own pool for the role, then a popular league pick) and it is locked like any pick.
- The full draft order is played: three bans each, three picks, two bans each, two picks, with first selection a coin flip each game. Both teams fill roles in a random order. We never ban our own named champions.
- Fair comparison: each series has a fixed opponent scenario (one random stream per game and decision), so the plan and the best-first order face identical opponents. The headline shows their difference with a standard error.
- Save one pick (`simulate.save_one_pick`, `/api/save_pick`): one variant per named champion of a role is forced into the first remaining game (or someone outside the five), every other pick follows the plan. Output: chance the forced champion is open at our turn, chance none of the five is open in the last game, and each named champion's chance of being open then.
- Output per role and game: the share of simulated series where none of the role's five named champions was open at our pick; and which plan champions the opponent most often picks before we play them.

## Tilt tells (`scout.tilt`)

Every game that follows the team's previous game in the same series, split by that game's result, from 2026 on (the first-selection rules changed that season), in date order.

- "Picked first" after a loss is compared with other teams in the same league(s) over the same period. The draft shows who picked first, not who chose it (under the 2026 rules the choice is side or draft order). A clear call needs the 95% Wilson range to leave out the league rate.
- Win rate and "opened with a top-10 champion" (their first pick was one of their 10 most picked before that game, once they have 50 picks) compare after-loss with after-win. A clear call needs the two 95% ranges not to overlap.
- Below 8 games in a group: "not enough data".

## Limits in full

- The draft adds no measurable predictive gain over team strength (see the model test). The model is there to explain a draft, not to call a winner.
- Ban impact on the draft board is a ranking score, not a calibrated probability.
- Replays: loading a played series sets `as_of` to that game's start, and the model, pools and recommendations only use earlier games. The plan uses one player per role (most games in the window); `players` in the API picks a substitute.
- The plan's contest score adds how often the opponent picks a champion to half of how often they ban it. It ranks champions; it is not a rate.
- The Scout panels use different windows. The main findings use the last N games with the side filter. The by-side table splits the last N games of both sides. The Fearless table uses all history. Each panel says which.
- Fearless detection is inferred from picks, not from event metadata. Two games with no repeat is weaker evidence than three.
- Objective timings exist only where the feed carries them, so some rates show no sample.
- Jungle positions are logged when a player acts, so each reading is a sample near that time, not a path. Many games have no reading at a given minute, and every line says how many it rests on.
- The series simulator plays the opponent's habits, not its strategy: it does not ban or pick against our pool on purpose, so the real risk can be higher. It does not simulate game results.
- The simulator spends one plan champion per role per game, so with five per role the last game rests on one champion. The number measures how often that last one is gone; a team that plays outside the plan earlier changes it.
- Tilt tells mix Fearless and non-Fearless series, and later games lock comfort picks for everyone. Each group shows its average game number for that reason.
- In the demo video, the draft is completed with placeholder picks so the lock step can be shown.
