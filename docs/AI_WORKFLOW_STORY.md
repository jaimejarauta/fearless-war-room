# AI-powered workflow story: how Fearless War Room was built

Honest summary: this was a one-person project orchestrating several AI agents. The JetBrains part is marked where the human owner must confirm what they actually used; nothing below claims a tool was used unless it was.

## Division of labour
| Tool | Role | Evidence |
|---|---|---|
| **Claude Code** (Claude Sonnet) | Read the rules and data docs, drafted the architecture, wrote the ingest, model, scouting, server and UI code and the 30 tests, ran the data end to end and fixed bugs it found | git history, `docs/RULES.md`, `docs/DATA.md` |
| **Gemini** (free tier, via the Antigravity CLI, "plan" mode, no tools) | Acted as a judge panel: scored three candidate ideas against the five criteria and named the biggest risk of each. Its feedback picked the LoL category and added the macro context, empirical-Bayes shrinkage and honest backtest features | `docs/IDEA.md` has the verdict verbatim |
| **Codex** (read-only) | Independent code review for bugs and rule compliance before the first commit | findings and fixes listed below |
| **PyCharm / Junie / Air** | [OWNER: confirm. Suggested: open the repo in PyCharm, run the committed "Tests" and "Serve War Room" configurations, step through `warroom/ingest.py` in the debugger, and let Junie propose one refactor or test. Describe exactly what you did and commit `.idea` / `.junie`] | `.idea/runConfigurations`, `.junie/guidelines.md` |

## Problems the agents hit, and how they were solved
1. **The data download.** A full `git clone` of the 1.4 GB starter repo crawled at about 1 MB/s. The agent killed it and fetched only the 745 LoL feeds and `meta/` tables in parallel with curl (8 minutes), because the Val data is not needed for this category.
2. **Silent data bug 1: half the objective timings were missing.** The first full build produced objectives for only 728 of 1,697 games. Debugging one feed showed some games never emit a `game-started-gameClock` event keyed to their own game ID. Fix: take the game start from `meta/games.csv` (verified equal to the clock event where both exist). Now 1,697 of 1,697.
3. **Silent data bug 2: wrong roles.** The first screenshot showed Team Liquid's jungler listed as "TOP" and their ADC as "JNG". `meta/rosters.csv` is not always in role order. The agent replaced the order assumption with a data-driven assignment (best permutation of the five champions over five roles from usage frequencies, iterated) and added a test with a scrambled roster.
4. **An honest model result.** A champion-vector model initially looked like it beat Elo + side (+0.0065 log loss). The Codex review pointed out the baseline was not tuned like the draft model; once it was, the gain shrank to +0.0017 with a bootstrap interval that includes zero. An extra "player comfort" feature did not help either. Regularisation is chosen on a validation slice of the training data, never on the test set, and the UI reports the null result and the live (partial-draft) numbers instead of claiming an edge.
5. **Licence safety.** The data licence forbids committing any data. The agent added ignore rules, wrote a test asserting no data file is tracked, kept tests on synthetic data, and put the agents' own guidance into `.junie/guidelines.md`.

## What worked and what did not
- Having a second model (Gemini) score the ideas before coding stopped over-investing in the flashy VALORANT heatmap idea, which would have had no map art.
- Agents are good at wiring and tests, and weak at noticing semantic data traps (problems 2 and 3 were found only by looking at real output). The rule that saved the project: look at a real screenshot of real data before trusting any number.
- Cost: no paid API. Gemini free tier for the idea review; Claude and Codex through the owner's existing subscriptions.

## Codex review (before first commit)
Codex (read-only sandbox) returned 15 findings. Verified and fixed:
- Draft endpoint accepted illegal drafts (locked champion picked, duplicates, unknown champions, wrong turn) and malformed JSON escaped the error handler: now validated, returns HTTP 400, with tests.
- Draft order assumed blue always has first selection, but 239 red-first drafts exist in 2026: added a first-selection control.
- Baseline Elo model was not tuned like the draft model, inflating the headline gain (+0.0065, really +0.0017): fixed and re-reported.
- Backtest scored completed drafts while the product shows partial drafts: added log loss by number of picks revealed, and corrected the script (bans are not inputs).
- 26 games with incomplete ban records inflated ban-rate denominators; negative-score ban suggestions shown as gains; scout side filter only applied to part of the page; "Lock game" allowed on partial drafts; stale recommendations could add duplicates; quotes not escaped in HTML attributes; the data-licence test missed CSV extracts and ignored git failures; the role-assignment test was too weak. All fixed or strengthened.
- Items about missing repo/video links and unverified JetBrains usage are owner tasks and are tracked in `OWNER_STEPS.md`.
Codex confirmed no Riot artwork and no data files in the staged tree, and that Elo is updated only after a game is scored.
