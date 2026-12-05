# Guidelines for Junie / AI agents in this repo
- Python 3.12+ (3.14 preferred: stdlib `compression.zstd`). Run tests with `pytest`.
- GRID data licence: NEVER commit data (.zst, .jsonl, extracts) and never copy files from the GRID starter repo into this repo. Data lives outside the repo (`STL_DATA_DIR`). Derived caches go to `cache/` (git-ignored).
- Tests run on synthetic data from `warroom/synth.py`. One optional smoke test reads the local GRID cache if it exists and is skipped otherwise.
- Keep the web UI dependency-free (stdlib server + one HTML file). No network calls at runtime.
- Every number shown to a coach carries its sample size.
