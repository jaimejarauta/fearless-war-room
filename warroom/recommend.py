"""Ban/pick recommendations and plain-English 'how to win' insights, each with evidence."""
from __future__ import annotations

from collections import Counter
from itertools import permutations
from math import log

from .model import DraftModel
from .scout import ROLES, dossier, fearless_profile, jungle, macro, starter_pool, team_games
from .stats import shrink


def _logit(p: float) -> float:
    p = min(max(p, 1e-3), 1 - 1e-3)
    return log(p / (1 - p))


def role_counts(records: list[dict], team_id: str | None = None, team_weight: int = 20) -> dict[str, Counter]:
    """How often each champion is played in each role. With `team_id`, that team's own games count
    `team_weight` times as much, so a flex pick follows how this team plays it."""
    c: dict[str, Counter] = {}
    for r in records:
        for s in ("blue", "red"):
            w = team_weight if r[s]["team_id"] == team_id else 1
            for pl in r["players"][s]:
                c.setdefault(pl["champion"], Counter())[pl["role"]] += w
    return c


def champion_roles(records: list[dict], team_id: str | None = None) -> dict[str, str]:
    return {k: v.most_common(1)[0][0] for k, v in role_counts(records, team_id).items()}


def assign_picked(champs: list[str], counts: dict[str, Counter], fixed: dict[str, str] | None = None) -> dict[str, str]:
    """Give each picked champion its own role, maximising the summed role shares (a flex pick
    goes where the team still needs it). `fixed` holds roles the user set by hand: those stay.
    Brute force over role permutations: at most 5 picks."""
    fixed = fixed or {}
    def share(c, r):  # how typical this role is for the champion, so popular champions do not outvote flex picks
        k = counts.get(c, Counter())
        return k[r] / (sum(k.values()) + 1)
    ok = (p for p in permutations(ROLES, len(champs)) if all(p[i] == fixed.get(c, p[i]) for i, c in enumerate(champs)))
    best = max(ok, key=lambda p: sum(share(c, r) for c, r in zip(champs, p)), default=())
    return dict(zip(champs, best))


def _usage(records, team_id, last_n=None, since=None):
    games = team_games(records, team_id, last_n=last_n, since=since)
    n = len(games)
    base = sum(1 for r, s in games if r["winner_side"] == s) / n if n else 0.5
    cnt, win = Counter(), Counter()
    for r, s in games:
        won = r["winner_side"] == s
        for d in r["draft"]:
            if d["action"] == "pick" and d["side"] == s:
                cnt[d["champion"]] += 1
                win[d["champion"]] += won
    return n, base, cnt, win


def recommend_bans(records, model: DraftModel, my_team, opp_team, unavailable: set[str],
                   last_n: int | None = 40, top_k: int = 6, since: str | None = None,
                   open_roles: set[str] | None = None) -> list[dict]:
    """Rank champions to ban by expected logit gain = opp pick prob x (champion strength + opp comfort).
    With `open_roles`, only champions the opponent plays in one of those roles (roles it has not filled yet)."""
    n, base, cnt, win = _usage(records, opp_team, last_n, since)
    roles = champion_roles(records)
    opp_played = Counter((pl["champion"], pl["role"]) for r, s in team_games(records, opp_team, last_n=last_n, since=since)
                         for pl in r["players"][s])
    # my team's own record against each champion (it on the opposing side): a champion we already beat is a worse ban
    my_n, my_base, faced, my_win_vs = 0, 0.5, Counter(), Counter()
    my_games = team_games(records, my_team, last_n=last_n, since=since) if my_team else []
    if my_games:
        my_n = len(my_games)
        my_base = sum(1 for r, s in my_games if r["winner_side"] == s) / my_n
        for r, s in my_games:
            won = r["winner_side"] == s
            for d in r["draft"]:
                if d["action"] == "pick" and d["side"] != s:
                    faced[d["champion"]] += 1
                    my_win_vs[d["champion"]] += won
    rows = []
    for c, k in cnt.items():
        if c in unavailable or k < 3:  # too few games to call a habit
            continue
        theirs = [r for r in ROLES if opp_played[(c, r)] >= 1] or [roles.get(c)]
        theirs = [r for r in theirs if open_roles is None or r in open_roles]
        if not theirs:
            continue
        p_pick = shrink(k, n, 0.0, 4.0)
        comfort = _logit(shrink(win[c], k, base, 6.0)) - _logit(base)
        strength = model.champion_effect(c)
        # how much worse (logit) my team does when facing it, shrunk toward my base rate: this team-specific term
        my_threat = (_logit(my_base) - _logit(shrink(my_win_vs[c], faced[c], my_base, 6.0))) if my_n else 0.0
        gain = p_pick * (strength + comfort + my_threat)
        rows.append({"champion": c, "role": max(theirs, key=lambda r: opp_played[(c, r)]), "opp_pick_rate": k / n if n else 0, "opp_games": k,
                     "opp_sample": n, "opp_win_rate": win[c] / k, "model_strength": strength, "my_threat": my_threat, "my_faced": faced[c],
                     "expected_logit_gain": gain, "win_prob_gain_pp": 100 * 0.25 * gain,
                     "why": f"{opp_team_name(model, opp_team)} pick it in {k}/{n} games and win {win[c]}/{k} with it."})
    rows = [r for r in rows if r["expected_logit_gain"] > 0]  # never suggest a ban the model scores as harmful
    rows.sort(key=lambda r: -r["expected_logit_gain"])
    return rows[:top_k]


CONTEST_MIN = 0.10  # below about one game in ten the opponent is not contesting it, whatever its rank in the role
BAN_WEIGHT = 0.5  # a ban costs us a champion for one game; a pick locks it for the rest of the series
HOLD_MAX = 0.25  # never advise holding a champion whose contest score (pick rate + BAN_WEIGHT x ban rate) is above this


def window_advice(left: int) -> dict:
    """What 'early' and 'hold' mean with `left` games still to play (a best-of-five has five)."""
    if left >= 4:
        spend, keep = "in the next game or two", "for the last three games"
    elif left == 3:
        spend, keep = "in the next game", "for the last two games"
    elif left == 2:
        spend, keep = "in this game", "for the last game"
    else:
        return {"spend": "now", "keep": None,
                "label": {"early": "play now", "hold": "play now", "contested": "contested"},
                "early": "Last game: the opponent contests it, so play it only if it is your best pick.",
                "hold": "Last game: there is nothing left to save it for, so play it if it is your best pick.",
                "contested": "Last game: the opponent contests it and our edge is below the role median."}
    return {"spend": spend, "keep": keep, "label": {"early": "play early", "hold": "save", "contested": "expect competition"},
            "early": f"Opponent contests it more than most of our options in this role: spend it {spend}.",
            "hold": f"Rarely taken by the opponent: should still be open, so keep it {keep}.",
            "contested": "Opponent contests it but our edge on it is below the role median: do not plan around keeping it."}


def plan_champions(plan, roles=None) -> set[str]:
    """Champions the series plan says to play (early or hold), for the given roles (default all)."""
    return {o["champion"] for r in (roles or ROLES) for o in plan["roles"][r]["options"] if o["window"] in ("early", "hold")}


def plan_series(records, model: DraftModel, my_team, opp_team, locked: set[str] | None = None,
                last_n: int | None = 40, per_role: int = 5, played: int | None = None, best_of: int = 5,
                players: dict[str, str] | None = None) -> dict:
    """Series-level Fearless plan: which of our champions to spend early and which to hold for games 3-5.

    A champion the opponent contests is lost to us once they pick it in an earlier game, so we play it first
    or accept losing it; one they rarely touch will still be there later, so it is the reserve. The call is
    mostly relative within the role (contest-rate rank), but never hold above HOLD_MAX.
    A champion appears under one role only (where we have played it most): in Fearless it is gone for every role.
    """
    locked = locked or set()
    if played is None:  # both teams lock 5 picks a game, so locks alone tell how many games are done
        played = len(locked) // 10
    left = max(1, best_of - played)  # best of five: an upper bound, a sweep ends it sooner
    _, _, opp_cnt, _ = _usage(records, opp_team, last_n)
    opp_n = max(1, len(team_games(records, opp_team, last_n=last_n)))
    # a game with a cut-off ban log cannot say what they did not ban: count bans only over complete logs
    full = [(r, s) for r, s in team_games(records, opp_team, last_n=last_n)
            if sum(d["action"] == "ban" for d in r["draft"]) >= 10]
    opp_bans = Counter(d["champion"] for r, s in full
                       for d in r["draft"] if d["action"] == "ban" and d["side"] == s and d["champion"])
    n, base, cnt, win = _usage(records, my_team, last_n)
    pool, who = starter_pool(records, my_team, last_n=last_n, players=players)  # one player per role: his games only

    def score(c):
        return model.champion_effect(c) + _logit(shrink(win[c], max(cnt[c], 1), base, 6.0)) - _logit(base)

    home: dict[str, tuple[str, int]] = {}  # champion -> (role, role_games) with most games, ties to first role listed
    for role in ROLES:
        for c, k in pool[role]:
            if c not in locked and (c not in home or k > home[c][1]):
                home[c] = (role, k)
    plan = {}
    for role in ROLES:
        rows = []
        for c, k in pool[role]:
            if c in locked:
                continue
            if home[c][0] != role:
                continue
            rows.append({"champion": c, "role_games": k, "my_games": cnt[c], "my_win": win[c], "score": score(c),
                         "opp_picks": opp_cnt[c], "opp_bans": opp_bans[c], "opp_games": opp_n, "opp_ban_games": len(full),
                         "opp_contest": opp_cnt[c] / opp_n + BAN_WEIGHT * opp_bans[c] / max(1, len(full)),
                         "also": [r for r in ROLES if r != role and any(x == c for x, _ in pool[r])]})
        deep = sum(1 for r in rows if r["role_games"] >= 2)  # whole unlocked pool, before truncating
        rows.sort(key=lambda r: -r["score"])
        rows = rows[:per_role]
        if rows:
            med = sorted(r["score"] for r in rows)[len(rows) // 2]
            risks = sorted(r["opp_contest"] for r in rows)
            cut = risks[-max(1, round(len(rows) * 0.4))]  # top ~40% of contest rates inside this role
            for r in rows:
                if r["opp_contest"] >= CONTEST_MIN and r["opp_contest"] >= cut or r["opp_contest"] > HOLD_MAX:
                    r["window"] = "early" if r["score"] >= med else "contested"
                else:
                    r["window"] = "hold"
        plan[role] = {"options": rows, "depth": deep,
                      "player": who[role], "warning": f"Only {deep} champion(s) with 2+ games here and {left} game(s) left: may need off-pool picks." if deep < left else None}
    return {"my_team": my_team, "opp_team": opp_team, "games_left": left, "best_of": best_of, "advice": window_advice(left), "roles": plan}


def opp_team_name(model: DraftModel, team_id: str) -> str:
    return model.names.get(team_id, team_id)


def recommend_picks(records, model: DraftModel, my_team, unavailable: set[str], role: str | None = None,
                    last_n: int | None = 40, top_k: int = 6, since: str | None = None,
                    open_roles: set[str] | None = None) -> list[dict]:
    n, base, cnt, win = _usage(records, my_team, last_n, since)
    roles = champion_roles(records, my_team)
    played = Counter((pl["champion"], pl["role"]) for r, s in team_games(records, my_team, last_n=last_n, since=since)
                     for pl in r["players"][s])
    rows = []
    for c, k in cnt.items():
        # every role the team really played it in (even once: it is open there and a real option); else its usual role
        mine = [r for r in ROLES if played[(c, r)] >= 1] or [roles.get(c)]
        mine = [r for r in mine if (not role or r == role) and (open_roles is None or r in open_roles)]
        if c in unavailable or not mine:
            continue
        comfort = _logit(shrink(win[c], k, base, 6.0)) - _logit(base)
        strength = model.champion_effect(c)
        score = strength + comfort
        rows.append({"champion": c, "role": max(mine, key=lambda r: played[(c, r)]), "my_games": k, "my_sample": n,
                     "my_win_rate": win[c] / k, "model_strength": strength, "score": score,
                     "why": f"Played {k}/{n} times, won {win[c]}."})
    rows.sort(key=lambda r: -r["score"])
    return rows[:top_k]


def _zone_text(top: list[dict]) -> str:
    """Name tied zones: up to three, then how many more."""
    names = [z["zone"] for z in top]
    if len(names) > 3:
        return f"{', '.join(names[:3])} and {len(names) - 3} more"
    return " or ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def insights(records, opp_team: str, my_team: str | None = None, last_n: int | None = 40,
             side: str | None = None, ours: set[str] | None = None) -> list[dict]:
    """Evidence-backed statements a coach can act on (optionally for one map side).
    `ours` are the champions our series plan will play: those are not tagged as ban candidates."""
    ours = ours or set()
    d = dossier(records, opp_team, last_n=last_n, side=side)
    m = macro(records, opp_team, last_n=last_n, side=side)
    f = fearless_profile(records, opp_team)
    n = d["games"]
    out = []

    clock = lambda t: f"{t // 60}:{t % 60:02d}"
    def add(kind, text, n_, head, tag):
        out.append({"kind": kind, "text": text, "n": n_, "head": head, "tag": tag})

    if n == 0:
        return out
    for row in d["picks"][:3]:
        if row["count"] >= 4:
            add("draft", f"Picks {row['champion']} in {row['count']}/{n} games ({row['rate']['p']:.0%}, 95% CI "
                f"{row['rate']['lo']:.0%}-{row['rate']['hi']:.0%}); wins {row['win']['k']}/{row['win']['n']}. "
                + ("It is in our plan: play it early or ban it, not both." if row["champion"] in ours and row["win"]["p"] >= 0.5 else
                   "Ban candidate, unless we plan to play it ourselves." if row["win"]["p"] >= 0.5 else
                   "Heavy use but poor results: leaving it open may be fine."), n,
                f"{row['champion']}: {row['count']}/{n} picks, won {row['win']['k']}/{row['win']['n']}",
                ("in our plan" if row["champion"] in ours else "ban") if row["win"]["p"] >= 0.5 else "leave open")
    for row in d["bans_against"][:2]:
        if row["count"] >= 4:
            add("draft", f"Opponents ban {row['champion']} against them in {row['count']} of {d['ban_games']} games with a full ban log: "
                f"a champion this team is respected for.", d["ban_games"],
                f"{row['champion']}: banned against them in {row['count']}/{d['ban_games']}", "respected")
    for key, label in (("first_dragon", "dragon"), ("first_herald", "Herald"),
                       ("first_grub", "Void Grubs"), ("first_tower", "tower")):
        r = m[key]
        if r["n"] >= 8 and (r["p"] >= 0.62 or r["p"] <= 0.38):
            t = f", median at {m[key]['median_time_s']/60:.1f} min" if m[key]["median_time_s"] else ""
            high = r["p"] >= 0.62
            sure = r["lo"] > 0.5 if high else r["hi"] < 0.5  # the 95% interval must clear an even split
            ci = f"95% CI {r['lo']:.0%}-{r['hi']:.0%}"
            add("macro", f"Takes first {label} in {r['k']}/{r['n']} games ({r['p']:.0%}, {ci}){t}. "
                + ("" if sure else "Small sample: the interval still holds an even split, so treat this as a scouting lead, not a finding. ")
                + (f"Plan lane priority and vision for it by {clock(round(m[key]['median_time_s']) - 60)}." if high and m[key]["median_time_s"]
                   else "Contest early." if high else "Early priority may not be their strength: a chance to take it first."), r["n"],
                f"First {label}: {r['k']}/{r['n']} ({r['p']:.0%})", ("contest" if high else "weak spot") if sure else "lead")
    j = jungle(records, opp_team, last_n=last_n, side=side)
    seen = []
    for x in j["times"]:
        if x["readings"] >= 5:
            top = [z for z in x["zones"] if z["count"] == x["zones"][0]["count"]]  # a tie names every tied zone
            seen.append((x["t"], x["readings"], x["games"], _zone_text(top), top[0]["count"], len(top) > 1))
    if seen:
        parts = ", ".join(f"{z} at {clock(t)} ({c} of {k}{' each' if tie else ''}, from {g} games)" for t, k, g, z, c, tie in seen)
        add("macro", f"Their jungler is most often on: {parts}. Counts are games with a position reading near that time; "
            "positions are logged when a player acts, so each reading is a sample, not a full path.",
            max(x[1] for x in seen), "Early jungler: " + ", ".join(f"{clock(t)} {z}" for t, _, _, z, _, _ in seen), "jungle")
    for obj, label in (("dragon", "dragon"), ("grub", "Void Grubs"), ("herald", "Herald")):
        fo = j["first_objective"][obj]
        if fo["readings"] >= 5:
            add("macro", f"In {fo['games']} games their first big objective was the {label} (median {clock(round(fo['median_time_s']))}). "
                f"In those games their jungler is near the pit 60 to 90 seconds before it in {fo['near_pit']} of {fo['readings']} games with a reading. "
                "That is where he was then, not where he was heading.",
                fo["readings"], f"Before first {label}: jungler near the pit {fo['near_pit']}/{fo['readings']}", "jungle")
    m1, m3 = f["game1_of_game3_series"], f["game3_of_game3_series"]
    if m3["n"] >= 5:
        add("fearless", f"In the {m3['n']} series that reached game 3 (both games recorded), they won game 3 in {m3['k']} and "
            f"game 1 in {m1['k']}. Series that ended earlier are left out, so this says little about whether they "
            "get worse later in a series.",
            m3["n"], f"Same {m3['n']} series: game 3 won {m3['k']}, game 1 won {m1['k']}", "compare")
    return out
