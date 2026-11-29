# Rules and facts: Cloud9 x JetBrains "Sky's The Limit" 2026 (read 2026-11-29)

Pages: overview https://cloud9.devpost.com/ , rules https://cloud9.devpost.com/rules , resources https://cloud9.devpost.com/resources , submission specifics https://cloud9.devpost.com/details/submission-specifics , Discord http://c9.gg/discord , 2025 edition https://cloud9-25.devpost.com/

## Dates (Pacific)
- Registration and submission: 2026-11-17 11:00 to **2027-01-12 11:00 PST** (20:00 Spain time).
- Judging 2027-01-27 to 2027-02-03. Winners about 2027-02-08.

## Eligibility
- Individuals at the age of majority in their residence; teams; organisations. Individuals OK, Spain not excluded (excluded: Brazil, Quebec, Russia, Crimea, Cuba, Iran, North Korea, OFAC-sanctioned).
- Not for employees/families of Cloud9, Devpost, JetBrains, GRID, judges.
- Registration: "Join Hackathon" button, free Devpost account. Each registrant gets 1 All Products Pack code and 1 AI Ultimate code (email within 5 business days). Student licences not valid.

## Categories and prizes (cash USD)
1. VAL/GC: VALORANT Tactical Scouting, Utility Placement and Operator Profiler: $6,000 winner (+ GDC ticket and trip, $100 C9 gift card, JetBrains All Products 1y), $2,000 runner-up.
2. LoL: Macro Scouting and Draft Management System: same $6,000 / $2,000.
3. Event Mini Game (Rider recommended): same.
Bonus: Best AI-Powered Workflow Story $1,000 (+ gift card, JetBrains pack). Total $25k.
One category per entry. Multiple submissions allowed if substantially different.

## Must use a JetBrains tool
JetBrains IDE (PyCharm, DataGrip, WebStorm, Rider, IDEA...), JetBrains Air, or Junie. Others editors allowed alongside. Text description must say which tool did what. Committing `.idea`, `.junie` or `.air` folders is encouraged as evidence.

## Submission checklist
- Public repo (GitHub/GitLab/Bitbucket) with all source and run instructions, OSI licence file at root (LICENSE, LICENSE.md or LICENSE.txt), detectable in the repo About box.
- Working project: link or judge-accessible build (repo with install steps is accepted).
- Text description (features, JetBrains tools used and what each did).
- Methodology write-up (short).
- Demo video: **under 3 minutes**, public on YouTube, shows project working on its target device, no third-party trademarks or copyrighted music.
- Category choice. English only.
- Bonus: direct URL to a write-up (doc, blog, social post, short video, or a file in the public repo such as `AI_SHOWCASE.md`) on how JetBrains IDEs / Junie / Air were used. Judged on clarity and completeness of the JetBrains/AI tool usage.
- New or significantly updated project (new features count; bug fixes/docs do not). Must be free to test until judging ends.
- Riot content: original names/art/assets only, follow https://developer.riotgames.com/policies/general .

## Judging (equal weights)
Stage 1 pass/fail: fits theme and uses JetBrains tools. Stage 2: Technological Implementation (how thoroughly/skilfully JetBrains tools are used, non-trivial working implementation), Design (complete coherent product), Potential Impact (credible, specific real problem and audience), Quality of the Idea (novel), Presentation (video shows it working end-to-end, pitch clear). Ties broken by criteria in that order. Judges may use AI-driven analysis. Panel is Cloud9 (CEO, LoL head coach, AI engineer, SWE manager...) and JetBrains (ML engineer, YouTrack dev, architect).

## Category specifics (from Submission Specifics)
Cat 1: heatmaps, filters (team, map, player, agent, side, weapon, ability), evidence (sample size, rounds analysed), at least one data-backed insight for Cloud9, not a chatbot; GRID gives caster position and time but no ability landing spot. Extras: anti-strat solutions, self-scouting.
Cat 2: draft tendency analysis and recommendations, Fearless Draft organiser (shrinking pools in game 3/5), macro context (jungle pathing, objective setups), "how to win" counter-strategy, live draft win-rate. Questions to answer: "what pick/ban tendencies repeat for this opponent", "how does their draft shift in Fearless games 3, 4, 5".
Cat 3: under 3 min play session, simple controls, booth-ready.

## DATA LICENCE (critical)
GRID data is licensed only for building the hackathon project during the hackathon. Never commit data files or extracts (.zst, .jsonl, parquet, sqlite, copies of meta/) to the project repo; no redistribution; no commercial use; no use afterwards. Aggregate results, charts, screenshots and small excerpts for judges are fine. See DATA.md.
