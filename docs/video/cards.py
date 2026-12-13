#!/usr/bin/env python3
"""Real-page stills into build/cards for the film: brief (the real `warroom brief --html` page, 2x pixels) and stat (the real Scout line for the first finding,
with the box of its "n=" badge, from `warroom serve` on :8780 with ?anon=1). The animated cards live in anim.py. Run after capture.py:
  .venv/bin/python -m warroom.cli brief --html Cloud9 "Team Liquid" | sed "s/Team Liquid/Opponent P/g" > docs/video/build/brief.html  # same label as the app with ?anon=1
  uv run --no-project --with playwright python cards.py"""
import json
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent; OUT = HERE / "build" / "cards"; OUT.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=2)
    pg.goto((HERE / "build" / "brief.html").as_uri()); pg.evaluate("document.body.style.zoom=1.5"); pg.wait_for_timeout(500); pg.screenshot(path=OUT / "brief.png")
    pg = b.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=2)
    pg.goto("http://127.0.0.1:8780/?anon=1"); pg.wait_for_timeout(1000); pg.evaluate("document.body.style.zoom=1.6")
    pg.select_option("#s_team", "47363"); pg.click("#s_go"); pg.wait_for_timeout(2000)
    row = pg.locator("details.finding summary").first; box = row.bounding_box(); small = row.locator("small").first.bounding_box()
    row.screenshot(path=OUT / "stat.png")
    (OUT / "stat.json").write_text(json.dumps({"w": box["width"], "h": box["height"], "n": [small["x"] - box["x"], small["y"] - box["y"], small["width"], small["height"]], "text": row.inner_text()}))
    b.close()
