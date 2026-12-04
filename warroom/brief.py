"""One-page series brief in Markdown: what to ban, what to hold, what to expect. For the players' channel."""
from __future__ import annotations

ROLES = ("top", "jng", "mid", "bot", "sup")


def brief(core, my_team: str, opp_team: str, last_n: int = 40) -> str:
    s = core.scout(opp_team, last_n, None, my_team)
    plan = core.series_plan({"my_team": my_team, "opp_team": opp_team, "last_n": last_n})
    me, opp = core.model.names.get(plan["my_team"], my_team), s["team"]["name"]
    out = [f"# {me} vs {opp}: series brief", "",
           f"Last {s['macro']['games']} games of {opp}. Every line carries its sample size; "
           f"small samples are noise, not tendencies.", "", "## What they repeat"]
    out += [f"- {i['text']}" for i in s["insights"]] or ["- Not enough games for a stable tendency."]
    out += ["", "## Our champions by role", "",
            "| Role | Early (they contest it) | Hold for games 3 to 5 | Contested, expect it gone |", "|---|---|---|---|"]
    for role in ROLES:
        opts = plan["roles"][role]["options"]
        cell = lambda w: ", ".join(f"{o['champion']} ({o['my_win']}-{o['my_games'] - o['my_win']})"
                                   for o in opts if o["window"] == w) or "-"
        out.append(f"| {role} | {cell('early')} | {cell('hold')} | {cell('contested')} |")
    warn = [f"- {r}: {plan['roles'][r]['warning']}" for r in ROLES if plan["roles"][r]["warning"]]
    if warn:
        out += ["", "## Pool warnings", *warn]
    out += ["", "Brackets are our win-loss on the champion. Source: official GRID data, "
            "calls come from the opponent's pick rate, not from a simulation of their replies."]
    return "\n".join(out) + "\n"
