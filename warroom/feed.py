"""Stream GRID JSON Lines feeds (zstd compressed). Never loads a whole file in memory."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator

try:  # Python 3.14+ ships zstd in the standard library
    from compression import zstd as _zstd  # type: ignore

    def _open(path: Path):
        return _zstd.open(path, "rt", encoding="utf-8")
except ImportError:  # pragma: no cover - depends on interpreter
    import zstandard as _zstd  # type: ignore

    def _open(path: Path):
        return _zstd.open(path, "rt", encoding="utf-8")


def read_jsonl_zst(path: str | Path) -> Iterator[dict]:
    """Yield one envelope per line of a .jsonl.zst file (or plain .jsonl)."""
    path = Path(path)
    if path.suffix == ".zst":
        f = _open(path)
    else:
        f = open(path, encoding="utf-8")
    with f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)
