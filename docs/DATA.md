# GRID data access (checked 2026-11-29)

## Short answer
No API key and no separate GRID account are needed for the hackathon. Cloud9 published the official data as a **public GitHub repo**: https://github.com/cloud9esports/stl-hackathon-2026-grid-starter (linked from the Resources tab as "Official Esports Data GRID Hackathon Data Access"). The data licence grants use rights to eligible, registered hackathon participants, so register on Devpost before using it (this also gives you submission access and the JetBrains trial codes); public GitHub visibility alone is not a licence grant. The full GRID API docs (https://docs.grid.gg/public/documentation) are linked as optional reference; the starter repo is what the hackathon actually distributes. Rules say GRID data is optional in every category.

## What is in the repo (about 1.4 GB, no file over 3 MB, zstd JSON Lines)
| Folder | Content | Files |
|---|---|---|
| `lol/` | LoL series event feeds (LCK, LEC, LTA North/South, LCS, 2025-2026) | 745 |
| `val/` | VALORANT series event feeds (VCT Americas, Masters, Game Changers) | 857 |
| `val-ability-supplements/` | ability cast position/aim for each VALORANT series | 856 |
| `meta/` | CSV: tournaments, teams, players, characters, games (results, patch, sides), rosters | 6 |

Cloud9 teams appear as Cloud9 (VCT Americas), Cloud9 GC (Game Changers), Cloud9 Kia (LCS).
Python 3.14 reads `.zst` with the standard library (`compression.zstd`); older Pythons use `pip install zstandard`.

## Licence rules that shape the repo
- Data licensed only for building the hackathon project, during the hackathon. No redistribution, no commercial use, no later use.
- NEVER commit data or extracts (zst, jsonl, parquet, sqlite, copies of `meta/`) to the project repo, even private. Clone it next to the project and point `STL_DATA_DIR` at it. Aggregates, charts, screenshots and small excerpts for judges are fine.
- This project therefore ships only code and synthetic fixtures. Tests assert that no data file is git-tracked.
- If an AI tool allows opting out of training/retention on inputs, it must be turned on (relevant for Gemini: only aggregate numbers are sent, never raw feeds, and nothing in this project calls an LLM at runtime).

## What the LoL feed gives us (verified on real files)
- `team-picked-character` / `team-banned-character` in true draft order (up to twenty a game, but some games have gaps, so do not assume a full set), with side, team id, champion id and name; `seriesState.games[0].id` gives the game.
- `meta/games.csv`: winner, patch, sides, scores, `session_valid` flag. `meta/rosters.csv`: five active players per team and game. Order is not reliably top, jng, mid, bot, sup, so roles are inferred per game from the champions each player has played before. Caches built earlier keep the old role labels: rebuild them with `warroom build`.
- Player positions (`actor.state.game.position`, plus team states) as map coordinates, about every few seconds per active player.
- Objective events with timestamps (`player-completed-slayRiftHerald`, `...slayVoidGrub`, drakes, Baron, Atakhan, `player-destroyed-tower`), first blood, game clock.
- Fearless series are detected from the data (no champion picked twice in a series of 3+ games), not assumed.

## Limits
- No champion roles or ability data in the feed; roles are inferred from which champions each player plays. Player positions are in the feed, but only when a player acts (and for everyone in full-state events), so early jungle readings are sparse samples; War Room reads them at 1:30, 2:30 and 3:15 and before the first big objective, and always shows how many games each count rests on.
- 58 series are `valid: false`; we skip invalid sessions. Three files hold two feed sessions.
- Times are derived from wall-clock deltas since `game-started-gameClock` (pauses not removed).

## What would unblock more
Nothing is blocked for the LoL category. VALORANT work (category 1) would use `val/` and the supplements from the same repo.
