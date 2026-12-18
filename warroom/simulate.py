"""Series simulator: play the rest of a Fearless best-of-N many times, with the opponent drafting from its habits.

The series plan ranks our champions; this asks what happens to them. Each simulated game both teams ban from
their own ban history, the opponent picks one champion per role from its pick history (smoothed toward the
league), and we pick from the plan's five champions per role. Fearless locks carry over. Game results are not
simulated: every number is "if the series reaches that game", which needs no win model.
"""
from __future__ import annotations

import random
from collections import Counter

from .recommend import plan_series, role_counts
from .scout import ROLES, team_games
from .stats import shrink

PRIOR_GAMES = 8  # league role rates count as this many of the opponent's games: they still pick off-history champions
PICK_ORDER = "brrbbrrbbr"  # standard pick order, b = side with first selection
TRIES = 60  # rejection-sampling attempts before falling back to an exact draw from what is left


def _sampler(weights: dict[str, float]):
    pop = list(weights)
    cum, t = [], 0.0
    for c in pop:
        t += weights[c]
        cum.append(t)
    return pop, cum


def _draw(rng, sampler, gone):
    """One weighted draw that skips unavailable champions: rejection first, exact fallback when most mass is gone."""
    pop, cum = sampler
    if not pop:
        return None
    for _ in range(TRIES):
        c = rng.choices(pop, cum_weights=cum)[0]
        if c not in gone:
            return c
    left = [(c, cum[i] - (cum[i - 1] if i else 0.0)) for i, c in enumerate(pop) if c not in gone]
    return rng.choices([c for c, _ in left], [w for _, w in left])[0] if left else None


def _ban_sampler(records, team, last_n):
    """Ban weights from the team's games with a complete ban log (a cut-off log cannot say what they did not ban)."""
    full = [(r, s) for r, s in team_games(records, team, last_n=last_n) if sum(d["action"] == "ban" for d in r["draft"]) >= 10]
    return _sampler(Counter(d["champion"] for r, s in full for d in r["draft"]
                            if d["action"] == "ban" and d["side"] == s and d["champion"])), len(full)


def simulate_series(records, model, my_team, opp_team, locked: set[str] | None = None, last_n: int = 40,
                    best_of: int = 5, played: int | None = None, n_sims: int = 2000, seed: int = 0) -> dict:
    locked = set(locked or ())
    if played is None:
        played = len(locked) // 10
    rng = random.Random(seed)
    plan = plan_series(records, model, my_team, opp_team, locked, last_n, played=played, best_of=best_of)
    opp_games = team_games(records, opp_team, last_n=last_n)
    opp_n = len(opp_games)
    # opponent pick weights per role: its own (champion, role) counts shrunk toward the league's role rates
    league = role_counts(records)
    role_tot = Counter()
    for c, k in league.items():
        for r, v in k.items():
            role_tot[r] += v
    own = Counter((pl["champion"], pl["role"]) for r, s in opp_games for pl in r["players"][s])
    opp_pick = {role: _sampler({c: shrink(own[(c, role)], opp_n, league[c][role] / role_tot[role], PRIOR_GAMES)
                                for c in league if league[c][role] and c not in locked}) for role in ROLES}
    opp_ban, opp_ban_n = _ban_sampler(records, opp_team, last_n)
    my_ban, _ = _ban_sampler(records, my_team, last_n)
    # our five plan champions per role, in two spending orders
    options = {role: plan["roles"][role]["options"] for role in ROLES}
    orders = {"plan": {role: [o["champion"] for o in sorted(v, key=lambda o: (o["window"] == "hold", -o["score"]))]
                       for role, v in options.items()},
              "best_first": {role: [o["champion"] for o in sorted(v, key=lambda o: -o["score"])] for role, v in options.items()}}
    games = list(range(played + 1, best_of + 1))
    out = {}
    for name, order in orders.items():
        off = {role: Counter() for role in ROLES}  # game -> sims where that role had none of its five left
        taken = Counter()  # our plan champion picked by the opponent before we played it
        for _ in range(n_sims):
            series_locked = set(locked)
            for g in games:
                gone = set(series_locked)
                for _ in range(5):  # each side bans five; a banned champion stays open for later games
                    for smp in (opp_ban, my_ban):
                        c = _draw(rng, smp, gone)
                        if c:
                            gone.add(c)
                ours_first = rng.random() < 0.5
                opp_roles, my_roles = list(ROLES), list(ROLES)
                rng.shuffle(opp_roles), rng.shuffle(my_roles)
                picked = []
                for turn in PICK_ORDER:
                    if (turn == "b") == ours_first:
                        role = my_roles.pop()
                        c = next((x for x in order[role] if x not in gone), None)
                        if c is None:
                            off[role][g] += 1
                            continue  # an off-plan pick: we do not guess which champion it would be
                    else:
                        role = opp_roles.pop()
                        c = _draw(rng, opp_pick[role], gone)
                        if c is None:
                            continue
                        if any(c in order[r] for r in ROLES):
                            taken[c] += 1
                    gone.add(c)
                    picked.append(c)
                series_locked.update(picked)
        out[name] = {"by_role": {role: [{"game": g, "p_off_plan": off[role][g] / n_sims} for g in games] for role in ROLES},
                     "taken": [{"champion": c, "role": next(r for r in ROLES if c in order[r]), "p": k / n_sims}
                               for c, k in taken.most_common(6)]}
    last = games[-1] if games else best_of
    role, p = max(((r, out["plan"]["by_role"][r][-1]["p_off_plan"]) for r in ROLES), key=lambda x: x[1]) if games else ("top", 0.0)
    p_best = out["best_first"]["by_role"][role][-1]["p_off_plan"] if games else 0.0
    return {"my_team": my_team, "opp_team": opp_team, "n_sims": n_sims, "games": games, "best_of": best_of,
            "headline": {"role": role, "game": last, "p": p, "p_best_first": p_best},
            "plan": out["plan"], "best_first": out["best_first"],
            "inputs": {"opp_games": opp_n, "opp_ban_games": opp_ban_n, "locked": len(locked), "last_n": last_n,
                       "prior_games": PRIOR_GAMES, "seed": seed},
            "assumptions": [
                f"The opponent picks one champion per role from its last {opp_n} games, smoothed toward the league's picks for that role "
                f"(worth {PRIOR_GAMES} games), and bans from its {opp_ban_n} games with a full ban log. It follows its habits; it does not plan against our pool.",
                "We ban from our own ban history and pick from the five champions per role on the series plan: early and contested first, hold last "
                "(the comparison plays the best score first). When none of the five is open, that role goes off plan.",
                "Fearless locks every picked champion for the rest of the series; bans last one game. Who picks first is a coin flip each game.",
                "Game results are not simulated. Each number reads: if the series reaches that game.",
                f"{n_sims} simulated series, fixed seed {seed}, so the same inputs give the same numbers."]}
