#!/usr/bin/env python3
"""Still frames (1920x1080) into build/cards: title, brief (the real `warroom brief --html` page), JetBrains (the real
docs/img/pycharm-inspections.png and the committed .idea/runConfigurations files), end.  Run after capture.py:
  .venv/bin/python -m warroom.cli brief --html Cloud9 "Team Liquid" > docs/video/build/brief.html
  uv run --no-project --with playwright python cards.py"""
import html, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent; ROOT = HERE.parent.parent; OUT = HERE / "build" / "cards"; OUT.mkdir(parents=True, exist_ok=True)
CSS = """body{margin:0;width:1920px;height:1080px;background:#0f1216;color:#e8ecf1;font-family:-apple-system,Helvetica,Arial,sans-serif;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;overflow:hidden}
h1{font-size:120px;margin:0 0 30px;letter-spacing:1px}h2{font-size:56px;font-weight:400;margin:0;color:#9fb3c8;max-width:1500px;line-height:1.3}
.bar{width:260px;height:8px;background:linear-gradient(90deg,#4a90e2 50%,#e2574a 50%);margin:0 0 50px}
h3{font-size:44px;margin:0 0 24px;color:#9fb3c8;font-weight:500}pre{text-align:left;font-size:28px;background:#171c22;padding:30px 40px;border-radius:10px;margin:10px 0;color:#cfe3ff}
img{max-width:1760px;max-height:880px;border:2px solid #2a323c}small{color:#7d8b99;font-size:30px;margin-top:20px}"""
page = lambda body: f"<style>{CSS}</style>{body}"
cards = {
    "title": page('<div class="bar"></div><h1>Fearless War Room</h1><h2>Scouting and draft planning for League of Legends coaches</h2>'),
    "end": page('<div class="bar"></div><h1>Fearless War Room</h1><h2>github.com/jaimejarauta/fearless-war-room</h2><small style="margin-top:60px">Built with AI coding assistants. Official GRID data. Offline, no paid service.</small>'),
}
cards["jb1"] = page('<h3>In the repository</h3><pre>.idea/runConfigurations/Tests.xml          (pytest)\n.idea/runConfigurations/Serve_War_Room.xml\n.junie/guidelines.md</pre>')
xml = "\n\n".join(f"{p.name}\n" + p.read_text() for p in sorted((ROOT / ".idea" / "runConfigurations").glob("*.xml")))
cards["jb2"] = page(f'<h3>Shared run configurations, committed in .idea/runConfigurations</h3><pre style="font-size:24px">{html.escape(xml)}</pre>')
cards["jb3"] = page(f'<h3>.junie/guidelines.md (excerpt)</h3><pre style="font-size:26px;max-width:1700px;white-space:pre-wrap">{html.escape(chr(10).join((ROOT / ".junie" / "guidelines.md").read_text().splitlines()[:5]))}</pre>')
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1920, "height": 1080})
    for n, h in cards.items(): pg.set_content(h); pg.wait_for_timeout(300); pg.screenshot(path=OUT / f"{n}.png")
    pg.goto((HERE / "build" / "brief.html").as_uri()); pg.evaluate("document.body.style.zoom=1.5"); pg.wait_for_timeout(500); pg.screenshot(path=OUT / "brief.png")
    b.close()
