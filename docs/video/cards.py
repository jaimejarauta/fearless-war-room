#!/usr/bin/env python3
"""Still frames into build/cards: intro (title and question), run (the three commands), brief (the real `warroom brief --html` page, 2x pixels), rc (names of the committed
.idea/runConfigurations), junie (one rule from the committed .junie/guidelines.md), end. Plain text cards, no IDE window.
Run after capture.py:
  .venv/bin/python -m warroom.cli brief --html Cloud9 "Team Liquid" | sed "s/Team Liquid/Opponent P/g" > docs/video/build/brief.html  # same label as the app with ?anon=1
  uv run --no-project --with playwright python cards.py"""
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent; ROOT = HERE.parent.parent; OUT = HERE / "build" / "cards"; OUT.mkdir(parents=True, exist_ok=True)
CSS = """body{margin:0;width:1920px;height:1080px;background:#0f1216;color:#e8ecf1;font-family:-apple-system,Helvetica,Arial,sans-serif;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;overflow:hidden}
h1{font-size:120px;margin:0 0 30px;letter-spacing:1px}h2{font-size:56px;font-weight:400;margin:0;color:#9fb3c8;max-width:1500px;line-height:1.3}
.bar{width:260px;height:8px;background:linear-gradient(90deg,#4a90e2 50%,#e2574a 50%);margin:0 0 50px}
h3{font-size:44px;margin:0 0 24px;color:#9fb3c8;font-weight:500}pre{text-align:left;font-size:28px;background:#171c22;padding:30px 40px;border-radius:10px;margin:10px 0;color:#cfe3ff}
img{max-width:1760px;max-height:880px;border:2px solid #2a323c}small{color:#7d8b99;font-size:30px;margin-top:20px}"""
page = lambda body: f"<style>{CSS}</style>{body}"
names = [re.search(r'<configuration [^>]*name="([^"]+)"', p.read_text()).group(1) for p in sorted((ROOT / ".idea" / "runConfigurations").glob("*.xml"))]
rule = next(l[2:].split(". ")[0].rstrip(".") for l in (ROOT / ".junie" / "guidelines.md").read_text().splitlines() if l.startswith("- Every number"))
big = "font-size:130px;font-weight:600;margin:0 0 26px"
run = [("pip install -e '.[dev]'", "install War Room"), ("warroom build", "read the match data once, about 75 s"), ("warroom serve", "start the app on this computer")]
cards = {
    "intro": page('<small style="margin:0 0 40px;font-size:34px">Cloud9 x JetBrains hackathon</small><div class="bar"></div><h1>Fearless War Room</h1><h2>What will the other team pick, and which champions should we save for the last games?</h2>'),
    "run": page('<h3>Run it</h3><pre style="font-size:40px;line-height:1.6">' + "\n".join(f'{c:<25}<span style="color:#7d8b99"># {w}</span>' for c, w in run) + '</pre><small>Python 3.12 or newer. The match data stays outside the repo.</small>'),
    "end": page('<div class="bar"></div><h1>Fearless War Room</h1><h2>github.com/jaimejarauta/fearless-war-room</h2><small style="margin-top:60px">Built with AI coding assistants. Official GRID data. Offline, no paid service.</small>'),
    "rc": page('<h3>Shared run configurations</h3>' + "".join(f'<div style="{big}">{n}</div>' for n in sorted(names, reverse=True)) + '<small>committed in .idea/runConfigurations</small>'),
    "junie": page(f'<h3>.junie/guidelines.md</h3><div style="font-size:84px;line-height:1.25;max-width:1500px;font-weight:500">{rule}.</div><small style="margin-top:50px">one of the project rules, written for contributors using Junie</small>'),
}
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1920, "height": 1080})
    for n, h in cards.items(): pg.set_content(h); pg.wait_for_timeout(300); pg.screenshot(path=OUT / f"{n}.png")
    pg = b.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=2)
    pg.goto((HERE / "build" / "brief.html").as_uri()); pg.evaluate("document.body.style.zoom=1.5"); pg.wait_for_timeout(500); pg.screenshot(path=OUT / "brief.png")
    b.close()
