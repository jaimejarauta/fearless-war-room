#!/usr/bin/env python3
"""Kokoro-82M voice (af_heart), one wav per sentence into build/tts. Run from docs/video:
  uv run --no-project --python 3.12 --with kokoro --with soundfile --with "misaki[en]" python tts.py"""
import hashlib, json, os
from pathlib import Path
import numpy as np, soundfile as sf
from kokoro import KPipeline
import narration as N

OUT = Path(__file__).parent / "build" / "tts"; OUT.mkdir(parents=True, exist_ok=True)
pipe = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
for beats in (N.NARR_V2 if os.environ.get('VIDEO') == 'v2' else N.NARR).values():
    for text, _ in beats:
        key = hashlib.sha1(json.dumps([text, N.VOICE, N.SPEED]).encode()).hexdigest()[:16]
        f = OUT / f"{key}.wav"
        if f.exists(): continue
        a = np.concatenate([x[2] for x in pipe(text, voice=N.VOICE, speed=N.SPEED, split_pattern=r"\n+")])
        loud = np.flatnonzero(np.abs(a) > 0.01); a = a[max(loud[0] - 480, 0):loud[-1] + 960]  # trim padding
        sf.write(f, a, 24000); print(f"{len(a)/24000:5.1f}s {text}", flush=True)
