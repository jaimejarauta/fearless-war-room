"""Small statistics helpers: Wilson interval and empirical-Bayes shrinkage."""
from __future__ import annotations

from math import sqrt


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, (c - m) / d), min(1.0, (c + m) / d))


def shrink(k: float, n: float, prior: float, strength: float = 8.0) -> float:
    """Posterior mean of a rate with a Beta prior worth `strength` games."""
    return (k + prior * strength) / (n + strength)


def rate(k: int, n: int) -> dict:
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "p": (k / n if n else 0.0), "lo": lo, "hi": hi}


SPONSORS = ("Kia", "Alienware")  # third-party brand names in some team names; the video rules forbid showing them


def clean_name(name: str) -> str:
    """Team name without a trailing sponsor brand: 'Cloud9 Kia' -> 'Cloud9'."""
    for w in SPONSORS:
        if name.lower().endswith(" " + w.lower()):
            return name[:-len(w) - 1]
    return name
