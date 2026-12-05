#!/usr/bin/env python3
"""Record the real app (warroom serve on :8780, real cache) at 1920x1080: one webm per scene in build/shots, plus
build/shots/<scene>.t0 = seconds of setup to cut from the start. Cards (title, brief, JetBrains, end) are PNGs from cards.py.
  uv run --with playwright python capture.py"""
import time, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright

URL, OUT = "http://127.0.0.1:8780", Path(__file__).parent / "build" / "shots"
C9, TL = "47351", "47363"  # Cloud9 Kia, Team Liquid Alienware (ids from the cache)
shutil.rmtree(OUT, ignore_errors=True); OUT.mkdir(parents=True)


def scene(br, name, fn):
    ctx = br.new_context(viewport={"width": 1920, "height": 1080}, record_video_dir=str(OUT / name), record_video_size={"width": 1920, "height": 1080})
    pg = ctx.new_page(); start = time.time(); pg.goto(URL); pg.wait_for_timeout(1500); pg.evaluate("document.body.style.zoom=1.3")
    pre = fn(pg, "setup")  # setup is cut from the video
    t0 = time.time() - start; pg.wait_for_timeout(300); fn(pg, "show")
    pg.wait_for_timeout(1200); vid = pg.video; ctx.close()
    shutil.move(vid.path(), OUT / f"{name}.webm"); shutil.rmtree(OUT / name); (OUT / f"{name}.t0").write_text(f"{t0:.2f}")


def scout(pg, mode):
    if mode == "setup": pg.select_option("#s_team", TL); pg.click("#s_go"); pg.wait_for_timeout(1500); return
    pg.wait_for_timeout(18000)
    pg.evaluate("window.scrollBy({top:700,behavior:'smooth'})"); pg.wait_for_timeout(3500)


def plan(pg, mode):
    if mode == "setup": pg.click("button[data-t=plan]"); pg.select_option("#p_me", C9); pg.select_option("#p_opp", TL); return
    pg.click("#p_go"); pg.wait_for_timeout(3500)
    pg.click("tr.row >> nth=0"); pg.wait_for_timeout(3000)
    pg.evaluate("window.scrollBy({top:600,behavior:'smooth'})"); pg.wait_for_timeout(3000)


def draft(pg, mode):
    if mode == "setup":
        pg.click("button[data-t=draft]"); pg.select_option("#d_blue", C9); pg.select_option("#d_red", TL); pg.select_option("#d_me", "blue"); pg.wait_for_timeout(2000); return
    def rec():
        pg.click("tr.rc >> nth=0"); pg.wait_for_timeout(1300)
    def opp(c):
        pg.click(f'.champ[data-c="{c}"]'); pg.wait_for_timeout(1000)
    def filler():
        pg.evaluate("document.querySelector('.champ:not([disabled])').click()"); pg.wait_for_timeout(450)
    pg.wait_for_timeout(1500)
    rec(); opp("Varus"); rec(); opp("Cassiopeia")   # bans: ours from the ranked list, theirs typed in
    rec(); opp("Bard")
    rec(); opp("Renekton"); opp("Xayah"); rec(); rec()   # picks
    pg.select_option(".rsel >> nth=0", index=2); pg.wait_for_timeout(1500)  # set a role by hand
    while pg.is_disabled('#d_next'): filler()   # the rest of the draft, fast
    pg.wait_for_timeout(1200); pg.click("#d_next"); pg.wait_for_timeout(2500)  # lock game, Fearless carries over
    pg.wait_for_timeout(2500)


def model(pg, mode):
    if mode == "setup": pg.click("button[data-t=model]"); pg.wait_for_timeout(2500); return
    pg.wait_for_timeout(3000); pg.evaluate("window.scrollBy({top:500,behavior:'smooth'})"); pg.wait_for_timeout(2500)


with sync_playwright() as p:
    br = p.chromium.launch()
    for n, f in (("scout", scout), ("plan", plan), ("draft", draft), ("model", model)): scene(br, n, f); print("recorded", n, flush=True)
    br.close()
