"""Turn GRID LoL feeds + meta tables into compact per-game records.

One streaming pass per feed. We keep only the draft order (pick/ban events in
feed order) and objective timings. Results, patch, sides and rosters come from the
`meta/` tables, which the starter README says are built from the final feed state.

Output goes to an ignored cache directory, never into git (data licence).
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from .feed import read_jsonl_zst

ROLES = ("top", "jng", "mid", "bot", "sup")
OBJ_PREFIX = {
    "slayVoidGrub": "grub",
    "slayRiftHerald": "herald",
    "slayBaron": "baron",
    "slayVoraciousAtakhan": "atakhan",
    "slayDrake": "dragon",
}


def _ts(s: str) -> float:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def _norm_obj(action: str) -> str | None:
    """Map `slayOceanDrake` etc to coarse objective names."""
    if not action.startswith("slay"):
        return None
    if action.endswith("Drake") or action.endswith("Dragon"):
        return "dragon"
    if action.startswith("slayRiftScuttler"):
        return None
    return OBJ_PREFIX.get(action)


POS_WINDOW_S = 2400  # Herald is slain from 14:00 and sometimes after 35:00, so readings must reach well past ten minutes


def _positions(ev: dict):
    """(player_id, x, y) readings in an event. The feed logs a player's position when that player acts,
    and every player's position in the full-state events, so readings are sparse, not a continuous track."""
    st = (ev.get("actor") or {}).get("state") or {}
    pos = (st.get("game") or {}).get("position")
    if pos and ev["actor"].get("id"):
        yield ev["actor"]["id"], pos["x"], pos["y"]
    for team in st.get("teams") or []:
        for pl in team.get("players") or []:
            if pl.get("position") and pl.get("id"):
                yield pl["id"], pl["position"]["x"], pl["position"]["y"]


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def scan_feed(path: Path, starts: dict[str, float] | None = None) -> dict[str, dict]:
    """Return {game_id: {"draft": [...], "objectives": [...], "first_tower": ...}}."""
    games: dict[str, dict] = {}
    started: dict[str, float] = dict(starts or {})  # meta `started_at` equals the clock-start event
    rolled_back: set[str] = set()
    for env in read_jsonl_zst(path):
        for ev in env.get("events", []):
            typ = ev["type"]
            ss = ev.get("seriesState") or {}
            gl = ss.get("games") or []
            gid = gl[0].get("id") if gl else None
            if typ == "series-!started-game":
                tgt = (ev.get("target") or {}).get("id") or gid
                if tgt:
                    rolled_back.add(tgt)
                continue
            if gid is None:
                continue
            g = games.setdefault(gid, {"draft": [], "objectives": [], "kills": [], "pos": {}})
            t = _ts(env["occurredAt"])
            if gid in started and 0 <= t - started[gid] <= POS_WINDOW_S:
                for pid, x, y in _positions(ev):
                    g["pos"].setdefault(pid, {})[int(t - started[gid])] = (x, y)
            if typ in ("team-picked-character", "team-banned-character"):
                champ = ev["target"]["id"]
                name = (ev["target"].get("stateDelta") or ev["target"].get("state") or {}).get("name") or champ  # never None
                g["draft"].append({
                    "action": "pick" if "picked" in typ else "ban",
                    "team_id": ev["actor"]["id"],
                    "side": (ev["actor"].get("state") or {}).get("side"),
                    "champion_id": champ,
                    "champion": name,
                    "seq": env["sequenceNumber"],
                })
            elif typ in ("team-!picked-character", "team-!banned-character"):
                champ = ev["target"]["id"]
                act = "pick" if "picked" in typ else "ban"
                g["draft"] = [d for d in g["draft"] if not (d["champion_id"] == champ and d["action"] == act and d["team_id"] == ev["actor"]["id"])]
            elif typ == "game-started-gameClock" and gid not in started:
                started[gid] = t
            elif gid in started:
                rel = round(t - started[gid], 1)
                if typ.startswith("player-completed-slay") or typ.startswith("team-completed-slay"):
                    obj = _norm_obj((ev.get("target") or {}).get("type", ""))
                    if obj:
                        team = (ev["actor"].get("state") or {}).get("teamId") or ev["actor"]["id"]
                        g["objectives"].append({"t": rel, "team_id": team, "obj": obj})
                elif typ in ("player-destroyed-tower", "team-destroyed-tower"):
                    team = (ev["actor"].get("state") or {}).get("teamId") or ev["actor"]["id"]
                    g["objectives"].append({"t": rel, "team_id": team, "obj": "tower"})
                elif typ == "player-killed-player":
                    team = (ev["actor"].get("state") or {}).get("teamId")
                    if team and len(g["kills"]) < 1:
                        g["kills"].append({"t": rel, "team_id": team})
    for gid in rolled_back:
        games.pop(gid, None)
    return games


def build_records(data_dir: Path, event_filter: str | None = None, limit: int | None = None, progress=None) -> list[dict]:
    data_dir = Path(data_dir)
    series = {r["series_id"]: r for r in read_csv(data_dir / "lol" / "series.csv")}
    games = [r for r in read_csv(data_dir / "meta" / "games.csv") if r["title"] == "lol"]
    rosters = defaultdict(list)
    for r in read_csv(data_dir / "meta" / "rosters.csv"):
        if r["title"] == "lol":
            rosters[(r["game_id"], r["team_id"])].append(r)
    by_series = defaultdict(list)
    for g in games:
        if g["session_valid"] == "True" and g["finished"] == "True" and g["winner_team_id"]:
            by_series[g["series_id"]].append(g)
    records: list[dict] = []
    n = 0
    for sid, gl in by_series.items():
        srow = series.get(sid)
        if not srow or (event_filter and event_filter.lower() not in srow["event"].lower()):
            continue
        feed = data_dir / srow["file"]
        if not feed.exists():
            continue
        scanned = scan_feed(feed, {g["game_id"]: _ts(g["started_at"]) for g in gl})
        n += 1
        if progress:
            progress(n, sid)
        gl.sort(key=lambda g: (g["started_at"], int(g["game_number"])))
        for idx, g in enumerate(gl, start=1):
            sc = scanned.get(g["game_id"])
            if not sc or not sc["draft"]:
                continue
            sides = {"blue": None, "red": None}
            for k in ("1", "2"):
                sides[g[f"team{k}_side"]] = {"team_id": g[f"team{k}_id"], "name": g[f"team{k}_name"]}
            if not sides["blue"] or not sides["red"]:
                continue
            players = {}
            for side, t in sides.items():
                rs = [r for r in rosters[(g["game_id"], t["team_id"])] if r["participation_status"] == "active"][:5]
                players[side] = [{"role": ROLES[i], "player": r["player_name"], "player_id": r["player_id"],
                                  "champion": r["character_name"]} for i, r in enumerate(rs)]
            winner_side = "blue" if g["winner_team_id"] == sides["blue"]["team_id"] else "red"
            tid2side = {sides["blue"]["team_id"]: "blue", sides["red"]["team_id"]: "red"}
            records.append({
                "series_id": sid, "game_id": g["game_id"], "game_in_series": idx,
                "event": srow["event"], "stage": srow["stage"], "date": g["started_at"],
                "patch": g["patch"], "blue": sides["blue"], "red": sides["red"],
                "winner_side": winner_side, "players": players,
                "draft": [{**d, "side": tid2side.get(d["team_id"], d["side"])} for d in sc["draft"]],
                "objectives": [{**o, "side": tid2side.get(o["team_id"])} for o in sc["objectives"]],
                "first_kill_side": tid2side.get(sc["kills"][0]["team_id"]) if sc["kills"] else None,
                "duration_s": max([o["t"] for o in sc["objectives"]] or [0]),
                "_pos": sc["pos"],
            })
        if limit and n >= limit:
            break
    records.sort(key=lambda r: r["date"])
    assign_roles(records)
    for r in records:  # keep only the junglers' readings, once roles are known
        pos = r.pop("_pos")
        jng = {side: next((p["player_id"] for p in r["players"][side] if p["role"] == "jng"), None) for side in ("blue", "red")}
        r["jng_pos"] = {side: [[t, *xy] for t, xy in sorted(pos.get(jng[side], {}).items())] for side in jng}
    return records


def assign_roles(records: list[dict], rounds: int = 4) -> None:
    """Roster order in meta/rosters.csv is not always top-jng-mid-bot-sup (e.g. Team Liquid).
    Re-assign roles per team-game: choose the permutation of the five players over the five roles
    that best matches how often each player has played each role (a player's own history) and how
    often each champion is played in each role, iterating from the roster-order prior. Pure
    data-driven, no hard-coded champion list. A flex champion (Corki, Camille) takes the role of
    the player who picked it."""
    from itertools import permutations
    from math import log
    perms = list(permutations(range(5)))
    for rnd in range(rounds):
        cnt: dict[str, list[int]] = defaultdict(lambda: [0] * 5)
        pcnt: dict[str, list[int]] = defaultdict(lambda: [0] * 5)
        for r in records:
            for side in ("blue", "red"):
                for pl in r["players"][side]:
                    cnt[pl["champion"]][ROLES.index(pl["role"])] += 1
                    pcnt[pl["player_id"]][ROLES.index(pl["role"])] += 1
        changed = 0
        for r in records:
            for side in ("blue", "red"):
                pls = r["players"][side]
                if len(pls) != 5:
                    continue
                best, best_s = None, -1e18
                for perm in perms:
                    # first round: champions only, so a team whose roster rows are scrambled cannot teach the
                    # player history its own order; later rounds add the (now order-free) player history
                    sc = sum(log((cnt[pls[i]["champion"]][perm[i]] + 0.5) / (sum(cnt[pls[i]["champion"]]) + 2.5))
                             + (log((pcnt[pls[i]["player_id"]][perm[i]] + 0.5) / (sum(pcnt[pls[i]["player_id"]]) + 2.5)) if rnd else 0)
                             for i in range(5))
                    if sc > best_s:
                        best, best_s = perm, sc
                for i, pl in enumerate(pls):
                    if ROLES[best[i]] != pl["role"]:
                        changed += 1
                    pl["role"] = ROLES[best[i]]
        if rnd and not changed:
            break
    for r in records:
        for side in ("blue", "red"):
            r["players"][side].sort(key=lambda p: ROLES.index(p["role"]))


def save(records: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, separators=(",", ":")) + "\n")


def load(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        recs = [json.loads(x) for x in f if x.strip()]
    for r in recs:  # a nameless pick or ban (older cache, odd feed) would crash every counter downstream
        r["draft"] = [d for d in r["draft"] if d.get("champion")]
    return recs
