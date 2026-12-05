"""warroom CLI: build | serve | brief | backtest."""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

from . import ingest

DEFAULT_CACHE = Path("cache/records.jsonl")


def data_dir(arg: str | None) -> Path:
    p = Path(arg or os.environ.get("STL_DATA_DIR", "../stl-hackathon-2026-grid-starter")).expanduser()
    if not (p / "lol" / "series.csv").exists():
        sys.exit(f"GRID data not found at {p}. Clone the starter repo (see README) or pass --data / set STL_DATA_DIR.")
    return p


def cmd_build(a):
    recs = ingest.build_records(data_dir(a.data), a.event, a.limit,
                                progress=lambda n, sid: print(f"\r{n} series (last {sid})", end="", file=sys.stderr))
    ingest.save(recs, Path(a.out))
    print(f"\n{len(recs)} games -> {a.out}")


def _core(a):
    from .app import Core
    if a.demo:
        from . import synth
        with tempfile.TemporaryDirectory() as d:  # records are in memory once built: nothing is left behind
            synth.generate(Path(d))
            recs = ingest.build_records(Path(d))
        return Core(recs, source="SYNTHETIC DEMO DATA (not real matches)")
    p = Path(a.records)
    if not p.exists():
        sys.exit(f"{p} missing: run `warroom build` first (or use --demo).")
    return Core(ingest.load(p))


def cmd_serve(a):
    from .app import serve
    serve(_core(a), port=a.port)


def cmd_brief(a):
    from .brief import brief, brief_html
    print((brief_html if a.html else brief)(_core(a), a.team, a.opp), end="")


def cmd_backtest(a):
    core = _core(a)
    print(json.dumps(core.backtest(), indent=2))


def main(argv=None):
    p = argparse.ArgumentParser(prog="warroom", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="stream GRID LoL feeds into the (git-ignored) cache")
    b.add_argument("--data"), b.add_argument("--event"), b.add_argument("--limit", type=int)
    b.add_argument("--out", default=str(DEFAULT_CACHE))
    b.set_defaults(fn=cmd_build)
    for name, fn in (("serve", cmd_serve), ("backtest", cmd_backtest), ("brief", cmd_brief)):
        s = sub.add_parser(name)
        s.add_argument("--records", default=str(DEFAULT_CACHE))
        s.add_argument("--demo", action="store_true", help="synthetic data, no GRID needed")
        if name == "brief":
            s.add_argument("--html", action="store_true", help="self-contained printable HTML instead of Markdown")
            s.add_argument("team", help="our team"), s.add_argument("opp", help="opponent")
        if name == "serve":
            s.add_argument("--port", type=int, default=8780)
        s.set_defaults(fn=fn)
    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
