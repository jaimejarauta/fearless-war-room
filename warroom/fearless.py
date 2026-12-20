"""Fearless Draft rules and per-series state.

Hard Fearless (used in LCK Cup, LCK, LEC, LTA Fearless series): a champion picked in a
previous game of the series cannot be picked again by either team. Bans are unaffected.
`detect_fearless` infers from data whether a played series followed that rule.
"""
from __future__ import annotations

from collections import defaultdict


def picks_of(game: dict, side: str | None = None) -> list[str]:
    return [d["champion"] for d in game["draft"] if d["action"] == "pick" and (side is None or d["side"] == side)]


def detect_fearless(games: list[dict], min_games: int = 3) -> bool:
    """A series (>=``min_games`` games) is Fearless if no champion is picked twice by anyone.

    Default 3 is conservative; the scouting profile passes 2 so 2-0 sweeps are not dropped
    (they are real Fearless games; 2 games without a repeat is weaker evidence than 3)."""
    if len(games) < min_games:
        return False
    seen: set[str] = set()
    for g in games:
        ps = picks_of(g)
        if any(c in seen for c in ps):
            return False
        seen.update(ps)
    return True


def series_index(records: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        out[r["series_id"]].append(r)
    for g in out.values():
        g.sort(key=lambda r: r["game_in_series"])
    return out


class FearlessSeries:
    """Live tracker of locked champions across a best-of-N."""

    def __init__(self, best_of: int = 5, hard: bool = True):
        self.best_of, self.hard = best_of, hard
        self.history: list[dict] = []  # [{"blue": [...], "red": [...], "winner": "blue"}]

    def record_game(self, blue_picks: list[str], red_picks: list[str], winner: str | None = None) -> None:
        if len(self.history) >= self.best_of:
            raise ValueError("series already has the maximum number of games")
        self.history.append({"blue": list(blue_picks), "red": list(red_picks), "winner": winner})

    def locked(self) -> set[str]:
        if not self.hard:
            return set()
        return {c for g in self.history for c in g["blue"] + g["red"]}

    def available(self, champion: str) -> bool:
        return champion not in self.locked()

    def pool_health(self, pool: dict[str, list[tuple[str, int]]]) -> dict[str, dict]:
        """pool: role -> [(champion, games played)] for one roster, best first.
        Returns per role how much of the player's top-5 is gone, and what is left."""
        lock = self.locked()
        out = {}
        for role, champs in pool.items():
            top = [c for c, _ in champs[:5]]
            gone = [c for c in top if c in lock]
            left = [(c, n) for c, n in champs if c not in lock][:5]
            out[role] = {"top5": top, "locked": gone, "remaining": left,
                         "pinch": len(gone) / max(1, len(top))}
        return out


def series_best_of(games: list[dict]) -> int:
    """Series length from the result: a team with 3 wins (or a 4th game) means best-of-five; a finished 2-1 means best-of-three."""
    wins = defaultdict(int)
    for r in games:
        wins[r["blue"]["team_id"] if r["winner_side"] == "blue" else r["red"]["team_id"]] += 1
    return 5 if len(games) >= 4 or max(wins.values()) >= 3 else 3


def series_starts(records: list[dict], limit: int = 30) -> list[dict]:
    """Played Fearless series (3+ games) as board start points, newest first.

    One entry per game from 3 on (with `best_of`, 3 or 5, so a best-of-three decider is not read as game 3 of five): the two teams of that game and the champions picked in the
    games before it, so the draft board can open at that game with the locks already set."""
    series = [g for g in series_index(records).values() if detect_fearless(g)]
    series.sort(key=lambda g: g[0]["date"], reverse=True)
    out = []
    for g in series[:limit]:
        locked: list[str] = []
        winners: list[str] = []  # team id that won each earlier game
        for i, r in enumerate(g):
            if i >= 2:
                out.append({"series_id": r["series_id"], "game": i + 1, "blue": r["blue"]["team_id"],
                            "red": r["red"]["team_id"], "locked": list(locked),
                            # the side that picks first holds first selection, whatever the map side
                            "best_of": series_best_of(g),
                            "first_selection": next((d["side"] for d in r["draft"] if d["action"] == "pick"), "blue"),
                            "date": r["date"][:10], "event": r["event"],
                            # a replay may only use what was known before this game was played
                            "as_of": r["date"], "winners": list(winners)})
            locked += picks_of(r)
            winners.append(r[r["winner_side"]]["team_id"])
    return out
