#!/usr/bin/env python3
"""Record the real app (warroom serve on :8780, real cache) at 1920x1080: one webm per scene in build/shots, plus
build/shots/<scene>.t0 = seconds of setup to cut from the start, and <scene>.json = element boxes ("rects", screen px) and
event times ("marks", s after t0) that build.py zooms to. Brief, run-configuration and end cards are PNGs from cards.py.
  uv run --no-project --with playwright python capture.py"""
import json, time, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright

URL, OUT = "http://127.0.0.1:8780/?anon=1", Path(__file__).parent / "build" / "shots"
C9, TL = "47351", "47363"  # Cloud9, Team Liquid (shown as an "Opponent" label: ?anon=1) (ids from the cache; the app drops sponsor suffixes from team names)
shutil.rmtree(OUT, ignore_errors=True); OUT.mkdir(parents=True)


M = {}


def rect(pg, key, sel):  # box of a real element in screen px, so build.py can zoom to it and point a callout at it
    el = pg.locator(sel).first; b = el.bounding_box(); M["rects"][key] = [b["x"] / 2, b["y"] / 2, b["width"] / 2, b["height"] / 2]
    M["texts"][key] = el.inner_text()  # build.py checks each callout against the text really on screen


def mark(key): M["marks"][key] = time.time() - M["start"]


def scene(br, name, fn, zoom):
    M.clear(); M.update(rects={}, marks={}, texts={})
    ctx = br.new_context(viewport={"width": 3840, "height": 2160}, record_video_dir=str(OUT / name), record_video_size={"width": 3840, "height": 2160})  # a 3840x2160 page at twice the zoom: 2x pixels, so the zooms in build.py stay sharp (rects are halved to 1920 space)
    pg = ctx.new_page(); start = time.time(); pg.goto(URL); pg.wait_for_timeout(1500); pg.evaluate(f"document.body.style.zoom={zoom * 2}"); M["start"] = start
    pre = fn(pg, "setup")  # setup is cut from the video
    t0 = time.time() - start; pg.wait_for_timeout(300); fn(pg, "show")
    pg.wait_for_timeout(1200); vid = pg.video; ctx.close()
    shutil.move(vid.path(), OUT / f"{name}.webm"); shutil.rmtree(OUT / name); (OUT / f"{name}.t0").write_text(f"{t0:.2f}")
    (OUT / f"{name}.json").write_text(json.dumps({"rects": M["rects"], "texts": M["texts"], "marks": {k: v - t0 for k, v in M["marks"].items()}}))


def scout(pg, mode):
    if mode == "setup": pg.select_option("#s_team", TL); pg.click("#s_go"); pg.wait_for_timeout(1500); return
    rect(pg, "h1", "header h1"); rect(pg, "prep", "#s_out .cols > div"); rect(pg, "rakan", "details.finding summary"); rect(pg, "rakan_b", "details.finding summary b")  # first finding = Rakan, 9/40
    pg.wait_for_timeout(17000)
    pg.click("details.finding:has-text('Herald') summary"); pg.wait_for_timeout(400)   # the early-game finding: vision before the first Herald
    rect(pg, "herald", "details.finding:has-text('Herald')"); pg.wait_for_timeout(15000)


def plan(pg, mode):
    if mode == "setup": pg.click("button[data-t=plan]"); pg.select_option("#p_me", C9); pg.select_option("#p_opp", TL); pg.click("#p_go"); pg.wait_for_timeout(3500); pg.evaluate("window.scrollTo(0, 0)"); pg.wait_for_timeout(300); return
    rect(pg, "table", "#p_out table"); rect(pg, "early", "#p_out tr.row >> nth=0 >> .call"); rect(pg, "contest", "#p_out tr.row >> nth=0 >> td.n >> nth=0")
    pg.wait_for_timeout(9500)
    pg.click("tr.row >> nth=0"); pg.wait_for_timeout(500); rect(pg, "why", "#p_out tr.row >> nth=0 >> xpath=following-sibling::tr[1]")
    pg.wait_for_timeout(5500)


def draft(pg, mode):
    if mode == "setup":
        pg.click("button[data-t=draft]"); pg.select_option("#d_blue", C9); pg.select_option("#d_red", TL); pg.select_option("#d_me", "blue"); pg.wait_for_timeout(2000); return
    def rec():
        pg.click("tr.rc >> nth=0"); pg.wait_for_function("() => !BUSY", timeout=15000); pg.wait_for_timeout(800)
    def opp(c):
        pg.evaluate("c => document.querySelector(`.champ[data-c='${c}']`).click()", c); pg.wait_for_timeout(550)  # in-page click: no scrolling
    def filler():
        n = pg.locator(".slot b").count()
        pg.evaluate("document.querySelector('.champ:not([disabled])').click()"); pg.wait_for_function("() => !BUSY", timeout=15000)
        assert pg.locator(".slot b").count() > n, "filler pick did not fill a slot"
    rect(pg, "order", "#order"); rect(pg, "odds", ".odds"); rect(pg, "recs", "#recs")
    pg.wait_for_timeout(500)
    rec(); opp("Varus"); rec(); opp("Cassiopeia")   # bans: ours from the ranked list, theirs typed in
    rec(); opp("Bard")
    rec(); opp("Renekton"); opp("Xayah"); rec(); rec()   # picks
    pg.select_option(".rsel >> nth=0", index=2); mark("role"); rect(pg, "role", ".rsel >> nth=0"); pg.wait_for_timeout(1000)  # set a role by hand
    for _ in range(20):   # the rest of the draft, fast (at most one click per slot)
        if not pg.is_disabled('#d_next'): break
        filler()
    assert not pg.is_disabled('#d_next'), "draft did not complete"
    pg.wait_for_timeout(900); mark("lock"); pg.click("#d_next"); pg.wait_for_timeout(1500)  # lock game, Fearless carries over
    rect(pg, "series", "#series"); pg.wait_for_timeout(3000)


def model(pg, mode):
    if mode == "setup":
        pg.click("button[data-t=model]"); pg.wait_for_timeout(2500)
        pg.evaluate("window.scrollTo(0, 0)"); pg.wait_for_timeout(500); return   # the question and its plain answer, at the top of the tab
    rect(pg, "sent", "#m_out > p"); pg.wait_for_timeout(9000)


with sync_playwright() as p:
    br = p.chromium.launch()
    for n, f, z in (("scout", scout, 1.45), ("plan", plan, 1.45), ("draft", draft, 1.45), ("model", model, 2.2)): scene(br, n, f, z); print("recorded", n, flush=True)
    br.close()
