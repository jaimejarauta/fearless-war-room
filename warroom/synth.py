"""SYNTHETIC data in the GRID layout, for tests and for running without the licensed data.

Nothing here is real match data: teams, players and results are random. It exists so the
tool (and CI) can run end to end, and so the adapter boundary is exercised. Real insights
need the official GRID starter repo (see README).
"""
from __future__ import annotations

import csv
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from compression import zstd as _zstd  # type: ignore

    def _write_zst(path: Path, text: str):
        with _zstd.open(path, "wt", encoding="utf-8") as f:
            f.write(text)
except ImportError:  # pragma: no cover
    import zstandard as _zstd  # type: ignore

    def _write_zst(path: Path, text: str):
        with _zstd.open(path, "wt", encoding="utf-8") as f:
            f.write(text)

CHAMPS = ["Aatrox", "Ahri", "Azir", "Corki", "Jhin", "Leona", "Rell", "Sejuani", "Vi", "Xin Zhao", "Gnar", "Rumble",
          "Taliyah", "Viktor", "Varus", "Ezreal", "Rakan", "Nautilus", "Wukong", "Sion", "Jayce", "Ambessa",
          "Orianna", "Kai'Sa", "Braum", "Alistar", "Skarner", "Yone", "Ashe", "Miss Fortune",
          "Lulu", "Karma", "Zed", "Irelia", "Kalista", "Draven", "Thresh", "Lee Sin", "Nidalee", "Syndra",
          "Camille", "Renekton", "Jax", "Poppy", "Maokai", "Elise", "Vex", "Ryze", "Sylas", "Ziggs",
          "Jinx", "Tristana", "Caitlyn", "Xayah", "Senna", "Pyke", "Bard", "Zyra", "Morgana", "Blitzcrank"]
# Each champion plays one real role, so demo drafts and screenshots show believable lineups.
ROLE_POOLS = [
    ["Aatrox", "Gnar", "Jayce", "Renekton", "Jax", "Camille", "Irelia", "Ambessa", "Sion", "Poppy", "Rumble"],
    ["Vi", "Xin Zhao", "Sejuani", "Wukong", "Skarner", "Lee Sin", "Elise", "Nidalee", "Maokai"],
    ["Ahri", "Azir", "Taliyah", "Viktor", "Orianna", "Yone", "Zed", "Syndra", "Sylas", "Ryze", "Vex", "Corki", "Ziggs"],
    ["Jhin", "Varus", "Ezreal", "Kai'Sa", "Ashe", "Miss Fortune", "Kalista", "Draven", "Jinx", "Tristana", "Caitlyn", "Xayah"],
    ["Leona", "Rell", "Rakan", "Nautilus", "Braum", "Alistar", "Lulu", "Karma", "Thresh", "Senna", "Pyke", "Bard", "Zyra", "Morgana", "Blitzcrank"],
]
TEAMS = [("1", "Alpha Esports"), ("2", "Bravo Gaming"), ("3", "Charlie Club"), ("4", "Delta Five"),
         ("5", "Echo Prime"), ("6", "Foxtrot FC")]
PLAYERS = {t: [f"{n[:3]}{i}" for i in range(5)] for t, n in TEAMS}


def _env(seq, ts, sid, events):
    return {"id": f"env{seq}", "correlationId": "c", "occurredAt": ts.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "seriesId": sid, "sequenceNumber": seq, "events": events}


def _ev(typ, actor, target, gid, extra=None):
    a, act, t = typ.split("-", 2)
    return {"id": f"e{random.random()}", "type": typ, "actor": actor, "action": act, "target": target,
            "seriesState": {"id": "s", "games": [{"id": gid}]}, "seriesStateDelta": {}, "includesFullState": False, **(extra or {})}


def generate(out: Path, n_series: int = 60, seed: int = 7) -> Path:
    rnd = random.Random(seed)
    random.seed(seed)
    out = Path(out)
    (out / "lol").mkdir(parents=True, exist_ok=True)
    (out / "meta").mkdir(parents=True, exist_ok=True)
    start = datetime(2026, 1, 10, 12, tzinfo=timezone.utc)
    skill = {t: rnd.uniform(-0.4, 0.4) for t, _ in TEAMS}
    strength = {c: rnd.uniform(-0.3, 0.3) for c in CHAMPS}
    series_rows, game_rows, roster_rows = [], [], []
    for si in range(n_series):
        sid = str(1000 + si)
        a, b = rnd.sample(TEAMS, 2)
        when = start + timedelta(days=si)
        series_rows.append({"series_id": sid, "event": "SYNTH League - Split 1 2026", "stage": "Regular Season",
                            "scheduled_start": when.strftime("%Y-%m-%dT%H:%M:%SZ"), "teams": f"{a[1]} vs {b[1]}",
                            "file": f"lol/events_{sid}_grid.jsonl.zst"})
        locked: set[str] = set()
        wins = {a[0]: 0, b[0]: 0}
        lines, seq, gi = [], 1, 0
        while max(wins.values()) < 2:
            gi += 1
            gid = f"g{sid}-{gi}"
            blue, red = (a, b) if gi % 2 else (b, a)
            ts = when + timedelta(minutes=60 * gi)
            used: set[str] = set()
            draft = []
            order = [("ban", "b"), ("ban", "r")] * 3 + [("pick", "b"), ("pick", "r"), ("pick", "r"), ("pick", "b"),
                     ("pick", "b"), ("pick", "r")] + [("ban", "r"), ("ban", "b")] * 2 + [("pick", "r"), ("pick", "b"),
                     ("pick", "b"), ("pick", "r")]
            picks = {"b": [], "r": []}
            for act, sd in order:
                pool = [c for c in CHAMPS if c not in used and (act == "ban" or c not in locked)]
                if act == "pick":  # the side's n-th pick plays role n (top, jng, mid, bot, sup): a champion from that role's pool
                    pool = [c for c in pool if c in ROLE_POOLS[len(picks[sd])]] or pool
                c = rnd.choice(pool)
                used.add(c)
                team = blue if sd == "b" else red
                draft.append((act, sd, team, c))
                if act == "pick":
                    picks[sd].append(c)
            for act, sd, team, c in draft:
                ts += timedelta(seconds=30)
                actor = {"type": "team", "id": team[0], "state": {"id": team[0], "name": team[1],
                                                                   "side": "blue" if sd == "b" else "red"}}
                target = {"type": "character", "id": f"id-{c}", "stateDelta": {"name": c}}
                lines.append(_env(seq, ts, sid, [_ev(f"team-{'picked' if act == 'pick' else 'banned'}-character", actor, target, gid)]))
                seq += 1
            ts += timedelta(minutes=2)
            lines.append(_env(seq, ts, sid, [_ev("game-started-gameClock", {"type": "game", "id": gid}, {"type": "gameClock", "id": "x"}, gid)]))
            seq += 1
            # fixed readings so tests know the answer: blue starts in its top jungle, red in its bot jungle,
            # and blue is at the dragon pit 75 s before the dragon (6:00) and at the top pit 75 s before the Herald (15:00)
            for team, spots in ((blue, {90: (3500, 8500), 150: (3500, 8500), 195: (3500, 8500), 285: (9900, 4400), 825: (5000, 10400)}),
                                (red, {t: (12000, 9000) for t in (90, 150, 195, 285, 825)})):
                for i in range(5):
                    pid = f"{team[0]}{i}"
                    for sec, (x, y) in spots.items():
                        actor = {"type": "player", "id": pid, "state": {"teamId": team[0], "game": {
                            "id": pid, "name": PLAYERS[team[0]][i], "position": {"x": x, "y": y}}}}
                        lines.append(_env(seq, ts + timedelta(seconds=sec), sid,
                                          [_ev("player-used-ability", actor, {"type": "ability", "id": "a"}, gid)]))
                        seq += 1
            # blue/red strength -> winner
            def power(team, ps):
                return skill[team[0]] + sum(strength[c] for c in ps) / 5
            pb = 1 / (1 + 2.718 ** (-(power(blue, picks["b"]) - power(red, picks["r"]) + 0.1) * 3))
            blue_wins = rnd.random() < pb
            winner = blue if blue_wins else red
            wins[winner[0]] += 1
            first = blue if rnd.random() < pb else red
            for k, (obj, minute) in enumerate((("player-completed-slayRiftHerald", 15), ("player-completed-slayInfernalDrake", 6))):
                scorer = first if k == 0 else winner
                ts2 = ts + timedelta(minutes=minute)
                lines.append(_env(seq, ts2, sid, [_ev(obj, {"type": "player", "id": "p", "state": {"teamId": scorer[0]}},
                                                      {"type": "slay" + obj.split("slay")[1], "id": "o"}, gid)]))
                seq += 1
            locked.update(picks["b"] + picks["r"])
            sides = ((blue, "blue", picks["b"]), (red, "red", picks["r"]))
            game_rows.append({"title": "lol", "series_id": sid, "game_id": gid, "game_number": gi, "map": "Summoner's Rift",
                              "patch": "16.1", "started_at": ts.strftime("%Y-%m-%dT%H:%M:%S.000Z"), "finished": "True",
                              "winner_team_id": winner[0], "team1_id": blue[0], "team1_name": blue[1], "team1_side": "blue",
                              "team1_score": 10, "team2_id": red[0], "team2_name": red[1], "team2_side": "red",
                              "team2_score": 5, "session": 1, "session_valid": "True"})
            for team, side, ps in sides:
                for i, c in enumerate(ps):
                    roster_rows.append({"title": "lol", "series_id": sid, "game_id": gid, "game_number": gi,
                                        "team_id": team[0], "team_name": team[1], "side": side,
                                        "player_id": f"{team[0]}{i}", "player_name": PLAYERS[team[0]][i],
                                        "character_id": f"id-{c}", "character_name": c,
                                        "participation_status": "active", "session": 1})
        _write_zst(out / "lol" / f"events_{sid}_grid.jsonl.zst", "\n".join(json.dumps(l) for l in lines) + "\n")

    def dump(path, rows):
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    dump(out / "lol" / "series.csv", series_rows)
    dump(out / "meta" / "games.csv", game_rows)
    dump(out / "meta" / "rosters.csv", roster_rows)
    return out
