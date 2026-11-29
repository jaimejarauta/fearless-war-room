# IDEA: choice and rationale

**Chosen: Category 2 (LoL), idea A, working title 'Fearless War Room'.**

## Candidate ideas (solo builder, strong in data/ML, Python/PyCharm, ~6 weeks, deadline 2027-01-12)
Data: public GRID starter repo, 745 LoL series (LCK, LEC, LTA, LCS 2025-26) and 857 VAL series, per-event JSONL feeds; LoL has team-picked/banned-character events, draftActions, full box scores; VAL has ability casts with position+aim, kills, positions, round states. No map artwork is provided (Riot art cannot be used), data cannot be committed.

A. LoL "Fearless War Room" (Cat 2): scouting + draft organiser. Opponent dossier (pick/ban priority by patch, side, game number in series, champion pools, flex picks), Fearless Draft organiser tracking shrinking pools across games 1-5, a draft win-probability model (gradient boosting / logistic on champion identity, side, patch, team strength Elo, trained leak-free on 745 series) giving a live win% as picks happen, a counter-strategy engine that proposes bans/picks with evidence (sample size, CI) and a backtest showing the model beats a naive baseline. Local web UI.
B. VAL "Operator and Utility Radar" (Cat 1): per-team Operator buy/possession rate, who holds it, setup positions by round time, from kill/position events; utility placement heatmaps from the ability supplement (placeables first); filters by team/map/side/agent; anti-strat suggestions; self-scouting of Cloud9. Heatmaps drawn on map bounds without game art.
C. VAL "Execute Predictor" (Cat 1): model that predicts, from the first 20 s of a round (early utility, positions, economy), whether the opponent will take A/B/default, with a coach UI showing tells and confidence; self-scouting for predictability.

Judging criteria (equal weight): Technological Implementation, Design (complete coherent product), Potential Impact (specific real problem, real audience), Quality of the Idea (novelty), Presentation (3 min video end-to-end).

## Gemini panel verdict (agy --mode plan, no tools)

### Ranking & Scorecard (1–10)

| Rank | Candidate | Tech | Design | Impact | Idea | Pres | Total |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **1** | **A. LoL "Fearless War Room" (Cat 2)** | 9 | 8 | 9 | 8 | 9 | **43/50** |
| **2** | **B. VAL "Operator & Utility Radar" (Cat 1)** | 7 | 7 | 8 | 6 | 7 | **35/50** |
| **3** | **C. VAL "Execute Predictor" (Cat 1)** | 8 | 5 | 6 | 9 | 6 | **34/50** |

**Why A leads:** It matches Cat 2's brief nearly 1:1, plays to your Python/ML strengths, needs no Riot map art, and speaks directly to the **Cloud9 LoL Head Coach** and **JetBrains ML Engineer** on the panel. Technological Implementation is also the #1 tiebreaker.

---

### Biggest Risk of Each

- **A (LoL Fearless War Room):** *Missing macro context & sparse Fearless samples.* Cat 2 explicitly asks for jungle pathing and objective setups; a draft-only tool feels incomplete to a LoL coach, and raw Game 4–5 win rates are noisy.
- **B (VAL Op & Utility Radar):** *Visual legibility & low novelty.* Without Riot map art, coordinate-bound heatmaps are hard for coaches to read, and GRID omits ability landing spots—restricting utility analysis mostly to placeables and cast origins.
- **C (VAL Execute Predictor):** *Category rubric mismatch.* High novelty, but it drops Cat 1's core deliverables (utility placement heatmaps, Operator profiler, broad filters), risking Stage 1/Design penalties while 20s default rounds have weak predictive signal.

---

### Concrete Features to Maximize Idea A's Score

1. **Macro-to-Draft Context (+Design, +Impact):** Extract early jungle pathing (first-clear quadrants/gank lanes) and Dragon vs. Voidgrub/Herald priority from GRID event feeds, pairing each draft recommendation with concrete "how to win" early-game setups.
2. **Fearless Pool-Pinch Optimizer (+Idea, +Impact):** Simulate Bo5 pool exhaustion to identify exact Game 3–5 ban/pick sequences that force opponent players off comfort champions, using empirical-Bayes shrinkage so sparse G4–5 stats stay trustworthy.
3. **Explainable Live Draft Board (+Tech, +Presentation):** Interactive pick/ban UI updating live win% with decomposed drivers (Elo, side, comfort, synergy/counters), "ban X vs. Y" counterfactual deltas, and a leak-free Brier/log-loss backtest beating an Elo-only baseline.
4. **Judge-Ready C9 Dossier & JetBrains Proof (+Presentation, +Tech Tiebreaker):** Bundle precomputed aggregate JSONs (zero raw GRID files committed) around a real Cloud9 Bo5 prep walkthrough; commit `.idea`/`.junie` and an `AI_SHOWCASE.md` detailing PyCharm, DataGrip, and Junie roles (also targeting the $1,000 bonus).

## Decision
A wins on fit to the brief, Python/ML strength, no need for Riot map art (cat 1 heatmaps would have no map background), light data (draft events plus results) and two judges who are an LoL head coach and an ML engineer. Added from the panel: macro context (first objectives, jungle first-clear proxy), empirical-Bayes shrinkage for sparse Fearless samples, explainable win% with a leak-free backtest against an Elo-only baseline, and no raw GRID data in the repo.
