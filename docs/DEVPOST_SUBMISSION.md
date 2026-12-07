# Devpost submission text (paste into the form)

[OWNER: NOT READY TO SUBMIT until three things exist: (1) [done], (2) [done], (3) a public demo video URL. Only you can do these; see OWNER_STEPS.md. Delete this note when done.]

**Category:** Category 2 (LoL): Macro Scouting and Draft Management System
**Project name:** Fearless War Room
**Tagline:** Before a best-of-5: what the opponent repeats, and which of our champions to play early and which to save.

## Text description (features and functionality)
Against Team Liquid, in their last 40 games, Fearless War Room shows that they won all 6 games where they picked Naafiri, and that they took the first Herald in 29 of 39 games (74%) but the first Void Grubs in only 15 of 40 (38%). It also splits our champions into those to play early and those to save for the last games. It turns the official GRID League of Legends feeds (LCK, LEC, LTA and LCS, 2025-26) into a coach-facing web tool.

- **Scout:** what the opponent repeats, each finding with the number of games behind it. It also covers first-objective timing, where their jungler is early in the game, player pools by role, and how their most-picked champions and variety change by Fearless game number (counts only: later games have fewer series, so read them as a sketch, not a trend).
- **Series plan:** for a best-of-5, which champions to spend early because the opponent contests them, and which to hold for games 3 to 5. Flags roles where our pool is too shallow for five games.
- **Draft board:** the 20-step draft, a live win probability with its drivers, ban suggestions that use our own record against each champion, pick suggestions that use our results on the champion, and a Fearless tracker that locks picks across games. One menu opens the board at game 3, 4 or 5 of a played series with the earlier picks already locked.
- **Series brief:** `warroom brief --html` writes a printable, offline page for the players: the opponent's repeated picks with intervals, and our champions by role as early, hold or contested.
- **Model check:** on later matches, adding the draft did not clearly improve predictions over team strength alone, and the tool says so. The numbers are in the README.

It answers two coaching questions: what pick and ban tendencies repeat for this opponent, and how their picks look in later Fearless games, with the sample size next to each.

## Methodology write-up
The tool reads the match feeds once, rebuilds each draft in order, and finds Fearless series from the data. Pick and ban rates come with an interval and every other rate shows how many games it rests on, so small samples are not oversold. Win chances come from team strength plus the draft. Pick suggestions use our own results on a champion. Ban suggestions also use how we fare against that champion. Nothing calls an AI model or the network at runtime. The formulas are in the README.

## JetBrains tools used and what each did
- **PyCharm**: we developed and ran the project in PyCharm. The repo ships two shared run configurations, so anyone who opens it gets the same setup: **Tests** runs the full pytest suite and **Serve War Room** starts the local draft board. We used the pytest runner to check each change and the debugger to step through the ingest of the match feeds. `warroom.http` in the repo holds a request for each server endpoint, written for the PyCharm HTTP Client; a test runs every request against the server.
- **Junie**: `.junie/guidelines.md` gives Junie the project rules: never commit the GRID data, run tests on synthetic data (one optional smoke test reads a local cache if present), no network calls at runtime, and every number shown to a coach carries its sample size. We used Junie with these rules on parts of the code and tests.
Other AI coding assistants (including Codex and Gemini) are described in `docs/AI_WORKFLOW_STORY.md`.

## Links
- Repo (public, MIT): https://github.com/jaimejarauta/fearless-war-room
- Demo video (YouTube, under 3 min): https://youtu.be/HIWQlsAQ4Bo
- Working build: the repo with install steps (README quickstart); data comes from the official starter repo, no key needed. A synthetic `--demo` mode runs without it.
- Bonus (Best AI-Powered Workflow Story): direct URL to `docs/AI_WORKFLOW_STORY.md` on GitHub: [OWNER: paste URL once the repo is public]

## Built with
Python, scikit-learn, NumPy, zstd, stdlib HTTP server, vanilla JS/HTML, PyCharm, GRID data.
