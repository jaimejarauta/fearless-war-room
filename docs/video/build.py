#!/usr/bin/env python3
"""Assemble out/fearless-war-room-demo.mp4 (+ .srt, poster.png) from build/shots (capture.py), build/cards (cards.py)
and the Kokoro wavs in build/tts (tts.py), voice only (no music, so no third-party audio). Screen 1742x980 on top, caption box in the bottom 100 px.
Every screen piece is a slow zoom (zoompan) onto the line being spoken; see PIECES. Small callouts with a thin arrow point at what they explain;
see CALLOUTS (each checked against the text on screen, held at least 2.5 s, and only while the zoom is still).
  uv run --no-project --with playwright python build.py"""
import hashlib, json, subprocess, wave
from pathlib import Path
from playwright.sync_api import sync_playwright
import narration as N, anim as A

HERE = Path(__file__).parent; B = HERE / "build"; OUT = HERE / "out"; OUT.mkdir(exist_ok=True); (B / "seg").mkdir(exist_ok=True); (B / "caps").mkdir(exist_ok=True)
W, H, FPS, SR, BAND = 1920, 1080, 30, 24000, 100
sh = lambda *a: subprocess.run([str(x) for x in (a[:1] + ("-threads", 2) + a[1:] if a[0] == "ffmpeg" else a)], check=True)
probe = lambda f: float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]))
ZW, ZH = 1742, 980  # the screen area; the rest of the 1920x1080 frame is dark and holds the caption
K = 4  # the capture is scaled to K x 1920 before zoompan, so its whole-pixel crop steps are 1/K px on screen: no jitter
CW, CH, CX, CY = 1620, 910, 150, 66   # the screen sits in a window of this size at this place on the 1920x1080 frame (frame.png)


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
    return (f"scale={1920 * K}:{1080 * K}:flags=bicubic,zoompan=z='{ex(3)}':x='max(0,min(iw-iw/zoom,{K}*({ex(1)})-iw/zoom/2))':y='max(0,min(ih-ih/zoom,{K}*({ex(2)})-ih/zoom/2))':d=1:s={CW}x{CH}:fps={FPS}")


def info(name):
    f = B / "shots" / f"{name}.json"; return json.loads(f.read_text()) if f.exists() else {"rects": {}, "marks": {}}


# Screen pieces in order: (start in the film, source, zoom keyframes, optional (mark, film seconds into the piece) to retime a capture).
# Times in kfs are seconds into the piece. A piece may start slightly before its scene's voice so the cut is not on the first word.
BRIEF_BARS, BRIEF_TOP = (None, 960, 650, 1.1), (None, 720, 170, 1.6)
SC = S("scout") - 2.1
R = lambda scene, i, start, d=0.0: Bt(scene, i) + d - start   # beat i of a scene, in seconds into a piece that starts at `start`
PIECES = [
    (S("open"), "anim:intro", None, None),   # title and the question
    (SC, "shots/scout.webm", [(0.01, None, 960, 540, 1.0), (2.2, "h1", .5, .5, 2.3), (R("scout", 1, SC, .3), "prep", .45, .08, 1.95), (R("scout", 2, SC, .3), "rakan", .5, .5, 2.2),
                              (R("scout", 3, SC, .3), "herald", .5, .3, 2.05)], None),
    (S("plan"), "shots/plan.webm", [(0.01, "table", .46, .09, 1.0), (R("plan", 2, S("plan"), 2.0), "why", .5, .5, 1.0, 1.4)], None),
    (S("draft"), "shots/draft.webm", [(0.01, None, 960, 540, 1.0), (1.8, "order", .5, .5, 1.25), (R("draft", 1, S("draft")), None, 960, 540, 1.0), (R("draft", 2, S("draft"), 1.3), "series", .5, .5, 1.7)],
     ("lock", R("draft", 2, S("draft"), .6))),
    (S("brief"), "cards/brief.png", [(0.01, *BRIEF_TOP), (3.0, *BRIEF_BARS)], None),
    (S("model"), "shots/model.webm", [(0.01, None, 960, 540, 1.0), (7.0, None, 960, 540, 1.0, 7.0)], None),   # the question and its plain answer
    (S("run"), "anim:run", None, None),
    (S("jetbrains"), "anim:rc", None, None),
    (Bt("jetbrains", 2) - 0.2, "anim:sample", None, None),
    (S("end") - 0.3, "anim:end", None, None),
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
    cx, cy, z = state(kfs, rects, t); vw, vh = 1920 * K / z, 1080 * K / z
    x0 = max(0, min(1920 * K - vw, K * cx - vw / 2)); y0 = max(0, min(1080 * K - vh, K * cy - vh / 2))
    return (K * X - x0) * CW / vw + CX, (K * Y - y0) * CH / vh + CY


callouts = []   # (film from, film to, target x, y, target box x, y, w, h in the frame, text)
for k, a, b, key, fx, fy, text, must, side in CALLOUTS:
    start, src, kfs, _ = PIECES[k]; meta = info(Path(src).stem); x, y, w, h = meta["rects"][key]
    for m in must: assert m in meta["texts"][key], f"callout {text!r}: {m!r} is not on screen in {key}"
    assert b - a >= max(2.5, len(text.split()) / 3), f"callout {text!r} is too short: {b - a:.1f} s"
    ends = [to_frame(kfs, meta["rects"], t, x + fx * w, y + fy * h) for t in (a, (a + b) / 2, b)]
    assert max(abs(p - q) for e in ends for p, q in zip(e, ends[0])) < 1, f"callout {text!r}: the zoom moves while it is up"
    (tx, ty), (bx, by) = ends[0], to_frame(kfs, meta["rects"], a, x, y); bx2, by2 = to_frame(kfs, meta["rects"], a, x + w, y + h)
    assert 0 < tx < W and CY < ty < CY + CH - 20, f"callout {text!r}: target off screen or in the caption band"
    callouts.append((start + a, start + b, tx, ty, bx, by, bx2 - bx, by2 - by, text, side))

segs = []
ANIM_AT = {   # card -> (beat times in seconds into the card, how long the motion lasts)
    "intro": ([Bt("open", 0) - S("open"), Bt("open", 1) - S("open")], Bt("open", 1) - S("open") + 1.6),
    "run": (Bt("run", 0) - S("run") + 0.6, Bt("run", 0) - S("run") + 7.6),
    "rc": ([Bt("jetbrains", 0) - S("jetbrains"), Bt("jetbrains", 1) - S("jetbrains")], Bt("jetbrains", 1) - S("jetbrains") + 4.5),
    "sample": (3.2, 8.0),
    "end": (Bt("end", 0) - S("end") + 1.9, Bt("end", 0) - S("end") + 5.5),
}
with sync_playwright() as p:   # the window frame and the animated cards, as PNGs
    br = p.chromium.launch(); pg = br.new_page(viewport={"width": W, "height": H})
    pg.set_content(f"""<body style="margin:0;width:{W}px;height:{H}px;background:radial-gradient(1300px 800px at 50% 40%,#202b3a,#10151c)"><div style="position:absolute;left:{CX - 2}px;top:{CY - 38}px;width:{CW + 4}px;height:{CH + 40}px;
      background:#1c232c;border-radius:12px 12px 0 0;box-shadow:0 40px 90px #000a,0 0 0 1px #34404e"><div style="position:absolute;left:20px;top:11px;display:flex;gap:9px"><i style="width:14px;height:14px;border-radius:7px;background:#e2574a"></i><i style="width:14px;height:14px;border-radius:7px;background:#d9a441"></i><i style="width:14px;height:14px;border-radius:7px;background:#5fb760"></i></div>
      <div style="position:absolute;left:50%;top:5px;transform:translateX(-50%);width:420px;height:26px;border-radius:13px;background:#10151c;color:#7d8b99;font:15px/26px -apple-system,Helvetica,Arial,sans-serif;text-align:center">localhost:8780</div></div>""")
    pg.screenshot(path=B / "frame.png")
    for i, (start, src, kfs, anchor) in enumerate(PIECES):
        end = PIECES[i + 1][0] if i + 1 < len(PIECES) else total; dur = round((end - start) * FPS) / FPS
        out = B / "seg" / f"{i}.mp4"; segs.append(out)
        fd = ("" if i == 0 else ",fade=t=in:st=0:d=0.3") + ("" if i == len(PIECES) - 1 else f",fade=t=out:st={dur - 0.2:.3f}:d=0.2")   # a short dip between pieces
        if src.startswith("anim:"):
            name = src[5:]; bt, alen = ANIM_AT[name]; d = A.render(pg, name, bt, min(dur, alen))
            sh("ffmpeg", "-y", "-loglevel", "error", "-framerate", FPS, "-i", d / "%04d.png", "-vf", f"tpad=stop_mode=clone:stop_duration={dur},fps={FPS},format=yuv420p{fd}", "-t", f"{dur:.3f}", "-c:v", "libx264", "-crf", "18", out)
            continue
        assert (B / src).exists(), f"missing {src}: run capture.py / cards.py first"
        meta = info(Path(src).stem); vf = zoom_vf(kfs, meta["rects"]); ov = f"[0:v][z]overlay={CX}:{CY}:shortest=1,fps={FPS},format=yuv420p{fd}"
        if src.endswith(".webm"):
            t0 = float((B / src.replace(".webm", ".t0")).read_text()); avail = probe(B / src) - t0 - 0.3
            speed = meta["marks"][anchor[0]] / anchor[1] if anchor else min(1.0, max(avail / dur, 0.7))  # anchor: make that moment land on the narration
            sh("ffmpeg", "-y", "-loglevel", "error", "-loop", 1, "-framerate", FPS, "-i", B / "frame.png", "-ss", t0, "-i", B / src, "-filter_complex",
               f"[1:v]setpts=PTS/{speed},fps={FPS},tpad=stop_mode=clone:stop_duration={dur},{vf}[z];{ov}", "-t", dur, "-c:v", "libx264", "-crf", "18", out)
        else:
            sh("ffmpeg", "-y", "-loglevel", "error", "-loop", 1, "-framerate", FPS, "-i", B / "frame.png", "-loop", 1, "-framerate", FPS, "-i", B / src, "-filter_complex",
               f"[1:v]{vf}[z];{ov}", "-t", f"{dur:.3f}", "-c:v", "libx264", "-crf", "18", out)
    br.close()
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
        }""", [tx, ty, bx, by, bw, bh, CY + CH - 16, side])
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
