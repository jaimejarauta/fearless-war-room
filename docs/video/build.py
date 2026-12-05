#!/usr/bin/env python3
"""Assemble out/fearless-war-room-demo.mp4 (+ .srt, poster.png) from build/shots (capture.py), build/cards (cards.py)
and the Kokoro wavs in build/tts (tts.py), with a quiet music bed. Screen 1742x980 on top, caption box in the bottom 100 px.
Every screen piece is a slow zoom (zoompan) onto the line being spoken; see PIECES.
  uv run --no-project --with playwright python build.py"""
import hashlib, json, subprocess, wave
from pathlib import Path
from playwright.sync_api import sync_playwright
import narration as N

HERE = Path(__file__).parent; B = HERE / "build"; OUT = HERE / "out"; OUT.mkdir(exist_ok=True); (B / "seg").mkdir(exist_ok=True); (B / "caps").mkdir(exist_ok=True)
W, H, FPS, SR, BAND = 1920, 1080, 30, 24000, 100
sh = lambda *a: subprocess.run([str(x) for x in a], check=True)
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
PIECES = [
    (S("open"), "cards/brief.png", [(0.01, None, 720, 300, 1.4), (4.8, None, 960, 420, 1.1, 4.8)], None),   # the finished one-page brief, a real capture
    (S("scout") - 2.1, "shots/scout.webm", [(2.2, "h1", .5, .5, 2.0), (9.8, "prep", .45, .08, 1.7), (14.6, "rakan", .5, .5, 1.95)], None),
    (S("plan"), "shots/plan.webm", [(0.01, "table", .46, .09, 1.0), (6.5, "table", .46, .09, 1.15, 6.5), (11.0, "why", .5, .5, 1.0)], None),
    (S("draft"), "shots/draft.webm", [(1.6, "order", .3, .5, 1.6), (4.3, "odds", .5, .5, 1.7), (6.6, "recs", .5, .35, 1.5), (9.4, "series", .5, .5, 1.7)], ("lock", 8.6)),
    (S("brief"), "cards/brief.png", [(0.01, *BRIEF_TOP), (3.6, *BRIEF_BARS)], None),
    (S("model"), "shots/model.webm", [(0.01, None, 960, 420, 1.0), (7.8, None, 960, 420, 1.1, 7.8)], None),   # the one real sentence, table scrolled out of view
    (S("jetbrains"), "cards/brief.png", [(0.01, *BRIEF_BARS), (4.8, None, 960, 540, 1.0, 4.8)], None),
    (Bt("jetbrains", 1) + 1.6, "cards/rc.png", [(0.01, None, 960, 540, 1.0), (4.0, None, 960, 540, 1.05, 4.0)], None),
    (Bt("jetbrains", 2) - 0.2, "cards/junie.png", [(0.01, None, 960, 540, 1.0), (4.0, None, 960, 540, 1.05, 4.0)], None),
    (S("end") - 0.3, "cards/end.png", [(0.01, None, 960, 540, 1.0)], None),
]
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

def with_music(voice, out, total, music):
    """Quiet music bed under the voice; it ducks further while someone speaks. Track and licence in music/CREDITS.txt."""
    import subprocess
    f = ("[0:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit[v][sc];"
         "[1:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=-21dB,afade=t=in:d=2,afade=t=out:st=%.2f:d=3[m];"
         "[m][sc]sidechaincompress=threshold=0.02:ratio=6:attack=20:release=500[d];"
         "[v][d]amix=inputs=2:duration=longest:normalize=0" % max(total - 3, 0))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(voice), "-stream_loop", "-1", "-i", str(music),
                    "-filter_complex", f, "-t", "%.3f" % total, str(out)], check=True)
    return out


# captions: one transparent PNG per sentence, overlaid in the band
caps = [(a, b, c) for _, (_, _, bs) in tl.items() for a, b, c, _ in bs]
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={"width": W, "height": H})
    for i, (_, _, c) in enumerate(caps):
        pg.set_content(f'<body style="margin:0;background:transparent"><div style="position:absolute;left:0;right:0;bottom:0;height:{BAND}px;color:#fff;font:28px -apple-system,Helvetica,Arial,sans-serif;display:flex;align-items:center;justify-content:center;text-align:center;padding:0 80px;box-sizing:border-box"><span style="background:rgba(0,0,0,.85);padding:6px 16px;border-radius:4px">{c.replace("<", "&lt;")}</span></div>')
        pg.screenshot(path=B / "caps" / f"{i}.png", omit_background=True)
    pg.screenshot(path=HERE / "poster.png") if False else None
    br.close()
ins = sum([["-i", B / "caps" / f"{i}.png"] for i in range(len(caps))], [])
chain, last = [], "0:v"
for i, (a, b, _) in enumerate(caps):
    chain.append(f"[{last}][{i + 2}:v]overlay=enable='between(t,{a - 0.05:.3f},{b + 0.15:.3f})'[v{i}]"); last = f"v{i}"
mp4 = OUT / "fearless-war-room-demo.mp4"
sh("ffmpeg", "-y", "-loglevel", "error", "-i", B / "silent.mp4", "-i", with_music(B / "voice.wav", B / "voice_music.wav", total, HERE / "music" / "bed.mp3"), *ins, "-filter_complex", ";".join(chain), "-map", f"[{last}]", "-map", "1:a",
   "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-16:TP=-1.5:LRA=7", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-t", f"{total:.3f}", "-movflags", "+faststart", mp4)
ts = lambda x: f"{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{int(x % 60):02d},{int(x % 1 * 1000):03d}"
(HERE / "captions.srt").write_text("\n".join(f"{i + 1}\n{ts(a)} --> {ts(b)}\n{c}\n" for i, (a, b, c) in enumerate(caps)))
sh("ffmpeg", "-y", "-loglevel", "error", "-ss", S("scout") + 14, "-i", mp4, "-frames:v", 1, "-vf", "scale=960:-1", HERE / "poster.png")
print(f"{mp4} {probe(mp4):.1f}s"); print({k: (round(v[0], 1), round(v[1], 1)) for k, v in tl.items()})
