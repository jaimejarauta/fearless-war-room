#!/usr/bin/env python3
"""Assemble out/fearless-war-room-demo.mp4 (+ .srt, narration.txt, poster.png) from build/shots (capture.py), build/cards
(cards.py) and the Kokoro wavs in build/tts (tts.py). Screen 1742x980 on top, caption in its own 100 px band, voice only.
  uv run --no-project --with playwright python build.py"""
import hashlib, json, subprocess, wave
from pathlib import Path
from playwright.sync_api import sync_playwright
import narration as N

HERE = Path(__file__).parent; B = HERE / "build"; OUT = HERE / "out"; OUT.mkdir(exist_ok=True); (B / "seg").mkdir(exist_ok=True); (B / "caps").mkdir(exist_ok=True)
W, H, FPS, SR, BAND = 1920, 1080, 30, 24000, 100
VISUAL = {"title": ["cards/title.png"], "scout": ["shots/scout.webm"], "plan": ["shots/plan.webm"], "draft": ["shots/draft.webm"], "brief": ["cards/brief.png"],
          "model": ["shots/model.webm"], "jetbrains": ["cards/jb1.png", "cards/jb2.png", "cards/jb3.png"], "end": ["cards/end.png"]}
sh = lambda *a: subprocess.run([str(x) for x in a], check=True)
probe = lambda f: float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]))
FIT = f"scale={W}:{H - BAND}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:0:#0f1216,fps={FPS},format=yuv420p"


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
for vs in VISUAL.values():
    for v in vs: assert (B / v).exists(), f"missing {v}: run capture.py / cards.py first (the PyCharm screenshot must be real)"

segs = []
for name, (start, dur, bs) in tl.items():
    vs = VISUAL[name]; out = B / "seg" / f"{name}.mp4"; segs.append(out)
    if vs[0].endswith(".webm"):
        src = B / vs[0]; t0 = float((B / vs[0].replace(".webm", ".t0")).read_text()); avail = probe(src) - t0 - 0.3
        speed = min(max(avail / dur, 0.7), 2.5)  # play faster or slower to fit; any remainder is frozen or cut
        sh("ffmpeg", "-y", "-loglevel", "error", "-ss", t0, "-i", src, "-vf", f"setpts=PTS/{speed},{FIT},tpad=stop_mode=clone:stop_duration={dur}", "-t", dur, "-c:v", "libx264", "-crf", "18", out)
    else:
        parts = []
        for i, v in enumerate(vs):  # one still per sentence, switching at the sentence start
            a = 0 if i == 0 else bs[i][0] - start - N.PAUSE / 2; b = dur if i == len(vs) - 1 else bs[i + 1][0] - start - N.PAUSE / 2
            p = B / "seg" / f"{name}{i}.mp4"; parts.append(p)
            sh("ffmpeg", "-y", "-loglevel", "error", "-loop", 1, "-framerate", FPS, "-i", B / v, "-vf", FIT, "-t", f"{b - a:.3f}", "-c:v", "libx264", "-crf", "18", p)
        (B / "seg" / f"{name}.txt").write_text("".join(f"file '{p}'\n" for p in parts))
        sh("ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", 0, "-i", B / "seg" / f"{name}.txt", "-c", "copy", out)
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
sh("ffmpeg", "-y", "-loglevel", "error", "-ss", tl["draft"][0] + 12, "-i", mp4, "-frames:v", 1, "-vf", "scale=960:-1", HERE / "poster.png")
print(f"{mp4} {probe(mp4):.1f}s"); print({k: (round(v[0], 1), round(v[1], 1)) for k, v in tl.items()})
