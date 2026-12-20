# Video recut plan (save one Game 5 pick)

Not cut yet; no video was recorded or uploaded. The live video (v4, 1:47) stays until the owner re-cuts it. Submissions can be edited until 2027-01-12 11:00 PST (20:00 Madrid); re-read https://cloud9.devpost.com/rules by hand first. Target 1:50 to 2:15, same style as `docs/VIDEO_SCRIPT.md`: `?anon=1`, one sentence per caption, at most three numbers, plain words. Rebuild the cache first and re-read every number (fixed seed, so they are stable for one cache).

Idea: one decision a coach can repeat. Cut the win gauge, the G2 after-loss story and the tab tour.

## Shot list

| # | Time | Screen | Voice-over | Callout |
|---|---|---|---|---|
| 1 | 0:00 | Title card "Game 5. Does our jungler still have a champion?" | In a Fearless series every champion played is gone for good. Can you see game 5 coming before game 1? | |
| 2 | 0:08 | Series plan, Cloud9 against Team Liquid (labelled). Zoom on the table, jungle rows, then the counts column | We list five jungle champions and what Liquid did with each: picks and bans out of their games. | "Their picks and bans, out of their games" |
| 3 | 0:25 | Zoom on the big number in "If the series goes the distance" | We play the series 2,000 times, with Liquid drafting from its own habits. In about 7 in 10, none of our five jungle champions is open at game 5. | "2,000 simulated series" |
| 4 | 0:40 | "Save one pick for game 5", jungler. Dropdown on Naafiri | Now one decision. If we play Naafiri in game 1, what is left? | |
| 5 | 0:55 | Table: the two columns, Wukong row | Wukong is the one most likely to survive. If we play someone outside the five in game 1 instead, none of the five is open in game 5 in 37% of series, not 69%. | "Same simulated opponents in every row" |
| 6 | 1:15 | Switch the dropdown to Poppy, then Wukong; numbers change | Change the pick, and the answer changes. | |
| 7 | 1:30 | Open "Inputs and assumptions" | Every number shows what it assumes. | |
| 8 | 1:40 | Draft board, "Load a played series" (replay uses only earlier games) | And you can replay real series, seeing only what was known before the game. | |
| 9 | 1:50 | Closing card | One decision, with the evidence behind it. | |

## Capture notes

- `capture.py` scenes needed: `plan_sim` (Series plan, Cloud9 vs Team Liquid, wait for `#p_save` to hold a table, about 3 s) and `plan_save` (zoom `#p_save`; select `#sv_spend` Naafiri, Poppy, Wukong).
- Re-read the numbers at capture time: jungler none-open at game 5 (69%), outside-five baseline (37%), best survivor (Wukong).
- The honest result is that spending any of the five in game 1 costs about the same (67% to 74%); the picture is the contrast with playing outside the five. Do not say the plan beats best-first: it is only about 2 points better, within noise.
- Open owner item: the Junie line in `narration.py:46` still needs fixing in the same recut.
- After the recut: update the README and `docs/DEVPOST_SUBMISSION.md` video links, and paste the new bullets into the Devpost text by hand.
