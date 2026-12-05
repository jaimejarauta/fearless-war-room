# Devpost submission text (paste into the form)

**Category:** Category 2 (LoL): Macro Scouting and Draft Management System
**Project name:** Fearless War Room
**Tagline:** Before a best-of-5: what the opponent repeats, and which of our champions to play early and which to save.

## Text description (features and functionality)
Fearless War Room turns the official GRID League of Legends feeds (LCK, LEC, LTA and LCS, 2025-26) into a coach-facing web tool.

- **Scout:** insights that each cite their sample size (rates carry a 95% interval; jungle and objective findings show counts only), pick and ban tables, tendencies split by side and by patch, first-objective rates with median times, early jungle position at 1:30, 2:30 and 3:15 and whether the jungler is at the pit before their first big objective, role-aware player pools, and a Fearless profile by game number (2-0 sweeps included).
- **Series plan:** for a best-of-5, which champions to spend early because the opponent contests them, and which to hold for games 3 to 5. Flags roles where our pool is too shallow for five games.
- **Draft board:** the 20-step draft, a live win probability with its drivers, ban and pick suggestions that use our own record against each champion, and a Fearless tracker that locks picks across games.
- **Series brief:** `warroom brief --html` writes a one-page, offline sheet for the players: the opponent's repeated picks with intervals, and our champions by role as early, hold or contested.
- **Model check:** out-of-time backtest against Elo and base-rate baselines. The draft adds no measurable gain over a tuned Elo + side baseline (0.0017 lower log loss on this split, 95% CI -0.014 to +0.020), and the UI says so.

It answers the two coaching questions in the brief: "what pick/ban tendencies repeat for this opponent?" and "how does their draft shift in Fearless games 3 to 5?".

## Methodology write-up
Streaming ingest of GRID feeds (draft order from pick/ban events, objective times from the clock, results/rosters from `meta/`), Fearless series detected from data, Wilson intervals and empirical-Bayes shrinkage for small samples, ban rates over games with complete ban records only, role re-assignment per game from champion usage, chronological Elo (no leakage) plus side plus signed champion vector in an L2 logistic regression with regularisation (also for the baseline) tuned on the most recent training slice, and ban/pick scores = opponent pick probability x (model strength + comfort). No LLM or network call at runtime. Full details in the README.

## JetBrains tools used and what each did
- **PyCharm**: [OWNER: describe what you actually did, e.g. opened the project, ran the shared run configurations in `.idea/runConfigurations` (Tests, Serve War Room), used the pytest runner and debugger on the ingest and model code. Delete anything you did not do.]
- **Junie**: guidelines in `.junie/guidelines.md`; used for [OWNER: fill in, e.g. refactors, test generation].
- **JetBrains Air**: [OWNER: fill in or delete].
Other AI agents (Claude Code, Codex, Gemini) are described in `docs/AI_WORKFLOW_STORY.md`.

## Links
- Repo (public, MIT): [paste GitHub URL]
- Demo video (YouTube, under 3 min): [paste URL]
- Working build: the repo with install steps (README quickstart); data comes from the official starter repo, no key needed. A synthetic `--demo` mode runs without it.
- Bonus (Best AI-Powered Workflow Story): direct URL to `docs/AI_WORKFLOW_STORY.md` on GitHub: [paste URL]

## Built with
Python, scikit-learn, NumPy, zstd, stdlib HTTP server, vanilla JS/HTML, PyCharm, GRID data.
