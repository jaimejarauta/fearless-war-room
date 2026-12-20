"""Opponent scouting from per-game records: draft tendencies, pools, Fearless shifts, macro."""
from __future__ import annotations

from collections import Counter, defaultdict
from statistics import median

from .fearless import detect_fearless, picks_of, series_index
from .stats import clean_name, rate, shrink

ROLES = ("top", "jng", "mid", "bot", "sup")


def team_ids(records: list[dict]) -> dict[str, str]:
    """team_id -> latest name."""
    out = {}
    for r in records:
        for s in ("blue", "red"):
            out[r[s]["team_id"]] = clean_name(r[s]["name"])
    return out


def find_team(records: list[dict], query: str) -> str | None:
    q = query.lower().strip()
    names = team_ids(records)
    if query in names:
        return query
    exact = [t for t, n in names.items() if n.lower() == q]
    if exact:
        return exact[0]
    part = [t for t, n in names.items() if q in n.lower()]
    return part[0] if part else None


def team_games(records, team_id, patch=None, last_n=None, side=None, since=None):
    if last_n is not None and last_n < 1:
        raise ValueError("last_n must be at least 1")
    out = []
    for r in records:
        for s in ("blue", "red"):
            if r[s]["team_id"] == team_id and (side in (None, s)):
                if patch and not r["patch"].startswith(patch):
                    continue
                if since and r["date"] < since:
                    continue
                out.append((r, s))
    if last_n:
        out = out[-last_n:]
    return out


def dossier(records, team_id, patch=None, last_n=None, side=None, since=None) -> dict:
    games = team_games(records, team_id, patch, last_n, side, since)
    n = len(games)
    wins = sum(1 for r, s in games if r["winner_side"] == s)
    base = wins / n if n else 0.5
    # Some feeds miss ban events. Ban rates use only games with all 10 bans recorded as denominator.
    full_ban = {id(r) for r, _ in games if sum(1 for d in r["draft"] if d["action"] == "ban") == 10}
    n_ban = len(full_ban)
    picks, bans_by, bans_against = Counter(), Counter(), Counter()
    pick_w = Counter()
    phase1_ban_slots = Counter()
    first_pick, n_open = Counter(), 0
    by_role = {r: defaultdict(lambda: [0, 0]) for r in ROLES}
    player_champs = {r: defaultdict(lambda: defaultdict(lambda: [0, 0])) for r in ROLES}
    for r, s in games:
        won = r["winner_side"] == s
        opp = "red" if s == "blue" else "blue"
        for d in r["draft"]:
            if d["action"] == "pick" and d["side"] == s:
                picks[d["champion"]] += 1
                pick_w[d["champion"]] += won
            elif id(r) not in full_ban:
                continue  # numerator and denominator must cover the same games
            elif d["action"] == "ban" and d["side"] == s:
                bans_by[d["champion"]] += 1
            elif d["action"] == "ban" and d["side"] == opp:
                bans_against[d["champion"]] += 1
        opener = next((d for d in r["draft"] if d["action"] == "pick"), None)
        if opener and opener["side"] == s:  # only the pick that opens the game's picks, made by this team
            first_pick[opener["champion"]] += 1
            n_open += 1
        for pl in r["players"][s]:
            cell = player_champs[pl["role"]][pl["player"]][pl["champion"]]
            cell[0] += 1
            cell[1] += won
            rc = by_role[pl["role"]][pl["champion"]]
            rc[0] += 1
            rc[1] += won

    def top(counter, k=12, wins=None, denom=None):
        rows = []
        for c, v in counter.most_common(k):
            row = {"champion": c, "count": v, "rate": rate(v, denom if denom is not None else n)}
            if wins is not None:
                row["win"] = rate(wins[c], v)
                row["win_shrunk"] = shrink(wins[c], v, base)
            rows.append(row)
        return rows

    pools = {}
    for role in ROLES:
        pools[role] = []
        for player, champs in sorted(player_champs[role].items(), key=lambda kv: -sum(c[0] for c in kv[1].values())):
            tot = sum(c[0] for c in champs.values())
            pools[role].append({
                "player": player, "games": tot,
                "champions": [{"champion": c, "n": v[0], "wins": v[1]} for c, v in
                              sorted(champs.items(), key=lambda kv: -kv[1][0])],  # whole pool: Fearless counts need it
            })
    return {
        "team_id": team_id, "games": n, "wins": wins, "win_rate": rate(wins, n),
        "patches": sorted({r["patch"] for r, _ in games}),
        "picks": top(picks, 15, pick_w), "bans_by": top(bans_by, denom=n_ban), "bans_against": top(bans_against, denom=n_ban), "ban_games": n_ban,
        "first_pick": top(first_pick, 6, denom=n_open), "open_games": n_open, "pools": pools,
        "role_champs": {r: [{"champion": c, "n": v[0], "wins": v[1]} for c, v in
                            sorted(by_role[r].items(), key=lambda kv: -kv[1][0])[:6]] for r in ROLES},
    }


def starter_pool(records, team_id, since=None, last_n=None, players: dict[str, str] | None = None):
    """(role -> [(champion, n)], role -> player name) for one player per role: the one with the most games in the window
    (the starter), or the name given in `players` ({role: name}) when the coach picks a substitute."""
    d = dossier(records, team_id, since=since, last_n=last_n)
    pool, who = {}, {}
    for role in ROLES:
        rows = d["pools"][role]
        want = (players or {}).get(role)
        if want is not None and not any(p["player"] == want for p in rows):
            raise ValueError(f"{want} has no games in {role} in this window")
        p = next((p for p in rows if p["player"] == want), None) if want is not None else (rows[0] if rows else None)
        pool[role] = Counter({c["champion"]: c["n"] for c in p["champions"]}).most_common() if p else []
        who[role] = p["player"] if p else None
    return pool, who


def pool_for_team(records, team_id, since=None, last_n=None, players=None) -> dict[str, list[tuple[str, int]]]:
    """role -> [(champion, n)] for the team's starter in each role (see `starter_pool`)."""
    return starter_pool(records, team_id, since, last_n, players)[0]


def tendencies(records, team_id, last_n=None, top_k=4) -> dict:
    """The same team split by side and by patch: what they pick/ban on blue vs red, and how the last patches went."""
    def summary(games):
        n = len(games)
        wins = sum(1 for r, s in games if r["winner_side"] == s)
        picks, bans, first, opened = Counter(), Counter(), Counter(), 0
        for r, s in games:
            ps = [d["champion"] for d in r["draft"] if d["action"] == "pick" and d["side"] == s]
            picks.update(ps)
            opener = next((d for d in r["draft"] if d["action"] == "pick"), None)
            if opener and opener["side"] == s:
                first[opener["champion"]] += 1
                opened += 1
            bans.update(d["champion"] for d in r["draft"] if d["action"] == "ban" and d["side"] == s)
        pick = lambda c: {"champion": c[0], "count": c[1]}
        return {"games": n, "wins": wins, "win": rate(wins, n), "top_picks": [pick(c) for c in picks.most_common(top_k)],
                "top_bans": [pick(c) for c in bans.most_common(top_k)], "first_pick": [pick(c) for c in first.most_common(2)], "opened": opened}

    games = team_games(records, team_id, last_n=last_n)
    by_patch: dict[str, list] = defaultdict(list)
    for r, s in games:
        by_patch[".".join(r["patch"].split(".")[:2])].append((r, s))
    patches = sorted(by_patch, key=lambda p: [int(x) if x.isdigit() else 0 for x in p.split(".")])[-4:]
    return {"by_side": {sd: summary([(r, s) for r, s in games if s == sd]) for sd in ("blue", "red")},
            "by_patch": [{"patch": p, **summary(by_patch[p])} for p in patches]}


def fearless_profile(records, team_id) -> dict:
    """How a team's drafting changes by game number in Fearless series."""
    idx = series_index(records)
    rows = defaultdict(lambda: {"games": 0, "wins": 0, "new_champs": 0, "picks": 0, "pick_counter": Counter(), "open": Counter()})
    n_series = 0
    g1_in_g3, g3_in_g3 = [0, 0], [0, 0]  # games 1 and 3 of the series with both recorded: the fair comparison for game 3
    for sid, gl in idx.items():
        if not detect_fearless(gl, min_games=2):  # 2-0 sweeps count too
            continue
        if not any(g[s]["team_id"] == team_id for g in gl for s in ("blue", "red")):
            continue
        n_series += 1
        seen_team: set[str] = set()
        locked_before: set[str] = set()  # picked by either team in earlier games: not open any more
        team_champs = {c for g in gl for s in ("blue", "red") if g[s]["team_id"] == team_id for c in picks_of(g, s)}
        mine = {g["game_in_series"]: g for g in gl if team_id in (g["blue"]["team_id"], g["red"]["team_id"])}
        if 1 in mine and 3 in mine:
            g1 = mine[1]
            g3 = mine[3]
            g1_in_g3[0] += g1["winner_side"] == ("blue" if g1["blue"]["team_id"] == team_id else "red")
            g3_in_g3[0] += g3["winner_side"] == ("blue" if g3["blue"]["team_id"] == team_id else "red")
            g1_in_g3[1] += 1; g3_in_g3[1] += 1
        for g in gl:
            s = "blue" if g["blue"]["team_id"] == team_id else "red" if g["red"]["team_id"] == team_id else None
            if not s:
                continue
            row = rows[min(g["game_in_series"], 5)]
            row["games"] += 1
            row["wins"] += g["winner_side"] == s
            ps = picks_of(g, s)
            row["picks"] += len(ps)
            row["new_champs"] += sum(1 for c in ps if c not in seen_team)
            row["pick_counter"].update(ps)
            row["open"].update(team_champs - locked_before)  # games where each champion could still have been picked
            seen_team.update(ps)
            locked_before.update(picks_of(g))
    out = []
    for gnum in sorted(rows):
        r = rows[gnum]
        out.append({"game": gnum, "games": r["games"], "win": rate(r["wins"], r["games"]),
                    "top_picks": [{"champion": c, "count": v, "open": r["open"][c]} for c, v in r["pick_counter"].most_common(6)],
                    "distinct_picks": len(r["pick_counter"])})
    return {"fearless_series": n_series, "by_game": out, "includes_sweeps": True,
            "game1_of_game3_series": rate(*g1_in_g3), "game3_of_game3_series": rate(*g3_in_g3)}


TILT_MIN = 8  # games needed in each group before comparing at all


def _next_games(records, team_id=None):
    """Each game that follows the team's previous game in the same series, tagged with how that previous game went.
    With no team_id, every team's games (the league line). Records walk in date order, so 'so far' never looks ahead."""
    seen: dict[str, Counter] = defaultdict(Counter)  # team -> its picks so far
    prev: dict[tuple, dict] = {}  # (series, team) -> its previous game
    out = []
    for r in sorted(records, key=lambda r: (r["date"], r["game_in_series"])):
        for s in ("blue", "red"):
            t = r[s]["team_id"]
            if team_id not in (None, t):
                continue
            picks = [d["champion"] for d in r["draft"] if d["action"] == "pick" and d["side"] == s]
            p = prev.get((r["series_id"], t))
            if p and p["game"] == r["game_in_series"] - 1 and picks:
                comfort = {c for c, _ in seen[t].most_common(10)} if sum(seen[t].values()) >= 50 else None
                out.append({"after": "win" if p["won"] else "loss", "game": r["game_in_series"], "won": r["winner_side"] == s,
                            "first_selection": next(d["side"] for d in r["draft"] if d["action"] == "pick") == s,
                            "comfort_open": None if comfort is None else picks[0] in comfort, "picks": picks})
            prev[(r["series_id"], t)] = {"game": r["game_in_series"], "won": r["winner_side"] == s}
            seen[t].update(picks)
    return out


TILT_SINCE = "2026-01-01"  # from 2026 first selection is the right to choose side or draft order, so older games are not comparable


def tilt(records, team_id, since: str = TILT_SINCE) -> dict:
    """How the team drafts in the game right after it lost one, next to the game right after it won one (same series, all history).

    Three tells: who picked first (the draft shows who picked first, not who chose it; under the 2026 rules the team that just
    lost usually chooses, so its own rate is compared with other teams in the same league(s), same period), whether they won,
    and whether their first pick of the game was one of their 10 most picked champions so far.
    Later games of a Fearless series lock comfort champions for everyone, so each group shows its average game number."""
    era = [r for r in records if r["date"] >= since]
    leagues = {r.get("event", "").split(" - ")[0] for r in era if team_id in (r["blue"]["team_id"], r["red"]["team_id"])}
    games = _next_games(era, team_id)
    g = {k: [x for x in games if x["after"] == k] for k in ("loss", "win")}
    league = [x for x in _next_games([r for r in era if r.get("event", "").split(" - ")[0] in leagues]) if x["after"] == "loss"]
    league_fs = sum(x["first_selection"] for x in league) / len(league) if league else None

    def r_(rows, key):
        v = [x[key] for x in rows if x[key] is not None]
        return rate(sum(v), len(v))

    def verdict(a, b=None, p=None):
        if a["n"] < TILT_MIN or (b is not None and b["n"] < TILT_MIN):
            return "not enough data"
        if b is None:
            return "clear difference" if p is not None and not a["lo"] <= p <= a["hi"] else "no clear difference"
        return "clear difference" if a["lo"] > b["hi"] or b["lo"] > a["hi"] else "no clear difference"

    fs = r_(g["loss"], "first_selection")
    tells = [{"key": "first_selection", "what": "picked first", "after_loss": fs, "after_win": r_(g["win"], "first_selection"),
              "league_after_loss": league_fs, "verdict": verdict(fs, p=league_fs)}]
    for key, what in (("won", "won that game"), ("comfort_open", "opened with a top-10 champion")):
        a, b = r_(g["loss"], key), r_(g["win"], key)
        tells.append({"key": key, "what": what, "after_loss": a, "after_win": b, "verdict": verdict(a, b)})
    groups = {k: {"games": len(v), "avg_game": round(sum(x["game"] for x in v) / len(v), 1) if v else None,
                  "top_picks": [{"champion": c, "count": n} for c, n in Counter(c for x in v for c in x["picks"]).most_common(4)]}
              for k, v in g.items()}
    return {"after_loss": groups["loss"], "after_win": groups["win"], "min_games": TILT_MIN, "tells": tells,
            "since": since, "leagues": sorted(x for x in leagues if x),
            "enough": min(len(v) for v in g.values()) >= TILT_MIN}


def macro(records, team_id, patch=None, last_n=None, side=None) -> dict:
    games = team_games(records, team_id, patch, last_n, side)
    n = len(games)
    keys = ("dragon", "herald", "grub", "tower", "baron")
    first = {k: [0, 0, []] for k in keys}  # got-first, eligible, times
    fb = [0, 0]
    for r, s in games:
        for k in keys:
            objs = sorted((o for o in r["objectives"] if o["obj"] == k), key=lambda o: o["t"])
            if objs:
                first[k][1] += 1
                if objs[0]["side"] == s:
                    first[k][0] += 1
                    first[k][2].append(objs[0]["t"])
        if r.get("first_kill_side"):
            fb[1] += 1
            fb[0] += r["first_kill_side"] == s
    out = {"games": n, "first_blood": rate(*fb)}
    for k in keys:
        g, e, ts = first[k]
        out["first_" + k] = {**rate(g, e), "median_time_s": median(ts) if ts else None}
    return out


# Early jungle readings. Positions are logged when a player acts, so a reading is a sample near the time, not a track.
JUNGLE_TIMES = (90, 150, 195)  # 1:30, 2:30, 3:15
READ_WINDOW_S = 15
PITS = {"grub": (5000, 10400), "herald": (5000, 10400), "dragon": (9900, 4400)}
PIT_RADIUS = 3000
# "Near the pit" is read 60 to 90 s before the kill. Any closer and it only catches the jungler already fighting the
# objective (about four games in five for dragon); 75 s asks whether he was set up early. It says where he was, not why.
PIT_LEAD_S, PIT_LEAD_WINDOW_S = 75, 15


def _reading(samples, t, window=READ_WINDOW_S):
    """The sample closest to t, if within the window."""
    best = min(samples, key=lambda s: abs(s[0] - t), default=None)
    return best[1:] if best and abs(best[0] - t) <= window else None


def zone(side, x, y) -> str:
    """Where a point is, from the team's own point of view. The blue base is bottom-left, red top-right; the river
    runs along x + y = 15000, and the top lane is on the y > x side."""
    if x + y < 3500 or x + y > 26500:
        return "base"
    if abs(y - x) < 2500:
        return "middle"
    own = (x + y < 15000) == (side == "blue")
    return f"{'own' if own else 'enemy'} {'top' if y > x else 'bot'} side"


def jungle(records, team_id, last_n=None, side=None) -> dict:
    """Where the team's jungler is at set times, and where he is just before the team's first big objective."""
    games = team_games(records, team_id, last_n=last_n, side=side)
    times = []
    for t in JUNGLE_TIMES:
        zones = Counter()
        for r, s in games:
            xy = _reading(r.get("jng_pos", {}).get(s, []), t)
            if xy:
                zones[zone(s, *xy)] += 1
        times.append({"t": t, "readings": sum(zones.values()), "games": len(games),
                      "zones": [{"zone": z, "count": c} for z, c in zones.most_common()]})
    first = {o: {"games": 0, "whens": [], "readings": 0, "near_pit": 0} for o in PITS}
    for r, sd in games:  # the first big objective of each game, grouped by which one it was
        mine = sorted((o for o in r["objectives"] if o["side"] == sd and o["obj"] in PITS), key=lambda o: o["t"])
        if not mine:
            continue
        f = first[mine[0]["obj"]]
        f["games"] += 1
        f["whens"].append(mine[0]["t"])
        xy = _reading(r.get("jng_pos", {}).get(sd, []), mine[0]["t"] - PIT_LEAD_S, PIT_LEAD_WINDOW_S)
        if xy:
            px, py = PITS[mine[0]["obj"]]
            f["readings"] += 1
            f["near_pit"] += (xy[0] - px) ** 2 + (xy[1] - py) ** 2 <= PIT_RADIUS ** 2
    for f in first.values():
        f["median_time_s"] = median(f.pop("whens")) if f["whens"] else None
    return {"times": times, "first_objective": first}


MAP_SIZE, MAP_CELLS = 15000, 10  # the map is 15000 units wide; the heatmap bins it into 10 x 10 squares


def jungle_map(records, team_id, last_n=None, side=None) -> list[dict]:
    """Jungler positions binned into squares for a minimap, from the team's own point of view (red readings are
    mirrored across the river, so its base is bottom-left and top stays top). One layer per set time, plus one for 60 to 90 s before the team's
    first big objective. Only counts leave this function, never game ids."""
    games = team_games(records, team_id, last_n=last_n, side=side)
    layers = {t: [] for t in (*JUNGLE_TIMES, "pit")}
    for r, s in games:
        pos = r.get("jng_pos", {}).get(s, [])
        mine = sorted((o["t"] for o in r["objectives"] if o["side"] == s and o["obj"] in PITS))
        for key in layers:
            t = mine[0] - PIT_LEAD_S if key == "pit" and mine else key
            xy = _reading(pos, t, PIT_LEAD_WINDOW_S if key == "pit" else READ_WINDOW_S) if key != "pit" or mine else None
            if xy:
                layers[key].append(xy if s == "blue" else (MAP_SIZE - xy[1], MAP_SIZE - xy[0]))
    out = []
    for key, pts in layers.items():
        cells = Counter((min(int(x * MAP_CELLS // MAP_SIZE), MAP_CELLS - 1), min(int(y * MAP_CELLS // MAP_SIZE), MAP_CELLS - 1))
                        for x, y in pts)
        out.append({"label": "60 to 90 s before first objective" if key == "pit" else f"{key // 60}:{key % 60:02d}",
                    "readings": len(pts), "games": len(games), "cells": [[i, j, c] for (i, j), c in sorted(cells.items())]})
    return out
