#!/usr/bin/env python3
"""Recut of the demo (docs/VIDEO_RECUT_PLAN.md): save one jungle pick for game 5. Needs `warroom serve` on :8780 and the Kokoro wavs from
`VIDEO=v2 python tts.py`. Records the real app (?anon=1) with the actions timed to the narration, then assembles out/fearless-war-room-demo-v3.mp4.
  VIDEO=v2 python tts.py && uv run --no-project --with playwright python recut.py"""
import hashlib, json, re, shutil, subprocess, time, wave
from pathlib import Path
from playwright.sync_api import sync_playwright
import narration as N, anim as A

HERE = Path(__file__).parent; T = HERE / "build" / "tts"; B = HERE / "build" / "v2"; OUT = HERE / "out"
import os
REUSE = os.environ.get("REUSE") == "1"   # REUSE=1: rebuild from the recorded shots
for d in ("seg", "caps"): shutil.rmtree(B / d, ignore_errors=True)
if not REUSE: shutil.rmtree(B / "shots", ignore_errors=True)
for d in ("shots", "seg", "caps"): (B / d).mkdir(parents=True, exist_ok=True)
OUT.mkdir(exist_ok=True)
W, H, FPS, SR, BAND = 1920, 1080, 30, 24000, 100
CW, CH, CX, CY, ZW, ZH, K = 1620, 910, 150, 66, 1742, 980, 4
URL, C9, TL = "http://127.0.0.1:8780/?anon=1", "47351", "47363"
sh = lambda *a: subprocess.run([str(x) for x in (a[:1] + ("-threads", 2) + a[1:] if a[0] == "ffmpeg" else a)], check=True)
probe = lambda f: float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]))
wav = lambda text: T / (hashlib.sha1(json.dumps([text, N.VOICE, N.SPEED]).encode()).hexdigest()[:16] + ".wav")
def length(text):
    with wave.open(str(wav(text))) as w: return w.getnframes() / SR

HOLD = 1.0   # extra seconds after the last sentence of each scene
tl, t = {}, 0.0
for name, beats in N.NARR_V2.items():
    c, bs = N.LEAD, []
    for s, cap in beats:
        d = length(s); bs.append((t + c, t + c + d, cap, wav(s))); c += d + N.PAUSE
    dur = round((c - N.PAUSE + N.TAIL + HOLD) * FPS) / FPS; tl[name] = (t, dur, bs); t += dur
total = t
assert 90 <= total <= 150, f"{total:.0f} s"
S = lambda n: tl[n][0]
Bt = lambda n, i: tl[n][2][i][0]
off = lambda n, i, d=0.0: Bt(n, i) - S(n) + d   # seconds into the scene

# ---- capture: actions land on their sentences ----
M = {}
def rect(pg, key, sel, nth=0):
    el = pg.locator(sel).nth(nth); b = el.bounding_box(); M["rects"][key] = [b["x"] / 2, b["y"] / 2, b["width"] / 2, b["height"] / 2]; M["texts"][key] = el.inner_text()
def union(pg, key, a, b):
    r = [x for x in (pg.locator(a).first.bounding_box(), pg.locator(b).first.bounding_box())]
    x0, y0 = min(q["x"] for q in r), min(q["y"] for q in r); x1, y1 = max(q["x"] + q["width"] for q in r), max(q["y"] + q["height"] for q in r)
    M["rects"][key] = [x0 / 2, y0 / 2, (x1 - x0) / 2, (y1 - y0) / 2]; M["texts"][key] = ""
def at(pg, show, sec): pg.wait_for_timeout(max(0, (sec - (time.time() - show)) * 1000))

def plan_setup(pg):
    pg.click("button[data-t=plan]"); pg.select_option("#p_me", C9); pg.select_option("#p_opp", TL); pg.click("#p_go")
    pg.wait_for_selector("#p_save table", timeout=180000); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelectorAll('tr.role small.dim').forEach((e,i)=>e.textContent='Player '+(i+1)+\"'s games only\")")   # ?anon=1 does not relabel players here

def sc_table(pg):
    pg.evaluate("document.querySelectorAll('tr.role').forEach(r=>{if(r.innerText.trim().startsWith('JNG'))r.scrollIntoView({block:'start'})});window.scrollBy(0,-30)"); pg.wait_for_timeout(500)
def sc_table_show(pg, show):
    union(pg, "jng", "tr.role:has-text('JNG')", "tr.role:has-text('MID') >> xpath=preceding-sibling::tr[not(@hidden)][1]")

def sc_sim(pg): pg.evaluate("window.scrollTo(0,0)"); pg.wait_for_timeout(500)
def sc_sim_show(pg, show):
    rect(pg, "panel", "#p_out .panel"); rect(pg, "third", "#p_out .panel .third"); rect(pg, "jrow", "#p_out .panel tr:has-text('jungler')")
    m = re.search(r"(\d+)%", M["texts"]["third"]); assert 65 <= int(m.group(1)) <= 75, M["texts"]["third"][:80]   # "about 7 in 10"

def sc_save(pg): pg.evaluate("document.querySelector('#p_save').scrollIntoView({block:'start'});window.scrollBy(0,-20)"); pg.wait_for_timeout(500)
def sc_save_show(pg, show):
    rect(pg, "ctl", "#p_save .controls"); rect(pg, "sum", "#sv_out p"); rect(pg, "tbl", "#sv_out table"); rect(pg, "wk", "#sv_out tr:has-text('Wukong')"); rect(pg, "out", "#sv_out")
    s = M["texts"]["sum"]; m = re.search(r"None of the five is open in (\d+)%, against (\d+)%", s)
    assert 65 <= int(m.group(1)) <= 75 and int(m.group(2)) == 37 and "most likely to survive to game 5 is Wukong" in s, s   # what the narration says
    at(pg, show, off("save", 5, .1)); pg.select_option("#sv_spend", "Poppy")
    at(pg, show, off("save", 5, 1.2)); pg.select_option("#sv_spend", "Wukong")
    at(pg, show, off("save", 6, .3)); pg.click("#p_save details summary"); pg.wait_for_timeout(300); rect(pg, "inp", "#p_save details")

def sc_replay(pg): pg.click("button[data-t=draft]"); pg.wait_for_timeout(2000)
def sc_replay_show(pg, show):
    rect(pg, "nav", "#nav"); at(pg, show, off("replay", 0, 2.0))
    v = pg.evaluate("[...document.querySelectorAll('#d_load option')].find(o=>/Cloud9, game 4/.test(o.textContent)).value"); pg.select_option("#d_load", v)
    pg.wait_for_timeout(1500); rect(pg, "series", "#series"); rect(pg, "order", "#order")

SCENES = {"table": (sc_table, sc_table_show, plan_setup), "sim": (sc_sim, sc_sim_show, plan_setup), "save": (sc_save, sc_save_show, plan_setup), "replay": (sc_replay, sc_replay_show, None)}
def record(br, name):
    pre, shw, base = SCENES[name]; M.clear(); M.update(rects={}, marks={}, texts={})
    ctx = br.new_context(viewport={"width": 3840, "height": 2160}, record_video_dir=str(B / "shots" / name), record_video_size={"width": 3840, "height": 2160})
    pg = ctx.new_page(); pg.on("dialog", lambda d: d.accept()); start = time.time(); pg.goto(URL); pg.wait_for_timeout(1500); pg.evaluate("document.body.style.zoom=2.9")
    if base: base(pg)
    pre(pg); show = time.time(); t0 = show - start; shw(pg, show); at(pg, show, tl[name][1] + 0.5)
    vid = pg.video; ctx.close(); shutil.move(vid.path(), B / "shots" / f"{name}.webm"); shutil.rmtree(B / "shots" / name)
    (B / "shots" / f"{name}.t0").write_text(f"{t0:.2f}"); (B / "shots" / f"{name}.json").write_text(json.dumps({"rects": M["rects"], "texts": M["texts"]})); print("recorded", name, flush=True)

# ---- zoom (same method as build.py) ----
def smooth(pts, move):
    T = "(on/%d)" % FPS; e = "%.4f" % pts[0][1]
    for (t0, pv, _), (t, v, m) in zip(pts, pts[1:]):
        st = max(t - (m or move), t0); p = f"(({T}-{st:.3f})/{t - st:.3f})"
        e = f"if(gte({T},{t:.3f}),{v:.4f},if(gte({T},{st:.3f}),{pv:.4f}+({v - pv:.4f})*{p}*{p}*(3-2*{p}),{e}))"
    return e
def zoom_vf(kfs, rects, move=1.4):
    P = []
    for k in kfs:
        t, tg, fx, fy, z = k[:5]
        if tg is None: cx, cy, z = fx, fy, z or 1.0
        else:
            x, y, w, h = rects[tg]; cx, cy = x + fx * w, y + fy * h; z = ZW / (w * 1.06) if z == "w" else (z or min(ZW / (w * 1.12), ZH / (h * 1.4)))   # "w": fit the width, so no line is cut at the sides
        P.append((t, cx, cy, max(1.0, min(z, 2.6)), None))
    ex = lambda i: smooth([(p[0], p[i], p[4]) for p in P], move)
    return (f"scale={1920 * K}:{1080 * K}:flags=bicubic,zoompan=z='{ex(3)}':x='max(0,min(iw-iw/zoom,{K}*({ex(1)})-iw/zoom/2))':y='max(0,min(ih-ih/zoom,{K}*({ex(2)})-ih/zoom/2))':d=1:s={CW}x{CH}:fps={FPS}")

# ---- cards ----
def intro(bt):
    return A.page(f"<div class='p' style='--t:.2'>{A.logo(130)}</div><div class='sm f' style='--t:.6;margin:30px 0 40px'>Fearless War Room</div>"
                  f"<h1 class='a' style='--t:{bt[0] - .2:.2f};font-size:112px;max-width:1500px;line-height:1.1'>Game 5.</h1>"
                  f"<div class='a' style='--t:{bt[1]:.2f};font-size:76px;margin-top:30px;color:#cfe3ff'>Does our jungler still have a champion?</div>"
                  f"<div class='sm f' style='--t:1.4;margin-top:80px'>Cloud9 x JetBrains hackathon</div>")
def end(bt):
    return A.page(f"<div class='p' style='--t:.2'>{A.logo(150)}</div><h1 class='a' style='--t:.5;margin-top:26px'>Fearless War Room</h1><div class='bar' style='--t:1;margin:34px 0 50px'></div>"
                  f"<div class='a' style='--t:{bt[1]:.2f};font-size:62px;line-height:1.3;max-width:1400px;color:#cfe3ff;font-weight:500'>One decision, with the evidence behind it.</div>"
                  f"<div class='f' style='--t:{bt[1] + 1.2:.2f};margin-top:70px;color:#7d8b99;font-size:34px'>github.com/jaimejarauta/fearless-war-room</div>")
A.CARDS.update(intro2=intro, end2=end)

info = lambda n: json.loads((B / "shots" / f"{n}.json").read_text())
R = lambda sc, i, d=0.3: off(sc, i, d)
Z = lambda sc, i, key, fx=.5, fy=.5, z="w": (R(sc, i), key, fx, fy, z)
START = (0.01, None, 960, 540, 1.0)
PIECES = [
    ("open", "anim:intro2", None),
    ("table", "table", [START, (1.8, "jng", .5, .5, "w")]),
    ("sim", "sim", [START, Z("sim", 0, "panel", .5, .2), Z("sim", 1, "third"), Z("sim", 2, "jrow")]),
    ("save", "save", [START, Z("save", 0, "sum", .5, .3), Z("save", 1, "tbl", .5, .9), Z("save", 2, "tbl"), Z("save", 3, "sum", .5, .3), Z("save", 4, "out", .5, .4), Z("save", 5, "out", .5, .4), Z("save", 6, "inp", .5, .3)]),
    ("replay", "replay", [START, (off("replay", 0, 4.0), "series", .5, .5, 1.0)]),
    ("end", "anim:end2", None),
]

if __name__ == "__main__":
    with sync_playwright() as p:
        br = p.chromium.launch()
        for n in SCENES:
            if not REUSE: record(br, n)
        br.close()
        br = p.chromium.launch(); pg = br.new_page(viewport={"width": W, "height": H})
        pg.set_content(f"""<body style="margin:0;width:{W}px;height:{H}px;background:radial-gradient(1300px 800px at 50% 40%,#202b3a,#10151c)"><div style="position:absolute;left:{CX - 2}px;top:{CY - 38}px;width:{CW + 4}px;height:{CH + 40}px;
          background:#1c232c;border-radius:12px 12px 0 0;box-shadow:0 40px 90px #000a,0 0 0 1px #34404e"><div style="position:absolute;left:20px;top:11px;display:flex;gap:9px"><i style="width:14px;height:14px;border-radius:7px;background:#e2574a"></i><i style="width:14px;height:14px;border-radius:7px;background:#d9a441"></i><i style="width:14px;height:14px;border-radius:7px;background:#5fb760"></i></div></div>""")
        pg.screenshot(path=B / "frame.png"); segs = []
        for i, (scene, src, kfs) in enumerate(PIECES):
            start = S(scene); end_ = S(PIECES[i + 1][0]) if i + 1 < len(PIECES) else total; dur = round((end_ - start) * FPS) / FPS
            out = B / "seg" / f"{i}.mp4"; segs.append(out)
            fd = ("" if i == 0 else ",fade=t=in:st=0:d=0.3") + ("" if i == len(PIECES) - 1 else f",fade=t=out:st={dur - 0.2:.3f}:d=0.2")
            if src.startswith("anim:"):
                name = src[5:]; bt = [Bt(scene, 0) - start, Bt(scene, 1) - start]; d = A.render(pg, name, bt, dur)
                sh("ffmpeg", "-y", "-loglevel", "error", "-framerate", FPS, "-i", d / "%04d.png", "-vf", f"tpad=stop_mode=clone:stop_duration={dur},fps={FPS},format=yuv420p{fd}", "-t", f"{dur:.3f}", "-c:v", "libx264", "-crf", "18", out)
                continue
            vf = zoom_vf(kfs, info(src)["rects"]); t0 = float((B / "shots" / f"{src}.t0").read_text())
            sh("ffmpeg", "-y", "-loglevel", "error", "-loop", 1, "-framerate", FPS, "-i", B / "frame.png", "-ss", t0, "-i", B / "shots" / f"{src}.webm", "-filter_complex",
               f"[1:v]fps={FPS},tpad=stop_mode=clone:stop_duration={dur},{vf}[z];[0:v][z]overlay={CX}:{CY}:shortest=1,fps={FPS},format=yuv420p{fd}", "-t", dur, "-c:v", "libx264", "-crf", "18", out)
        (B / "seg" / "all.txt").write_text("".join(f"file '{s}'\n" for s in segs))
        sh("ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", 0, "-i", B / "seg" / "all.txt", "-c", "copy", B / "silent.mp4")
        pcm = bytearray(round(total * SR) * 2)
        for _, (_, _, bs) in tl.items():
            for t0, _, _, f in bs:
                with wave.open(str(f)) as w: d = w.readframes(w.getnframes())
                o = round(t0 * SR) * 2; pcm[o:o + len(d)] = d
        with wave.open(str(B / "voice.wav"), "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(bytes(pcm))
        caps = [(a, b, c) for _, (_, _, bs) in tl.items() for a, b, c, _ in bs]
        for i, (_, _, c) in enumerate(caps):
            pg.set_content(f'<body style="margin:0;background:transparent"><div style="position:absolute;left:0;right:0;bottom:0;height:{BAND}px;color:#fff;font:28px -apple-system,Helvetica,Arial,sans-serif;display:flex;align-items:center;justify-content:center;text-align:center;padding:0 80px;box-sizing:border-box"><span style="background:rgba(0,0,0,.85);padding:6px 16px;border-radius:4px">{c.replace("<", "&lt;")}</span></div>')
            pg.screenshot(path=B / "caps" / f"{i}.png", omit_background=True)
        br.close()
    ins = sum([["-i", B / "caps" / f"{i}.png"] for i in range(len(caps))], [])
    chain, last = [], "0:v"
    for i, (a, b, _) in enumerate(caps):
        chain.append(f"[{last}][{i + 2}:v]overlay=enable='between(t,{a - .05:.3f},{b + .15:.3f})'[v{i}]"); last = f"v{i}"
    mp4 = OUT / "fearless-war-room-demo-v3.mp4"
    sh("ffmpeg", "-y", "-loglevel", "error", "-i", B / "silent.mp4", "-i", B / "voice.wav", *ins, "-filter_complex", ";".join(chain), "-map", f"[{last}]", "-map", "1:a",
       "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-16:TP=-1.5:LRA=7", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-t", f"{total:.3f}", "-movflags", "+faststart", mp4)
    ts = lambda x: f"{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{int(x % 60):02d},{int(x % 1 * 1000):03d}"
    (OUT / "captions-v3.srt").write_text("\n".join(f"{i + 1}\n{ts(a)} --> {ts(b)}\n{c}\n" for i, (a, b, c) in enumerate(caps)))
    print(f"{mp4} {probe(mp4):.1f}s")
