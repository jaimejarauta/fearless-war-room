# Handoff (2026-12-04)

State: 51 tests pass (one more skips without a local GRID cache). Real-data cache builds and serves; `--demo` works without GRID. New this pass: `warroom brief` (Markdown, and `--html` one-page sheet; `warroom/brief.py`). Audit fixes: bans never overlap our plan, series warning counts games left, board picker lists every champion seen (bans too), brief carries objective timing, `--demo` output says synthetic. Round 2: the feeds do carry player positions, so ingest keeps the jungler's readings (first ten minutes) and scouting reports where he is at 1:30, 2:30 and 3:15 and before their first big objective, with sample sizes (rebuild the cache with `warroom build`, about 80 s); the plan's early/hold wording now follows games left and the board shows the server's warning; the HTML brief shows pool warnings and marks capped records. Round 3: first-objective advice is per objective (dragon, Void Grubs, Herald, each over the games where it was their first), tied jungle zones list every tied zone, the last game's rows say "play now" instead of early/hold, and the brief explains capped squares. Owner to-dos are in OWNER_STEPS.md (join Devpost, fill the `[OWNER: ...]` markers with what you really did in PyCharm/Junie, create the public repo, record the video, submit).

Not verified online: the Devpost rules pages returned 403 to automated fetch. Re-read https://cloud9.devpost.com/rules once by hand; the deadline in docs/RULES.md is 2027-01-12 11:00 PST.

## GPU COMMANDS
None. Everything runs on the Mac.
