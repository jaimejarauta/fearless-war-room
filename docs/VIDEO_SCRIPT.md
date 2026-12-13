# Demo video (1:56; the rules allow under 3:00, public on YouTube)

Rules: under 3 minutes, shows the project working, no third-party trademarks or copyrighted music. The cut has voice only and no music, so there is no music credit. Real team and player names are replaced with neutral labels (Opponent P, Player N) by the app's display-only `?anon=1` flag, which `capture.py` uses, and `cards.py`'s brief is relabelled to match. Cloud9 and JetBrains (the sponsors) stay. The voice and captions never name the game. The video shows only the app and repo files: no raw GRID files, no Riot artwork.

Storyline: the coach's problem, then the four screens in the order a coach would use them (Scout, Series plan, Draft board, brief), the honest model result, how to run it, the JetBrains tools, the end card. Transitions are spoken ("Here we can see...", "Now let's...", "Next...").

Style:
- It opens on a title card with one question, not on the app.
- Captions sit in a small box in the bottom band, one sentence at a time.
- Every screen is a slow zoom onto the line being spoken. No cut is shorter than about 2 s.
- Callouts are small amber notes with a thin line to the element they explain. They appear only when they add something the voice does not say, never in the caption band, for at least 2.5 s and one second per three words, and only while the zoom holds still. Each starts a little after the caption, not at the same moment. `build.py` checks all of this, and checks that the numbers in each callout are on screen in the box it points at.
- Cards are animated HTML stepped frame by frame (`docs/video/anim.py`), the app sits in a framed window and pushes in smoothly (the capture is 4K, `capture.py`), and pieces dip briefly between cuts.

The narration lives in `docs/video/narration.py`. Voice: Kokoro-82M, af_heart, speed 0.96, run locally. Champion, team and product names carry inline phonemes in the spoken text only; the captions keep the normal spelling.

| Time | Scene | Voice-over | Callout |
|---|---|---|---|
| 0:00 | Title card: "Cloud9 x JetBrains hackathon", Fearless War Room, "What will the other team pick, and which champions should we save for the last games?" | Before a best-of-five, a coach has to guess what the other team will pick and ban. Today that often means a spreadsheet. | |
| 0:08 | Scout for Team Liquid | This is Fearless War Room. We built it for the Cloud9 and JetBrains hackathon, on official match data. Here we can see the Scout page. We choose the opponent, and it lists what they repeat. Each line says how many games it rests on. Here, they picked Rakan in 9 of their last 40 games. Now let's look at the early game. They took the first Herald in 29 of 39 games, so Scout says to set up vision before it. | "Won 7 of those 9 games", at the Rakan line. "One minute before their usual first Herald", at "15:08". |
| 0:37 | Series plan, Cloud9 against Liquid; the first row opens to show its reason | Now let's plan the whole series. In this format, a champion played once is gone for the rest of the series. That is called Fearless. So the plan says which of our champions to play early, and which to save for the last games. Click a row, and it says why. | "Early: they often take it, so we play it first", at Gnar's tag. "13%: how often they pick it, plus half how often they ban it", at the contest score. |
| 0:54 | Draft board: bans and picks, one role set by hand, lock, then game 2 with the locked champions | Next, the draft board. We click each ban and pick as the draft happens. The board suggests our next move, and most picks move the win chance. When the draft is done, we lock it. Those champions are gone for the rest of the series. | "We can set a role by hand", at the role menu. |
| 1:09 | The printable brief from `warroom brief --html` | For the players, a printable brief puts the same findings on one page. | |
| 1:15 | Model check tab: the question and its plain answer | We also tested the win chance honestly. Adding the draft gave no clear gain over team strength alone, and the tool says so. | |
| 1:24 | Card with the three run commands, each with a comment | Now let's see how to run it. Install it, read the match data once, and start the app. | |
| 1:30 | Card: "Developed in PyCharm", then the run configuration list (read from `.idea/runConfigurations`) with the Demo one marked "no match data needed", then a card with the Junie guideline "Every stat shows how many games it is based on" and the real Scout line with its n=40 badge ringed | We developed and ran the project in PyCharm. Three shared run configurations: Tests, Serve War Room, and a demo mode that needs no match data. The repository also ships Junie guidelines. One rule: every stat shows how many games it is based on. | |
| 1:48 | End card: logo, Fearless War Room, "Know what they repeat. Know which champions to save.", the repository | Fearless War Room. Know what the other team repeats, and which champions to save for the last games. | |

Notes:
- The draft run takes our bans and picks from the suggestion list and clicks the opponent's in by hand. The rest of the draft is filled with placeholder picks so the lock step can be shown. There is no objective or vision decision in this run.
- No IDE window is shown or imitated. The three JetBrains sentences are the owner-approved text. Extend them only with what the owner confirms.

Zoom targets and callout targets are element boxes that `capture.py` measures in the real page (`build/shots/<scene>.json`, with the text inside each box). `build.py` holds the zoom keyframes (PIECES) and the callouts (CALLOUTS), timed from the narration. The draft capture is retimed so "Lock game" lands on its sentence. The build stops if the cut runs past 2:55.

Rebuild (macOS or Linux; needs `ffmpeg` and `ffprobe` on the PATH, `uv`, and Playwright's browser from `uv run --no-project --with playwright playwright install chromium`). Run everything from the repo root, with `warroom serve` running on :8780 against the real cache:
```
uv run --no-project --python 3.12 --with kokoro --with soundfile --with "misaki[en]" python docs/video/tts.py
uv run --no-project --with playwright python docs/video/capture.py
mkdir -p docs/video/build && .venv/bin/python -m warroom.cli brief --html Cloud9 "Team Liquid" > docs/video/build/brief.html
uv run --no-project --with playwright python docs/video/cards.py
uv run --no-project --with playwright python docs/video/build.py     # writes out/fearless-war-room-demo.mp4, captions.srt, poster.png
```
Use `--no-project` with uv so it does not touch `.venv`.
