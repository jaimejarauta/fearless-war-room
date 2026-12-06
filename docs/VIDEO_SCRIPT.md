# Demo video (about 1:45; the rules allow under 3:00, public on YouTube)

Rules: under 3 minutes, shows the project working, no third-party trademarks or copyrighted music (the cut has voice only, no music; the app drops sponsor suffixes such as Kia and Alienware from team names, and the voice and captions never name the game). The video shows only the app and repo files; no raw GRID files, no Riot artwork.

Style: non-technical, one message (what the opponent repeats, and what to play early or hold), few numbers, plain wording, small captions in a tight box at the bottom. Every screen is a slow zoom onto the line being spoken; no cut is shorter than about 2 s. The disclosure says "AI coding assistants".

The narration lives in `docs/video/narration.py` (this table is generated from it). Voice: Kokoro-82M, af_heart, speed 0.96, run locally. Champion, team and product names carry misaki inline phonemes in the spoken text only (the captions keep the normal spelling); pauses are slightly longer at scene changes.

| Scene | Voice-over |
|---|---|
| open | Before a best-of-five, a coach has to guess what the other team will pick and ban. |
| scout | Today that means a spreadsheet. This is Fearless War Room, built for the Cloud9 and JetBrains hackathon, on official match data. Choose the opponent, and it shows what they repeat, with the number of games behind each finding. Here, they picked Rakan in 9 of their last 40 games. It also reads the early game. They took the first Herald in 29 of 39 games, so Scout says to set up vision before it. |
| plan | In this format, a champion played in one game cannot be used again in the series. That is called Fearless. So the plan says which of our champions to play early, and which to keep for the last games. Each line says why. |
| draft | On the draft board, we click a ban or a pick. We set the role, and most picks move the win chance and update the advice. When a draft is complete, we lock it, and those champions are gone for the rest of the series. |
| brief | A printable brief gives the players what the opponent repeats, and what we play early or hold. |
| model | We also tested it honestly. The draft adds no clear gain over simple team strength, and the tool says so. |
| jetbrains | We developed and ran the project in PyCharm. Two shared run configurations, Tests and Serve War Room, give everyone the same setup. Junie follows the project rules in .junie/guidelines.md. |
| end | It runs on a laptop, offline, with no paid service. AI coding assistants helped build it. Fearless War Room, and the code is public. Thank you, Cloud9 and JetBrains. |

Screens, in order:
- The finished printable brief from `warroom brief --html` (0:00 to 0:05, a real capture).
- Scout for Team Liquid, with the opponent chosen before the take starts: the header, the "What to prepare for" list, the Rakan line (9 of 40), then the early-game line (first Herald in 29 of 39 games, vision before it).
- Series plan, Cloud9 against Liquid, with the Fearless reasoning of the first row.
- A short Draft board run: bans and picks from the ranked list, theirs clicked in, one role set by hand, the rest filled with placeholder picks so the lock step can be shown. There is no objective or vision decision in this run. Lock game, then game 2 with locked champions.
- The brief again, then one large sentence from the real Model page (the log-loss table is out of view).
- The JetBrains lines over the brief, a text card with the two run configuration names read from `.idea/runConfigurations`, and a card with one rule from `.junie/guidelines.md`. No IDE window is shown or imitated. The three JetBrains sentences are the owner-approved text and keep their full length.
- End card.

Zoom targets are element boxes that `capture.py` measures in the real page (`build/shots/<scene>.json`); `build.py` PIECES holds the keyframes. The draft capture is retimed so Lock game lands on its sentence.

Rebuild (macOS or Linux; needs `ffmpeg` and `ffprobe` on the PATH, `uv`, and Playwright's browser from `uv run --no-project --with playwright playwright install chromium`). Run everything from the repo root, with `warroom serve` running on :8780 against the real cache:
```
uv run --no-project --python 3.12 --with kokoro --with soundfile --with "misaki[en]" python docs/video/tts.py
uv run --no-project --with playwright python docs/video/capture.py
mkdir -p docs/video/build && .venv/bin/python -m warroom.cli brief --html Cloud9 "Team Liquid" > docs/video/build/brief.html
uv run --no-project --with playwright python docs/video/cards.py
uv run --no-project --with playwright python docs/video/build.py     # writes out/fearless-war-room-demo.mp4, captions.srt, poster.png
```
Use `--no-project` with uv so it does not touch `.venv`. Only the PyCharm claims in the narration may be said; extend them only with what the owner confirms.
