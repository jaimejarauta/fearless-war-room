# Fearless War Room

War Room helps a League of Legends coach prepare a best-of-5 series.
It shows what the opponent keeps doing, and which of our champions to play early and which to save for the last games. Every finding says how many games it rests on.

- Demo video: https://youtu.be/k87680vyV0c
- Repository: https://github.com/jaimejarauta/fearless-war-room

Built for the Cloud9 x JetBrains hackathon, category 2, on the official GRID match data: 1,697 pro games from the LCK, LEC, LTA and LCS, 2025 to 2026. No AI model, API key or network call is involved when it runs.

```mermaid
flowchart LR
    A[Official match data] --> C[(Local cache)]
    C --> S[Scout: what do they repeat?]
    C --> P[Series plan: what do we play early?]
    C --> D[Draft board: what do we ban or pick now?]
    C --> B[Printable brief for the players]
```

![Scout screen on synthetic demo data](docs/img/scout.png)

## Three words first

- **Best-of-5:** a series where the first team to win three games wins.
- **Fearless:** a series rule. Once a team plays a champion, neither team can pick it again for the rest of the series. So every pick spends a champion.
- **Contested:** a champion the opponent often picks or bans. If they take it first, it is gone for us.

## What it answers

The examples below are Team Liquid's last 40 games, from the real data.

1. **What does this opponent keep doing?** (Scout tab)
   - It lists their most repeated picks and bans, with the number of games behind each.
   - Real answer: they picked Rakan in 9 of 40 games and won 7 of those. They won all 6 games where they picked Naafiri.
   - It also reads the early game: they took the first Herald in 29 of 39 games, but the first Void Grubs in only 15 of 40.
   - It shows where their jungler usually is at 1:30, 2:30 and 3:15, and each player's champion pool.
   - It compares the game right after they lose with the game right after they win: who picked first, whether they won, and whether they opened with a comfort champion. Below 8 games in either group it says "not enough data".
   - Real answer: it only calls a difference when the data supports it. Since 2026 the draft shows who picked first, not who chose it, so each team is compared with other teams in its own league over the same period. G2 picked first after a loss in 3 of 10 LEC games against 43% for LEC teams, which is no clear difference.
   - With this, you can prepare for their habits and see how much evidence is behind each one.
2. **Which of our champions do we play early, and which do we save?** (Series plan tab)
   - For each role, it tags our champions as play early, save or expect competition. It uses one player per role (the one with the most games), and says whose games it used.
   - Play early: the opponent often picks or bans it, so play it before they do. Save: they rarely touch it, so it should still be open in games 3 to 5. The table shows the counts behind each call (their picks and bans out of their games).
   - It warns when a role has fewer champions we have played at least twice than games left.
   - Real answer for Cloud9 against Liquid: play Gnar early in top, hold Camille.
   - With this, you can plan five drafts at once instead of one at a time.
   - **If the series goes the distance:** above the plan, the app plays the rest of the series 2,000 times. Each game follows the real draft order. The opponent bans and picks from its own habits, we follow the plan, and Fearless locks carry over. When none of our five named champions for a role is open, that role picks a legal fallback from our own pool, and it is locked too. It says how often each role has none of its five left in each game, and compares the plan with spending the best score first against the same simulated opponents.
   - Real answer for Cloud9 against Liquid: if it reaches game 5, our jungler has none of his five named champions open at his pick in 69% of simulated series. Playing the best score first instead is 71%, only a small difference. The inputs and assumptions sit under the number.
   - **Save one pick for game 5:** below it, pick a role and the champion we spend in game 1. For the jungler, spending any one of the five in game 1 leaves none of the five open in game 5 in about 67% to 74% of series, against 37% if game 1 is played with someone outside the five. It shows which named champion most often survives (Wukong, about 25%). Every row uses the same simulated opponents.
3. **What do we ban or pick right now?** (Draft board tab)
   - Click bans and picks as the draft happens. The board suggests the next ban or pick and shows a live win chance.
   - When a game ends, lock it: its champions are gone for the rest of the series.
   - "Load a played series" opens a real series at game 3, 4 or 5, with the earlier picks already locked; best-of-three deciders are marked and end the series at game 3. The last entry is a made-up Game 5 with 40 locked champions, to show how Fearless shrinks the pool.
   - With this, you can see how the shrinking champion pools change the advice.
4. **What do we hand to the players?** (`warroom brief`)
   - One printable page: what they repeat, objective timing, suggested bans that fit our plan, and our champions by role.
   - With this, you can give the players the plan on one sheet.

![Series plan](docs/img/plan.png)
![Draft board](docs/img/draft.png)

**Does the draft predict the winner?** Not on its own. We tested the win-chance model on later games it had not seen. Adding the draft gave no clear gain over team strength alone, and the Model check tab says so. The draft terms are shown to explain a draft, not to call a winner.

## Quickstart

You need Python 3.12 or newer. Start with the demo data, which needs no download:

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -e '.[dev]'
warroom serve --demo                 # open http://127.0.0.1:8780 (made-up data, the header says so)
warroom brief --demo "Alpha Esports" "Bravo Gaming" > brief.md
```

With the official data (for registered hackathon participants only, see [docs/DATA.md](docs/DATA.md)):

```bash
# the data goes next to the repo, never inside it
git clone --depth 1 --filter=blob:none --sparse https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git ../stl-hackathon-2026-grid-starter
git -C ../stl-hackathon-2026-grid-starter sparse-checkout set lol meta     # about 400 MB

warroom build                                      # reads the match data into a local cache, about 75 s
warroom serve                                      # http://127.0.0.1:8780
warroom brief "Cloud9" "Team Liquid" > brief.md    # the brief, as text
warroom brief --html Cloud9 "Team Liquid" > brief.html   # the brief, as a printable page
```

A cache built by an older version keeps older player roles: run `warroom build` again to rebuild it.

To run the tests: `pytest`. They use made-up data and need no GRID file. The frontend checks need Node.js (they skip without `node`); the full suite also needs a writable temp folder and loopback access.

The Scout, plan and draft screenshots use the demo data. The brief below uses the real data.

![Series brief](docs/img/brief.png)

## How it works

1. **Read the matches.** `warroom build` reads every game once: picks and bans in draft order, objectives with their times, results, sides and rosters. It also works out each player's role from their champion history.
2. **Find Fearless series.** A series counts as Fearless when no champion is picked twice across three or more games.
3. **Count with care.** Pick, ban and objective rates come with the number of games, and pick and ban rates with a 95% range. Small win records are pulled toward average so a 2-0 record does not look like a sure thing.
4. **Score the draft.** The win chance comes from team strength (an Elo rating, updated game by game), the side, and the champions picked so far.
5. **Suggest.** Ban suggestions weigh how often the opponent picks a champion, how well they do with it and how we do against it. Pick suggestions use our own results on the champion. The series plan tags each of our champions by how often the opponent picks or bans it.

The formulas, the model test and the full list of limits are in [docs/REFERENCE.md](docs/REFERENCE.md).

## Limits

- **The draft does not predict the winner.** Team strength decides most single games. The draft terms are small and noisy.
- **Small samples.** Many findings rest on a few games. Read them as leads, not rules.
- **Jungle positions are samples, not paths.** The data logs a position when a player acts, so many games have no reading at a given minute. Each line says how many it rests on.
- **Roles can be wrong.** A champion played in several roles can be placed in the wrong one. On the draft board, you can set our roles by hand. The opponent's roles are guesses and are not shown.
- **The simulation plays habits, not a coach.** The opponent picks from its own history; it does not plan against our pool. Game results are not simulated, so each number reads "if the series reaches that game".
- **Most teams show no tilt.** Across the 11 teams with enough games since 2026, only one clear tell appears (Disguised, who picked first).

## Data licence

The GRID data is licensed only for this hackathon. It is **never committed here**: `.gitignore` blocks the data formats and the `cache/` folder, and a test checks that nothing like it is tracked. The brief screenshot shows findings computed from the real data, with no raw data. Not endorsed by Riot Games. No Riot artwork is used.

## JetBrains tools

- **PyCharm:** open the folder, set the interpreter to a virtual environment where `pip install -e '.[dev]'` has run, and use the three shared run configurations in `.idea/runConfigurations`. **Tests** runs the test suite. **Serve War Room (Demo)** starts the app on made-up data, so it works right after opening the repo. **Serve War Room** starts it on real data (it needs the cache from `warroom build`).
- **HTTP Client:** `warroom.http` holds one request per server endpoint. Start Serve War Room, then run them from PyCharm.
- **Junie:** `.junie/guidelines.md` gives Junie the project rules.

[docs/AI_WORKFLOW_STORY.md](docs/AI_WORKFLOW_STORY.md) explains how each tool and AI coding assistant was used.

## Layout

`warroom/` the Python package, `web/index.html` the page, `tests/`, and `docs/` (rules, data notes, reference, video script, Devpost text, AI workflow story).

MIT licence (`LICENSE`).
