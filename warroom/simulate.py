"""Series simulator: play the rest of a Fearless best-of-N many times, with the opponent drafting from its habits.

The series plan names five champions per role. This asks what happens to them. Each simulated game follows the real
draft order (bans and picks interleaved, first selection a coin flip). The opponent bans and picks from its own
history (picks smoothed toward the league); we ban from our own history and pick from the five named champions per
role. When none of the five is open, we make a legal fallback pick from our own pool for that role and lock it, like a
real draft. Fearless locks carry over. Game results are not simulated: every number is "if the series reaches that game".

Fair comparison: every simulated series has a fixed opponent scenario (its own random stream per game and per
decision). Any two plans we compare play against exactly the same scenarios.
"""
from __future__ import annotations

import random
from collections import Counter

from .recommend import plan_series, role_counts
from .scout import ROLES, pool_for_team, team_games
from .stats import shrink

PRIOR_GAMES = 8  # league role rates count as this many of the opponent's games: they still pick off-history champions
# the real order: 'f' = side with first selection, 's' = the other side (bans 3+3, picks 6, bans 2+2, picks 4)
ORDER = [(a, w) for a, w in zip(["ban"] * 6 + ["pick"] * 6 + ["ban"] * 4 + ["pick"] * 4, "fsfsfs" + "fssffs" + "sfsf" + "sffs")]
TRIES = 60  # draws from a stream before falling back to an exact draw from what is left
GENERIC_N = 30  # league-popular champions per role kept as a last-resort fallback


N_SIMS = 2000   # one count for the series simulation and the save-one-pick view

def _sampler(weights: dict[str, float]):
    pop = list(weights)
    cum, t = [], 0.0
    for c in pop:
        t += weights[c]
        cum.append(t)
    return pop, cum


class _Stream:
    """A fixed sequence of weighted draws. The first champion in it that is still open is the choice, so two plans that
    see different open champions still read the same random numbers: the scenario does not depend on our plan."""
    def __init__(self, sampler, seed):
        self.pop, self.cum = sampler
        self.rng, self.seq = random.Random(seed), []

    def draw(self, gone):
        if not self.pop:
            return None
        for i in range(TRIES):
            if i == len(self.seq):
                self.seq.append(self.rng.choices(self.pop, cum_weights=self.cum)[0])
            if self.seq[i] not in gone:
                return self.seq[i]
        left = [(c, self.cum[i] - (self.cum[i - 1] if i else 0.0)) for i, c in enumerate(self.pop) if c not in gone]
        return self.rng.choices([c for c, _ in left], [w for _, w in left])[0] if left else None


class _Game:
    """One game's opponent scenario: who picks first, role orders, and a stream per decision kind."""
    def __init__(self, ctx, seed):
        rng = random.Random(seed + "/game")
        self.ours_first = rng.random() < 0.5
        self.my_roles, self.opp_roles = list(ROLES), list(ROLES)
        rng.shuffle(self.my_roles), rng.shuffle(self.opp_roles)
        self.streams = {"opp_ban": _Stream(ctx["opp_ban"], seed + "/ob"), "my_ban": _Stream(ctx["my_ban"], seed + "/mb"),
                        **{("opp", r): _Stream(ctx["opp_pick"][r], f"{seed}/op{r}") for r in ROLES}}


def _ban_sampler(records, team, last_n, never=()):
    """Ban weights from the team's games with a complete ban log (a cut-off log cannot say what they did not ban)."""
    full = [(r, s) for r, s in team_games(records, team, last_n=last_n) if sum(d["action"] == "ban" for d in r["draft"]) >= 10]
    w = Counter(d["champion"] for r, s in full for d in r["draft"] if d["action"] == "ban" and d["side"] == s and d["champion"])
    return _sampler({c: v for c, v in w.items() if c not in never}), len(full)


def _context(records, model, my_team, opp_team, locked, last_n, best_of, played, players=None):
    locked = set(locked or ())
    if played is None:
        played = len(locked) // 10
    plan = plan_series(records, model, my_team, opp_team, locked, last_n, played=played, best_of=best_of, players=players)
    opp_games = team_games(records, opp_team, last_n=last_n)
    league = role_counts(records)
    role_tot = Counter()
    for k in league.values():
        for r, v in k.items():
            role_tot[r] += v
    own = Counter((pl["champion"], pl["role"]) for r, s in opp_games for pl in r["players"][s])
    options = {role: plan["roles"][role]["options"] for role in ROLES}
    named = {c["champion"] for v in options.values() for c in v}
    pool = pool_for_team(records, my_team, last_n=last_n, players=players)
    by_role_league = {role: [c for c, k in sorted(league.items(), key=lambda x: -x[1][role]) if k[role]][:GENERIC_N] for role in ROLES}
    opp_ban, opp_ban_n = _ban_sampler(records, opp_team, last_n)
    my_ban, _ = _ban_sampler(records, my_team, last_n, never=named)  # we do not ban our own plan champions
    return {"locked": locked, "plan": plan, "opp_n": len(opp_games), "opp_ban_n": opp_ban_n, "opp_ban": opp_ban, "my_ban": my_ban,
            "opp_pick": {role: _sampler({c: shrink(own[(c, role)], len(opp_games), league[c][role] / role_tot[role], PRIOR_GAMES)
                                         for c in league if league[c][role] and c not in locked}) for role in ROLES},
            "options": options, "named": named,
            # legal fallback for a role: our own pool for it (outside the five named), then league-popular champions
            "fallback": {role: [c for c, _ in pool[role] if c not in named] + [c for c in by_role_league[role] if c not in named]
                         for role in ROLES},
            "games": list(range(played + 1, best_of + 1)), "best_of": best_of, "played": played}


def _orders(ctx):
    opts = ctx["options"]
    return {"plan": {role: [o["champion"] for o in sorted(v, key=lambda o: (o["window"] == "hold", -o["score"]))] for role, v in opts.items()},
            "best_first": {role: [o["champion"] for o in sorted(v, key=lambda o: -o["score"])] for role, v in opts.items()}}


def _play(ctx, order, scen, tag, forced=None):
    """Play the remaining games once against the scenario `scen` (game -> _Game, filled on demand and shared by every plan).
    `forced` = (role, champion or "" for 'someone outside the five') for our pick in the first remaining game.
    Returns which roles needed a fallback each game, our named champions the opponent took, the named champions of the
    forced role still open at its last-game pick, and whether the forced pick was open when we made it."""
    locked = set(ctx["locked"])
    out = {"fallback": {}, "taken": set(), "open_last": None, "forced_ok": None}
    for g in ctx["games"]:
        sc = scen.setdefault(g, _Game(ctx, f"{tag}/{g}"))
        gone = set(locked)
        picked, ours = [], {"f": sc.ours_first, "s": not sc.ours_first}
        my_roles, opp_roles = list(sc.my_roles), list(sc.opp_roles)
        for action, who in ORDER:
            mine = ours[who]
            if action == "ban":
                c = sc.streams["my_ban" if mine else "opp_ban"].draw(gone)
                if c:
                    gone.add(c)
            elif mine:
                role = my_roles.pop()
                force = forced if forced and g == ctx["games"][0] and forced[0] == role else None
                open_named = [x for x in order[role] if x not in gone]
                if forced and forced[0] == role and g == ctx["games"][-1]:
                    out["open_last"] = {x: x not in gone for x in order[role]}
                if force is not None and force[1]:
                    out["forced_ok"] = force[1] not in gone
                    c = force[1] if force[1] not in gone else (open_named[0] if open_named else None)
                elif force is not None:  # forced outside the five: spend the fallback now
                    c = None
                else:
                    c = open_named[0] if open_named else None
                if c is None:
                    out["fallback"][(role, g)] = True
                    c = next((x for x in ctx["fallback"][role] if x not in gone), None)
                    if c is None:
                        continue
                gone.add(c), picked.append(c)
            else:
                role = opp_roles.pop()
                c = sc.streams[("opp", role)].draw(gone)
                if c is None:
                    continue
                if c in ctx["named"]:
                    out["taken"].add(c)
                gone.add(c), picked.append(c)
        locked.update(picked)
    return out


def simulate_series(records, model, my_team, opp_team, locked: set[str] | None = None, last_n: int = 40,
                    best_of: int = 5, played: int | None = None, n_sims: int = N_SIMS, seed: int = 0, players: dict | None = None) -> dict:
    ctx = _context(records, model, my_team, opp_team, locked, last_n, best_of, played, players)
    orders, games = _orders(ctx), ctx["games"]
    off = {name: {role: Counter() for role in ROLES} for name in orders}
    taken = {name: Counter() for name in orders}
    paired = []  # per series: did the plan / best-first order leave the headline candidates short in the last game
    for i in range(n_sims):
        scen = {}  # the same opponent scenario for both orders
        res = {name: _play(ctx, order, scen, f"{seed}/{i}") for name, order in orders.items()}
        for name, r in res.items():
            for (role, g) in r["fallback"]:
                off[name][role][g] += 1
            taken[name].update(r["taken"])
        paired.append({name: {role: (role, games[-1]) in r["fallback"] for role in ROLES} for name, r in res.items()} if games else {})
    out = {name: {"by_role": {role: [{"game": g, "p_fallback": off[name][role][g] / n_sims} for g in games] for role in ROLES},
                  "taken": [{"champion": c, "role": next(r for r in ROLES if c in orders[name][r]), "p": k / n_sims}
                            for c, k in taken[name].most_common(6)]} for name in orders}
    last = games[-1] if games else best_of
    role, p = max(((r, out["plan"]["by_role"][r][-1]["p_fallback"]) for r in ROLES), key=lambda x: x[1]) if games else ("top", 0.0)
    p_best = out["best_first"]["by_role"][role][-1]["p_fallback"] if games else 0.0
    diffs = [int(x["plan"][role]) - int(x["best_first"][role]) for x in paired if x]
    mean = sum(diffs) / len(diffs) if diffs else 0.0
    se = (sum((d - mean) ** 2 for d in diffs) / max(1, len(diffs) - 1) / max(1, len(diffs))) ** 0.5 if diffs else 0.0
    return {"my_team": my_team, "opp_team": opp_team, "n_sims": n_sims, "games": games, "best_of": best_of,
            "headline": {"role": role, "game": last, "p": p, "p_best_first": p_best, "diff": mean, "diff_se": se},
            "plan": out["plan"], "best_first": out["best_first"],
            "inputs": {"opp_games": ctx["opp_n"], "opp_ban_games": ctx["opp_ban_n"], "locked": len(ctx["locked"]), "last_n": last_n,
                       "prior_games": PRIOR_GAMES, "seed": seed},
            "assumptions": _assumptions(ctx, n_sims, seed)}


def _assumptions(ctx, n_sims, seed):
    return [
        f"Each game follows the real draft order, with first selection a coin flip. The opponent picks one champion per role from its last "
        f"{ctx['opp_n']} games, smoothed toward the league's picks for that role (worth {PRIOR_GAMES} games), and bans from its "
        f"{ctx['opp_ban_n']} games with a full ban log. It follows its habits; it does not plan against our pool.",
        "We pick from the five champions named for each role on the series plan: early and contested first, hold last (the comparison plays the "
        "best score first). We ban from our own history, never our named champions. When none of the five is open, the role takes a fallback: "
        "the next champion from our own pool for that role (then a popular league pick), locked like any other pick.",
        "Fearless locks every picked champion for the rest of the series; bans last one game.",
        "Game results are not simulated. Each number reads: if the series reaches that game.",
        "Plans are compared on identical opponent scenarios: same first selection, same bans and picks each time a champion is open.",
        f"{n_sims} simulated series, fixed seed {seed}, so the same inputs give the same numbers."]


def save_one_pick(records, model, my_team, opp_team, role: str = "jng", locked: set[str] | None = None, last_n: int = 40,
                  best_of: int = 5, played: int | None = None, n_sims: int = N_SIMS, seed: int = 0, players: dict | None = None) -> dict:
    """Which of the five named champions for `role` is still open in the last game, depending on which one we spend in the
    next game. One variant per named champion, plus 'someone outside the five'. All variants face the same scenarios."""
    if role not in ROLES:
        raise ValueError(f"unknown role {role!r}")
    ctx = _context(records, model, my_team, opp_team, locked, last_n, best_of, played, players)
    if len(ctx["games"]) < 2:
        raise ValueError("needs at least two games left: there is nothing to save for")
    order = _orders(ctx)["plan"]
    names = order[role]
    if not names:
        raise ValueError("no named champions for this role")
    variants = [(c, (role, c)) for c in names] + [(None, (role, ""))]
    acc = {v: {"fallback": 0, "ok": 0, "open": Counter()} for v, _ in variants}
    for i in range(n_sims):
        scen = {}
        for v, forced in variants:
            r = _play(ctx, order, scen, f"{seed}/s{i}", forced)
            a = acc[v]
            a["fallback"] += (role, ctx["games"][-1]) in r["fallback"]
            a["ok"] += bool(r["forced_ok"]) if v else 0
            a["open"].update(c for c, o in (r["open_last"] or {}).items() if o)
    first, last = ctx["games"][0], ctx["games"][-1]
    out = [{"spend": v, "p_open_when_picked": acc[v]["ok"] / n_sims if v else None, "p_none_left": acc[v]["fallback"] / n_sims,
            "last_game_open": {c: acc[v]["open"][c] / n_sims for c in names}} for v, _ in variants]
    base = next(x for x in out if x["spend"] is None)
    for x in out:
        x["extra_none_left"] = x["p_none_left"] - base["p_none_left"]
    return {"role": role, "first_game": first, "last_game": last, "options": names, "plan_first": names[0], "n_sims": n_sims,
            "variants": out, "inputs": {"opp_games": ctx["opp_n"], "locked": len(ctx["locked"]), "last_n": last_n, "seed": seed},
            "assumptions": _assumptions(ctx, n_sims, seed)[:4] + [
                f"Only our {role} pick in game {first} changes between the rows. Every other pick, and every opponent ban and pick, "
                f"follows the same scenario in each row. Games {first + 1} to {last - 1} follow the plan: early and contested first, hold last. "
                "If the champion you spend is banned or taken by the opponent before our turn, the row falls back to the plan's next champion."]}
