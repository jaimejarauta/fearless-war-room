# Devpost submission text (paste into the form)

**Category:** Category 2 (LoL): Macro Scouting and Draft Management System
**Project name:** Fearless War Room
**Tagline:** Before a best-of-5: what the opponent repeats, and which of our champions to play early and which to save.

## Text description (features and functionality)

Before a best-of-5, a coach has to guess what the other team will pick and ban. Today that often means a spreadsheet. Fearless War Room reads the official GRID match data (LCK, LEC, LTA and LCS, 2025 to 2026) and answers in one place.

Two words first:
- **Fearless:** a series rule. Once a team plays a champion, neither team can pick it again for the rest of the series.
- **Contested:** a champion the opponent often picks or bans. If they take it first, it is gone for us.

What it shows, with Team Liquid's last 40 games as the example:

- **Scout: what does this opponent keep doing?** Their most repeated picks and bans, each with the number of games behind it. For example, they won all 6 games where they picked Naafiri. It also reads the early game: they took the first Herald in 29 of 39 games, but the first Void Grubs in only 15 of 40. It shows where their jungler usually is in the first minutes, each player's champion pool, and how their picks change from game to game in Fearless series.
- **Series plan: what do we play early, and what do we save?** For each role, our champions are tagged play early (the opponent often takes it, so play it first), save (they rarely touch it, so keep it for games 3 to 5) or expect competition, each with the opponent's pick and ban counts. It then plays the rest of the series 2,000 times against the opponent's habits and shows how often a role runs out of its five named champions, and a "save one pick" view: spend one champion in game 1 and see which named champion is still open in game 5, against the same simulated opponents. It warns when a role does not have enough champions for the games left.
- **Draft board: what do we ban or pick right now?** Click bans and picks as the draft happens. The board suggests the next one and shows a live win chance. Lock a finished game, and its champions are gone for the rest of the series. One menu opens a real series at game 3, 4 or 5 with the earlier picks already locked (best-of-three deciders are marked as such), plus a made-up Game 5 with 40 locked champions.
- **Series brief: what do we hand to the players?** `warroom brief --html` writes one printable page: what they repeat, objective timing, suggested bans that fit our plan, and our champions by role.
- **Model check: does the draft predict the winner?** Not on its own. On later games the model had not seen, adding the draft gave no clear gain over team strength. The app says so.

It answers the two questions in the category brief: which pick and ban habits repeat for this opponent, and how their picks change in later Fearless games. Every number says how many games it rests on.

## Methodology write-up

- The tool reads each game once and rebuilds the draft in order. It finds Fearless series from the data: no champion picked twice across three or more games (Scout also counts two-game sweeps with no repeat).
- Pick and ban rates come with a 95% range. Every other rate says how many games it rests on, so small samples are not oversold.
- The win chance comes from team strength (an Elo rating, updated game by game), the side, and the champions picked so far.
- Pick suggestions use our own results on a champion. Ban suggestions also use how the opponent does with it and how we do against it.
- Nothing calls an AI model or the network when the app runs.
- The formulas and the model test are in `docs/REFERENCE.md`.

## JetBrains tools used and what each did

- **PyCharm:** we developed and ran the project in PyCharm. The repo ships three shared run configurations, so anyone who opens it gets the same setup. **Tests** runs the full test suite, **Serve War Room (Demo)** starts the app on made-up data with no setup, and **Serve War Room** starts it on real data. We used PyCharm's test runner to check changes. `warroom.http` holds one request per server endpoint for the PyCharm HTTP Client, and a test runs every request against the server.
- **Junie:** `.junie/guidelines.md` gives Junie the project rules: never commit the GRID data, run tests on made-up data, no network calls when the app runs, and every number shown to a coach says how many games it rests on. No Junie task has been run yet.

Other AI coding assistants, including Codex and Gemini, are described in `docs/AI_WORKFLOW_STORY.md`.

## Links

- Repo (public, MIT): https://github.com/jaimejarauta/fearless-war-room
- Demo video (YouTube, 1:36): https://youtu.be/k87680vyV0c
- Working build: the repo with install steps (README quickstart). The data comes from the official starter repo, with no key needed. A `--demo` mode runs on made-up data without it.
- Bonus (Best AI-Powered Workflow Story): https://github.com/jaimejarauta/fearless-war-room/blob/main/docs/AI_WORKFLOW_STORY.md

## Built with

Python, scikit-learn, NumPy, zstd, standard-library HTTP server, plain JavaScript and HTML, PyCharm, GRID data.
