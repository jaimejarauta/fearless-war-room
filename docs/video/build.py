#!/usr/bin/env python3
"""Assemble out/fearless-war-room-demo.mp4 (+ .srt, poster.png) from build/shots (capture.py), build/cards (cards.py)
and the Kokoro wavs in build/tts (tts.py), voice only (no music, so no third-party audio). Screen 1742x980 on top, caption box in the bottom 100 px.
Every screen piece is a slow zoom (zoompan) onto the line being spoken; see PIECES. Small callouts with a thin arrow point at what they explain;
see CALLOUTS (each checked against the text on screen, held at least 2.5 s, and only while the zoom is still).
  uv run --no-project --with playwright python build.py"""
import hashlib, json, subprocess, wave
from pathlib import Path
from playwright.sync_api import sync_playwright
import narration as N

HERE = Path(__file__).parent; B = HERE / "build"; OUT = HERE / "out"; OUT.mkdir(exist_ok=True); (B / "seg").mkdir(exist_ok=True); (B / "caps").mkdir(exist_ok=True)
W, H, FPS, SR, BAND = 1920, 1080, 30, 24000, 100
sh = lambda *a: subprocess.run([str(x) for x in (a[:1] + ("-threads", 2) + a[1:] if a[0] == "ffmpeg" else a)], check=True)
probe = lambda f: float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]))
ZW, ZH = 1742, 980  # the screen area; the rest of the 1920x1080 frame is dark and holds the caption
PAD = f"pad={W}:{H}:(ow-iw)/2:0:#0f1216,fps={FPS},format=yuv420p"


def wav(text):
    return B / "tts" / (hashlib.sha1(json.dumps([text, N.VOICE, N.SPEED]).encode()).hexdigest()[:16] + ".wav")


def length(text):
    with wave.open(str(wav(text))) as w: return w.getnframes() / SR


# timeline: scene -> start, dur, beats (absolute t0, t1, caption, wav)
tl, t = {}, 0.0
for name, beats in N.NARR.items():
    c, bs = N.LEAD, []
    for s, cap in beats:
        d = length(s); bs.append((t + c, t + c + d, cap, wav(s))); c += d + N.PAUSE
    dur = round((c - N.PAUSE + N.TAIL) * FPS) / FPS; tl[name] = (t, dur, bs); t += dur
total = t
assert total < 175, f"the cut runs {total:.0f} s; the rules allow under 3:00"
S = lambda n: tl[n][0]
Bt = lambda n, i: tl[n][2][i][0]  # absolute start of beat i of scene n


def smooth(pts, move):
    """ffmpeg expression of output-frame time: pts = [(arrive_t, value, move_s)]; holds each value, then eases (smoothstep) into the next."""
    T = "(on/%d)" % FPS; e = "%.4f" % pts[0][1]
    for (t0, pv, _), (t, v, m) in zip(pts, pts[1:]):
        st = max(t - (m or move), t0); p = f"(({T}-{st:.3f})/{t - st:.3f})"
        e = f"if(gte({T},{t:.3f}),{v:.4f},if(gte({T},{st:.3f}),{pv:.4f}+({v - pv:.4f})*{p}*{p}*(3-2*{p}),{e}))"
    return e


def zoom_vf(kfs, rects, move=1.6):
    """kfs: (arrive_t, target, fx, fy, z[, move_s]); target = name of a measured box in rects (point = fx, fy inside it), or None = screen
    px (fx, fy); z None = fit the box. Returns the zoompan filter for a 1920x1080 source scaled to 3840x2160."""
    P = []
    for k in kfs:
        t, tg, fx, fy, z = k[:5]; m = k[5] if len(k) > 5 else None
        if tg is None: cx, cy, z = fx, fy, z or 1.0
        else:
            x, y, w, h = rects[tg]; cx, cy = x + fx * w, y + fy * h; z = z or min(ZW / (w * 1.12), ZH / (h * 1.4))
        P.append((t, cx, cy, z, m))
    ex = lambda i: smooth([(p[0], p[i], p[4]) for p in P], move)
    return (f"scale=3840:2160,zoompan=z='{ex(3)}':x='max(0,min(iw-iw/zoom,2*({ex(1)})-iw/zoom/2))':y='max(0,min(ih-ih/zoom,2*({ex(2)})-ih/zoom/2))':d=1:s={ZW}x{ZH}:fps={FPS},{PAD}")


def info(name):
    f = B / "shots" / f"{name}.json"; return json.loads(f.read_text()) if f.exists() else {"rects": {}, "marks": {}}


# Screen pieces in order: (start in the film, source, zoom keyframes, optional (mark, film seconds into the piece) to retime a capture).
# Times in kfs are seconds into the piece. A piece may start slightly before its scene's voice so the cut is not on the first word.
BRIEF_BARS, BRIEF_TOP = (None, 960, 650, 1.1), (None, 720, 170, 1.6)
SC = S("scout") - 2.1
R = lambda scene, i, start, d=0.0: Bt(scene, i) + d - start   # beat i of a scene, in seconds into a piece that starts at `start`
PIECES = [
    (S("open"), "cards/intro.png", [(0.01, None, 960, 540, 1.0), (8.0, None, 960, 540, 1.05, 8.0)], None),   # title and the question
    (SC, "shots/scout.webm", [(2.2, "h1", .5, .5, 2.0), (R("scout", 1, SC, .3), "prep", .45, .08, 1.7), (R("scout", 2, SC, .3), "rakan", .5, .5, 1.95),
                              (R("scout", 3, SC, .3), "herald", .5, .3, 1.8)], None),
    (S("plan"), "shots/plan.webm", [(0.01, "table", .46, .09, 1.0), (R("plan", 2, S("plan"), 2.0), "why", .5, .5, 1.0, 1.4)], None),
    (S("draft"), "shots/draft.webm", [(0.01, "order", .3, .5, 1.6), (R("draft", 1, S("draft")), None, 960, 540, 1.0), (R("draft", 2, S("draft"), 1.3), "series", .5, .5, 1.7)],
     ("lock", R("draft", 2, S("draft"), .6))),
    (S("brief"), "cards/brief.png", [(0.01, *BRIEF_TOP), (3.0, *BRIEF_BARS)], None),
    (S("model"), "shots/model.webm", [(0.01, None, 960, 540, 1.0), (7.0, None, 960, 470, 1.08, 7.0)], None),   # the question and its plain answer
    (S("run"), "cards/run.png", [(0.01, None, 960, 540, 1.0), (6.0, None, 960, 540, 1.04, 6.0)], None),
    (S("jetbrains"), "cards/brief.png", [(0.01, *BRIEF_BARS), (4.8, None, 960, 540, 1.0, 4.8)], None),
    (Bt("jetbrains", 1) + 1.6, "cards/rc.png", [(0.01, None, 960, 540, 1.0), (4.0, None, 960, 540, 1.05, 4.0)], None),
    (Bt("jetbrains", 2) - 0.2, "cards/junie.png", [(0.01, None, 960, 540, 1.0), (4.0, None, 960, 540, 1.05, 4.0)], None),
    (S("end") - 0.3, "cards/end.png", [(0.01, None, 960, 540, 1.0)], None),
]
# Callouts: small notes with a thin arrow to the element they explain, only where they add something the voice does not say.
# (piece, from, to in seconds into the piece, measured box, point inside it (fx, fy), text, strings that must be on screen in that box,
#  where the note sits: "above" the box (below it if there is no room) or "right" of the point, "right170" with a 170 px line)
CALLOUTS = [
    (1, R("scout", 2, SC, 1.0), R("scout", 3, SC, -1.7), "rakan_b", 1.0, 1.0, "Won 7 of those 9 games", ["won 7/9"], "right170"),
    (1, R("scout", 3, SC, 1.6), R("scout", 3, SC, 7.6), "herald", .145, .83, "One minute before their usual first Herald", ["15:08", "16.1 min"], "right"),
    (2, 1.0, 4.6, "early", .5, .5, "Early: they often take it, so we play it first", ["early"], "above"),
    (2, 5.0, R("plan", 2, S("plan"), 0.5), "contest", .08, .5, "13%: how often they pick it, plus half how often they ban it", ["13%"], "above"),
    (3, R("draft", 1, S("draft"), 1.0), R("draft", 2, S("draft"), -.4), "role", .5, .5, "We can set a role by hand", ["mid"], "above"),
]


def state(kfs, rects, t, move=1.6):
    """Zoom centre and factor at time t of a piece, the same easing as smooth()/zoom_vf()."""
    P = []
    for k in kfs:
        t_, tg, fx, fy, z = k[:5]; m = k[5] if len(k) > 5 else None
        if tg is None: cx, cy, z = fx, fy, z or 1.0
        else:
            x, y, w, h = rects[tg]; cx, cy = x + fx * w, y + fy * h; z = z or min(ZW / (w * 1.12), ZH / (h * 1.4))
        P.append((t_, (cx, cy, z), m))
    v = P[0][1]
    for (t0, pv, _), (t1, nv, m) in zip(P, P[1:]):
        st = max(t1 - (m or move), t0)
        if t >= t1: v = nv
        elif t >= st: p = (t - st) / (t1 - st); e = p * p * (3 - 2 * p); v = tuple(a + (b - a) * e for a, b in zip(pv, nv))
    return v


def to_frame(kfs, rects, t, X, Y):
    """Screen px of the 1920x1080 capture -> px in the finished frame at time t."""
    cx, cy, z = state(kfs, rects, t); vw, vh = 3840 / z, 2160 / z
    x0 = max(0, min(3840 - vw, 2 * cx - vw / 2)); y0 = max(0, min(2160 - vh, 2 * cy - vh / 2))
    return (2 * X - x0) * ZW / vw + (W - ZW) / 2, (2 * Y - y0) * ZH / vh


callouts = []   # (film from, film to, target x, y, target box x, y, w, h in the frame, text)
for k, a, b, key, fx, fy, text, must, side in CALLOUTS:
    start, src, kfs, _ = PIECES[k]; meta = info(Path(src).stem); x, y, w, h = meta["rects"][key]
    for m in must: assert m in meta["texts"][key], f"callout {text!r}: {m!r} is not on screen in {key}"
    assert b - a >= max(2.5, len(text.split()) / 3), f"callout {text!r} is too short: {b - a:.1f} s"
    ends = [to_frame(kfs, meta["rects"], t, x + fx * w, y + fy * h) for t in (a, (a + b) / 2, b)]
    assert max(abs(p - q) for e in ends for p, q in zip(e, ends[0])) < 1, f"callout {text!r}: the zoom moves while it is up"
    (tx, ty), (bx, by) = ends[0], to_frame(kfs, meta["rects"], a, x, y); bx2, by2 = to_frame(kfs, meta["rects"], a, x + w, y + h)
    assert 0 < tx < W and 0 < ty < ZH - 20, f"callout {text!r}: target off screen or in the caption band"
    callouts.append((start + a, start + b, tx, ty, bx, by, bx2 - bx, by2 - by, text, side))

segs = []
for i, (start, src, kfs, anchor) in enumerate(PIECES):
    end = PIECES[i + 1][0] if i + 1 < len(PIECES) else total; dur = round((end - start) * FPS) / FPS
    assert (B / src).exists(), f"missing {src}: run capture.py / cards.py first"
    out = B / "seg" / f"{i}.mp4"; segs.append(out); meta = info(Path(src).stem); vf = zoom_vf(kfs, meta["rects"])
    if src.endswith(".webm"):
        t0 = float((B / src.replace(".webm", ".t0")).read_text()); avail = probe(B / src) - t0 - 0.3
        speed = meta["marks"][anchor[0]] / anchor[1] if anchor else min(1.0, max(avail / dur, 0.7))  # anchor: make that moment land on the narration
        sh("ffmpeg", "-y", "-loglevel", "error", "-ss", t0, "-i", B / src, "-vf", f"setpts=PTS/{speed},fps={FPS},tpad=stop_mode=clone:stop_duration={dur},{vf}", "-t", dur, "-c:v", "libx264", "-crf", "18", out)
    else:
        sh("ffmpeg", "-y", "-loglevel", "error", "-loop", 1, "-framerate", FPS, "-i", B / src, "-vf", vf, "-t", f"{dur:.3f}", "-c:v", "libx264", "-crf", "18", out)
(B / "seg" / "all.txt").write_text("".join(f"file '{s}'\n" for s in segs))
sh("ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", 0, "-i", B / "seg" / "all.txt", "-c", "copy", B / "silent.mp4")

# voice track: each sentence placed at its time
pcm = bytearray(round(total * SR) * 2)
for _, (_, _, bs) in tl.items():
    for t0, _, _, f in bs:
        with wave.open(str(f)) as w: d = w.readframes(w.getnframes())
        o = round(t0 * SR) * 2; pcm[o:o + len(d)] = d
with wave.open(str(B / "voice.wav"), "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(bytes(pcm))

# captions: one transparent PNG per sentence, overlaid in the band
caps = [(a, b, c) for _, (_, _, bs) in tl.items() for a, b, c, _ in bs]
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={"width": W, "height": H})
    for i, (_, _, c) in enumerate(caps):
        pg.set_content(f'<body style="margin:0;background:transparent"><div style="position:absolute;left:0;right:0;bottom:0;height:{BAND}px;color:#fff;font:28px -apple-system,Helvetica,Arial,sans-serif;display:flex;align-items:center;justify-content:center;text-align:center;padding:0 80px;box-sizing:border-box"><span style="background:rgba(0,0,0,.85);padding:6px 16px;border-radius:4px">{c.replace("<", "&lt;")}</span></div>')
        pg.screenshot(path=B / "caps" / f"{i}.png", omit_background=True)
    for i, (_, _, tx, ty, bx, by, bw, bh, text, side) in enumerate(callouts):   # placed in the page: above the box if there is room, else below, never in the band
        pg.set_content(f"""<body style="margin:0;background:transparent"><svg width="{W}" height="{H}" style="position:absolute;left:0;top:0"><line id="l" stroke="#d9a441" stroke-width="2"/><circle cx="{tx}" cy="{ty}" r="5" fill="#d9a441"/></svg>
          <div id="c" style="position:absolute;max-width:520px;padding:8px 14px;background:rgba(15,18,22,.94);border:1px solid #d9a441;border-radius:3px;color:#f2e6cc;font:28px/1.3 -apple-system,Helvetica,Arial,sans-serif">{text}</div>""")
        pg.evaluate("""([tx, ty, bx, by, bw, bh, lim, side]) => {
            const c = document.getElementById('c'), l = document.getElementById('l'), w = c.offsetWidth, h = c.offsetHeight;
            if (side.startsWith('right')) {   // rightN: N px of line, default 56
                const left = tx + (+side.slice(5) || 56), top = Math.max(16, Math.min(ty - h / 2, lim - h)); c.style.left = left + 'px'; c.style.top = top + 'px';
                l.setAttribute('x1', left); l.setAttribute('y1', ty); l.setAttribute('x2', tx + 8); l.setAttribute('y2', ty); return;
            }
            let top = by - 46 - h; if (top < 16) top = Math.min(by + bh + 46, lim - h);
            const left = Math.max(40, Math.min(tx - 60, 1880 - w)); c.style.left = left + 'px'; c.style.top = top + 'px';
            const ey = top > ty ? top : top + h;
            l.setAttribute('x1', Math.max(left + 12, Math.min(tx, left + w - 12))); l.setAttribute('y1', ey); l.setAttribute('x2', tx); l.setAttribute('y2', ty);
        }""", [tx, ty, bx, by, bw, bh, ZH - 16, side])
        pg.screenshot(path=B / "caps" / f"c{i}.png", omit_background=True)
    br.close()
ins = sum([["-i", B / "caps" / f"{i}.png"] for i in range(len(caps))], []) + sum([["-i", B / "caps" / f"c{i}.png"] for i in range(len(callouts))], [])
chain, last = [], "0:v"
for i, (a, b) in enumerate([(a - 0.05, b + 0.15) for a, b, _ in caps] + [c[:2] for c in callouts]):
    chain.append(f"[{last}][{i + 2}:v]overlay=enable='between(t,{a:.3f},{b:.3f})'[v{i}]"); last = f"v{i}"
mp4 = OUT / "fearless-war-room-demo.mp4"
sh("ffmpeg", "-y", "-loglevel", "error", "-i", B / "silent.mp4", "-i", B / "voice.wav", *ins, "-filter_complex", ";".join(chain), "-map", f"[{last}]", "-map", "1:a",
   "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-16:TP=-1.5:LRA=7", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-t", f"{total:.3f}", "-movflags", "+faststart", mp4)
ts = lambda x: f"{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{int(x % 60):02d},{int(x % 1 * 1000):03d}"
(HERE / "captions.srt").write_text("\n".join(f"{i + 1}\n{ts(a)} --> {ts(b)}\n{c}\n" for i, (a, b, c) in enumerate(caps)))
sh("ffmpeg", "-y", "-loglevel", "error", "-ss", S("scout") + 14, "-i", mp4, "-frames:v", 1, "-vf", "scale=960:-1", HERE / "poster.png")
print(f"{mp4} {probe(mp4):.1f}s"); print({k: (round(v[0], 1), round(v[1], 1)) for k, v in tl.items()})
