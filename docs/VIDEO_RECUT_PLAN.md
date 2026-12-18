# Video recut plan (series simulator and tilt tells)

Not cut yet. The live video (v4, 1:47) stays until the owner re-cuts it. Submissions can be edited until 2027-01-12 11:00 PST (20:00 Madrid), per the rules notes in `docs/RULES.md`; re-read https://cloud9.devpost.com/rules by hand before uploading, since Devpost blocks automated reads.

Target: 2:15 to 2:30 (the limit is under 3:00). Same style as `docs/VIDEO_SCRIPT.md`: `?anon=1`, one sentence per caption, at most three numbers, plain words.

## Change the opening (hackathon-winning-patterns rule 1)

| Time | Scene | Voice-over |
|---|---|---|
| 0:00 | Title card: "Game 5. Your jungler has no champions left." | It is game 5 of a Fearless series. Every champion your jungler practised is gone. Can you see that coming before game 1? |

This replaces the current "spreadsheet" opening. The rest of the Scout scene stays.

## New shot A: tilt tells (after the Scout scene, ~12 s)

| Scene | Voice-over | Callout |
|---|---|---|
| Scout for G2 (shown as a neutral label), zoom on "The game after a loss vs the game after a win", first row | Scout also checks what they do right after losing. Most teams take first pick next. This one took it in only 9 of 20 games. | "League after a loss: 79%", at the grey note |

Fallback if G2 is not wanted: Team Liquid shows the honest "no clear difference" state. That shot is weaker; use it only to show the trust feature in one sentence ("and when there is no pattern, it says so").

## New shot B: the series simulator (replaces most of the current Series plan scene, ~20 s)

| Scene | Voice-over | Callout |
|---|---|---|
| Series plan, Cloud9 against Team Liquid (labelled), zoom on the big 68% | Now the series plan. It plays the whole series two thousand times, with the opponent drafting from its own habits. If it reaches game 5, our jungler has none of his planned champions left in 68 percent of them. | "2,000 simulated series", under the number |
| Zoom on the role table, game 4 and game 5 columns, then the "taken" tags | It shows when each role runs dry, and which of our champions they tend to take first. | "Ezreal: taken before we play it in 40%", at that tag (check the live number at capture time) |
| Open "Inputs and assumptions" | Every number shows what it assumes. | |

Then keep the existing click-a-row reason shot, shortened to one sentence.

## Capture notes

- `capture.py` needs two new scenes: `scout_tilt` (Scout, G2, scroll to the tilt table) and `plan_sim` (Series plan, Cloud9 vs Team Liquid, wait for `#p_sim` to be replaced, about 1 s).
- The simulator uses a fixed seed, so 68% (C9 vs Liquid, no locks, last 40 games, cache built 2026-12) is stable across captures. If the cache is rebuilt, re-read the number and update the voice line.
- The open owner item about Junie in `narration.py:46` still applies: fix it in the same recut.
- After the recut: update the README and `docs/DEVPOST_SUBMISSION.md` links, and paste the two new bullets into the Devpost text by hand.
