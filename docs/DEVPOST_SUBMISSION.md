# Devpost submission text (paste into the form)

**Category:** Category 2 (LoL): Macro Scouting and Draft Management System
**Project name:** Fearless War Room
**Tagline:** Evidence-backed opponent scouting and a Fearless Draft organiser with a live, explainable win probability.

## Text description (features and functionality)
Fearless War Room turns the official GRID League of Legends feeds (745 series, 1,697 games across LCK, LEC, LTA and LCS, 2025-26) into a coach-facing web tool.

- **Scout**: pick an opponent, get insights that each cite their sample size and a 95% interval, pick and ban tables, first-blood/dragon/Herald/Void Grub/tower/Baron tendencies with median times, role-aware player champion pools, and a Fearless profile (win rate and distinct picks by game number in Fearless series).
- **Draft board**: the real 20-step draft sequence, a live win probability with the per-champion drivers, ban and pick recommendations on our turn with evidence, and a Fearless series tracker that locks picked champions across games. The pool pinch panel shows how much of each opposing player's top five is locked.
- **Model tab**: out-of-time backtest against Elo and base-rate baselines with a bootstrap interval. Result stated plainly: the draft adds no measurable gain over a tuned Elo + side baseline (+0.0017 log loss, 95% CI -0.014 to +0.020), and the UI says so.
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
