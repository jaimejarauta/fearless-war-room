# Demo video (about 1:30; the rules allow under 3:00, public on YouTube)

Rules: under 3 minutes, shows the project working, no third-party trademarks or copyrighted music (this video has no music). The video shows only the app and repo files; no raw GRID files, no Riot artwork.

Style: non-technical, one message (what the opponent repeats, and what to play early or hold), few numbers, plain wording, small captions in their own band. The disclosure says "AI coding assistants".

The narration lives in `docs/video/narration.py` (this table is generated from it). Voice: Kokoro-82M, af_heart, run locally.

| Scene | Voice-over |
|---|---|
| title | Before a best-of-five, a League of Legends coach has to guess what the other team will pick and ban. Today that means a spreadsheet. This is Fearless War Room, built for Cloud9 on official match data. |
| scout | Choose the opponent, and it shows what they repeat. Every line says how many games it rests on. Here, they picked Rakan in 9 of their last 40 games. |
| plan | In this format, a champion played in one game cannot be used again in the series. That is called Fearless. So the plan says which of our champions to play early, and which to keep for the last games. Each line says why. |
| draft | On the draft board, we click a ban or a pick, and set the role. After every choice, the win chance and the advice update. When the game ends, we lock it, and those champions are gone for the rest of the series. |
| brief | Everything fits on one page for the players: what the opponent repeats, and what we play early or hold. |
| model | We also tested it honestly. The draft adds no clear gain over simple team strength, and the tool says so. |
| jetbrains | We developed and ran the project in PyCharm. Two shared run configurations, Tests and Serve War Room, give everyone the same setup. Junie follows the project rules in dot junie slash guidelines. |
| end | It runs on a laptop, offline, with no paid service. AI coding assistants helped build it. Fearless War Room. The code is public. Thank you, Cloud9 and JetBrains. |

Screens: title card; Scout for Team Liquid Alienware; Series plan Cloud9 vs Liquid; a short Draft board run (our bans and picks from the ranked list, theirs clicked in, one role set by hand, the rest filled, Lock game, game 2 with locked champions); the one-page brief from `warroom brief --html`; Model check; cards of the committed `.idea/runConfigurations` and an excerpt of `.junie/guidelines.md`; end card.

Rebuild (from the repo root, with `warroom serve` running on :8780 against the real cache):
```
cd docs/video
/usr/bin/lockf -k /tmp/mac-model.lock uv run --no-project --python 3.12 --with kokoro --with soundfile --with "misaki[en]" python tts.py
uv run --no-project --with playwright python capture.py
../../.venv/bin/python -m warroom.cli brief --html Cloud9 "Team Liquid" > build/brief.html
uv run --no-project --with playwright python cards.py
uv run --no-project --with playwright python build.py     # writes out/fearless-war-room-demo.mp4, captions.srt, poster.png
```
Use `--no-project` with uv so it does not touch `.venv`. Only the PyCharm claims in the narration may be said; extend them only with what the owner confirms.
