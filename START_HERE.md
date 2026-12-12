# START HERE

Fearless War Room (Cloud9 x JetBrains, Category 2). Run: `uv run pytest` (118 tests). Owner steps: `OWNER_STEPS.md`. History: `HANDOFF.md`.

## Audit status (Codex audit 14, verdict NOT READY; code and doc items fixed, the rest is yours)

Fixed in code: `warroom.http` uses `Cloud9` (no sponsor suffix) and has a `/api/series` request, with a test; the played-series loader sets the recorded first selection and shows date and event in each menu entry; first-objective macro findings whose 95% interval still holds an even split (Liquid first Void Grubs 15/40) are tagged "lead" with a small-sample caveat, not "weak spot".

Owner only:
1. Trademark in the video: fixed in the recut. The rules only say "no third-party trademarks", so the cut now shows no real team or player names: `capture.py` opens the app with `?anon=1` (display layer only: teams become "Opponent A, B...", the Scout opponent is "Opponent P", players "Player N"), and `cards.py`'s brief is relabelled the same way. Cloud9 and JetBrains (the sponsors) stay. Champion names remain (game data from the organizers, no logos or Riot art). Re-upload `docs/video/out/fearless-war-room-demo.mp4` to YouTube and replace the link in the Devpost form.
2. Publish: confirm the pushed repo is public with MIT detected, the demo video is public on YouTube, and the Devpost form links (build, bonus URL, video) open when logged out.
3. Audit minors still open: methodology text for two-game sweeps (`docs/DEVPOST_SUBMISSION.md:27`); video says Junie "follows the guidelines" while the text says no Junie task ran (`docs/video/narration.py:46`, needs a recut); README should say Node is needed for the frontend tests.
4. Not verifiable here: eligibility, GRID permission, a clean rebuild from raw data (starter data absent), the 75-second estimate. Optional: one real PyCharm debugging or Junie session for the bonus.
