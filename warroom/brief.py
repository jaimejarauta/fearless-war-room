"""One-page series brief in Markdown: what to ban, what to hold, what to expect. For the players' channel."""
from __future__ import annotations

ROLES = ("top", "jng", "mid", "bot", "sup")
OBJ = (("first_herald", "Herald"), ("first_grub", "Void Grubs"), ("first_dragon", "dragon"), ("first_tower", "tower"))


def _source(core) -> str:
    return "synthetic demo data, not real matches" if "SYNTH" in core.source.upper() else "official GRID data"


from .recommend import plan_champions, recommend_bans


def _ban_split(core, plan, last_n: int = 40):
    """Ban candidates ranked the same way as on the draft board (the opponent's habits and our own record against
    each champion, over the same window). Our plan's champions are left out before ranking, so they never use up a
    slot; those that would have ranked are listed apart (never both ban and pick)."""
    ours = plan_champions(plan)
    ask = lambda skip: [b["champion"] for b in recommend_bans(core.records, core.model, plan["my_team"], plan["opp_team"],
                                                              skip, last_n=last_n)]
    return ask(ours), [c for c in ask(set()) if c in ours]


def _scout(core, my_team, opp_team, last_n):
    """Scout dossier and series plan for one matchup; the scout call gets the plan so its tags agree with the brief."""
    plan = core.series_plan({"my_team": my_team, "opp_team": opp_team, "last_n": last_n})
    return core.scout(opp_team, last_n, None, my_team), plan


def _macro_lines(s):
    """Objective and early-jungle findings, plus first-objective timing where no finding already covers it."""
    seen = [i["text"] for i in s["insights"] if i["kind"] == "macro"]
    out = [f"- {t}" for t in seen]
    # the jungle paragraph mentions dragon, but answers another question: only a first-objective finding covers the line
    seen = [i["text"] for i in s["insights"] if i["kind"] == "macro" and i.get("tag") != "jungle"]
    for k, label in OBJ:
        m = s["macro"][k]
        if m["n"] and m["median_time_s"] and not any(label in t for t in seen):
            out.append(f"- First {label}: {m['k']}/{m['n']} games, median {m['median_time_s'] / 60:.1f} min.")
    return out


def brief(core, my_team: str, opp_team: str, last_n: int = 40) -> str:
    s, plan = _scout(core, my_team, opp_team, last_n)
    me, opp = core.model.names.get(plan["my_team"], my_team), s["team"]["name"]
    out = [f"# {me} vs {opp}: series brief", "",
           f"Last {s['macro']['games']} games of {opp}. Most lines say how many games they rest on; "
           f"few games mean little.", "", "## What they repeat"]
    # objective and jungle findings have their own section below
    out += [f"- {i['text']}" for i in s["insights"] if i["kind"] != "macro"] or ["- Not enough games for a stable tendency."]
    bans, keep = _ban_split(core, plan, last_n)
    out += ["", "## Suggested bans (only if they fit our plan)"]
    out += [f"- Consider banning {', '.join(bans[:3])}: they pick them often, they do well with them or we do badly against them, and we do not plan to play them."
            if bans else "- No champion stands out enough to ban on evidence."]
    if keep:
        out += [f"- {', '.join(keep)}: in our plan too. Play {'it' if len(keep) == 1 else 'them'} early or ban {'it' if len(keep) == 1 else 'them'}, not both."]
    out += ["", "## Objectives and early game", *_macro_lines(s)]
    adv = plan["advice"]
    out += ["", "## Our champions by role", "",
            f"| Role | Early (they contest it) | Hold ({adv['keep'] or 'no later game'}) | Contested, expect it gone |", "|---|---|---|---|"]
    for role in ROLES:
        opts = plan["roles"][role]["options"]
        cell = lambda w: ", ".join(f"{o['champion']} ({o['my_win']}-{o['my_games'] - o['my_win']})"
                                   for o in opts if o["window"] == w) or "-"
        out.append(f"| {role} | {cell('early')} | {cell('hold')} | {cell('contested')} |")
    warn = [f"- {r}: {plan['roles'][r]['warning']}" for r in ROLES if plan["roles"][r]["warning"]]
    if warn:
        out += ["", "## Pool warnings", *warn]
    out += ["", f"Brackets are our win-loss on the champion. Source: {_source(core)}, "
            "calls come from how often the opponent picks or bans each champion, not from a simulation of their replies."]
    return "\n".join(out) + "\n"


CSS = """
body{margin:0;background:#fbfbfa;color:#1d2329;font:15px/1.5 "Avenir Next",system-ui,-apple-system,"Segoe UI",sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1020px;margin:0 auto;padding:32px 28px 40px}
h1{font:600 30px/1.15 "Avenir Next Condensed","Arial Narrow",system-ui,sans-serif;margin:0 0 6px;letter-spacing:.01em}
h2{font:600 18px/1.2 "Avenir Next Condensed","Arial Narrow",system-ui,sans-serif;margin:30px 0 4px}
.lead{font-size:17px;max-width:70ch;margin:8px 0 0}.mute{color:#5d6975;font-size:13px;max-width:78ch}
.pick{display:grid;grid-template-columns:110px 1fr 150px;gap:12px;align-items:center;padding:5px 0;border-bottom:1px solid #e6e8ea}
.bar{position:relative;height:14px;background:#eef0f1}.bar i{position:absolute;left:0;top:0;bottom:0;background:#3a4a5a}
.bar b{position:absolute;top:6px;height:2px;background:#d9a441;outline:1px solid #fbfbfa}
.row{display:grid;grid-template-columns:44px repeat(5,1fr);gap:8px;margin:6px 0}
.role{font:600 14px "Avenir Next Condensed",system-ui,sans-serif;padding-top:8px;color:#5d6975}
.cell{border:2px solid;padding:6px 8px;min-height:74px}.cell strong{display:block;font-size:15px}
.early{border-color:#b4560c;background:#fff4ea}.hold{border-color:#1f6a86;border-style:dashed;background:#eef6f9}
.contested{border-color:#6c7680;border-style:dotted;background:repeating-linear-gradient(135deg,#f1f2f3,#f1f2f3 5px,#e6e8ea 5px,#e6e8ea 10px)}
.tag{font-size:12px;color:#3d4852}.pips{display:flex;gap:2px;margin:4px 0 2px}.pips i{width:9px;height:9px;border:1.5px solid #1d2329;box-sizing:border-box}.pips i.w{background:#1d2329}
.key{display:flex;gap:18px;flex-wrap:wrap;margin:10px 0 4px;font-size:13px}.key span{display:flex;align-items:center;gap:6px}.key s{display:inline-block;width:26px;height:14px;border:2px solid;text-decoration:none}
@media(max-width:760px){.row{grid-template-columns:1fr}.pick{grid-template-columns:90px 1fr}}
@media print{body{background:#fff;font-size:12px}main{padding:0;max-width:none}.row{grid-template-columns:44px repeat(5,1fr)!important;gap:4px;margin:3px 0;break-inside:avoid}
.pick{grid-template-columns:110px 1fr 150px!important}.cell{min-height:0;padding:3px 5px;break-inside:avoid}h2{margin-top:14px;break-after:avoid}}
"""


def _picked(picks, bans, n, ban_games=None):
    s = lambda k, w: f"{k} {w}" if k == 1 else f"{k} {w}s"
    if ban_games is None or ban_games == n:
        return f"{s(picks, 'pick')}, {s(bans, 'ban')} in {n}"
    return f"{s(picks, 'pick')} in {n}, {s(bans, 'ban')} in {ban_games} logged games"


def brief_html(core, my_team: str, opp_team: str, last_n: int = 40) -> str:
    from html import escape as e
    s, plan = _scout(core, my_team, opp_team, last_n)
    me, opp = core.model.names.get(plan["my_team"], my_team), s["team"]["name"]
    opts = {r: plan["roles"][r]["options"] for r in ROLES}
    # best-scoring few per call, so the headline stays a sentence
    named = lambda w, k: ", ".join(o["champion"] for o in sorted((o for r in ROLES for o in opts[r] if o["window"] == w),
                                                                key=lambda o: -o["score"])[:k])
    picks = s["dossier"]["picks"][:8]
    scale = max([p["rate"]["hi"] for p in picks] + [.1])
    pct = lambda v: f"{100 * v / scale:.1f}%"
    strip = "".join(
        f'<div class="pick"><strong>{e(p["champion"])}</strong>'
        f'<div class="bar" title="95% interval {p["rate"]["lo"]:.0%} to {p["rate"]["hi"]:.0%}"><i style="width:{pct(p["rate"]["p"])}"></i>'
        f'<b style="left:{pct(p["rate"]["lo"])};width:calc({pct(p["rate"]["hi"])} - {pct(p["rate"]["lo"])})"></b></div>'
        f'<span>{p["count"]} of {p["rate"]["n"]} games, won {p["win"]["k"]}</span></div>' for p in picks)
    rows = ""
    for r in ROLES:
        cells = ""
        for o in opts[r][:5]:
            shown = min(o["my_games"], 10)
            lose = o["my_games"] - o["my_win"]
            # past ten games show the win/loss split in the same proportion, and say so
            wn = o["my_win"] if shown == o["my_games"] else round(shown * o["my_win"] / o["my_games"])
            pips = "".join(f'<i class="{"w" if n < wn else ""}"></i>' for n in range(shown))
            cap = f"{o['my_win']}-{lose}, {shown} shown" if shown < o["my_games"] else f"{o['my_win']}-{lose}"
            cells += (f'<div class="cell {o["window"]}"><strong>{e(o["champion"])}</strong>'
                      f'<div class="pips" title="our wins filled, losses empty">{pips}</div><span class="tag">{cap}</span><br>'
                      f'<span class="tag">{plan["advice"]["label"][o["window"]]}: {_picked(o["opp_picks"], o["opp_bans"], o["opp_games"], o["opp_ban_games"])}</span></div>')
        rows += f'<div class="row"><div class="role">{r.upper()}</div>{cells}</div>'
    bans, keep = _ban_split(core, plan, last_n)
    ask = (f"If it fits our plan, consider banning {', '.join(bans[:3])}." if bans
           else "No champion stands out enough to ban on evidence.")
    if keep:
        ask += f" {', '.join(keep)} {'is' if len(keep) == 1 else 'are'} in our plan too: play {'it' if len(keep) == 1 else 'them'} or ban {'it' if len(keep) == 1 else 'them'}, not both."
    adv = plan["advice"]
    keep_line = f" Keep {named('hold', 3)} {adv['keep']}." if adv["keep"] and named("hold", 3) else ""
    spend = f"Spend {named('early', 3)} {adv['spend']}, because they contest those." if named("early", 3) else "None of our options needs spending early."
    macro = "".join(f"<li>{e(l[2:])}</li>" for l in _macro_lines(s))
    warn = "".join(f"<li>{e(r)}: {e(plan['roles'][r]['warning'])}</li>" for r in ROLES if plan["roles"][r]["warning"])
    warn = f'<h2>Pool warnings</h2><ul class="mute">{warn}</ul>' if warn else ""
    key = ('<span><s class="early" style="background:#fff4ea"></s>play now: last game, nothing to save for</span>' if not adv["keep"] else
           '<span><s class="early" style="background:#fff4ea"></s>early: they pick or ban it often, use it first</span>\n'
           '<span><s class="hold" style="border-style:dashed"></s>hold: they rarely pick or ban it, keep it for later</span>')
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(me)} vs {e(opp)}: series brief</title><style>{CSS}</style><main>
<h1>{e(me)} vs {e(opp)}</h1>
<p class="lead">{e(ask)} {e(spend)}{e(keep_line)}</p>
<p class="mute">Based on the last {s["macro"]["games"]} games of {e(opp)} in the {e(_source(core))}. Few games mean little, so most lines show how many games they rest on.</p>
<h2>What {e(opp)} keeps picking</h2>
<p class="mute">Share of their games. The dark bar is the rate, the gold line is the 95% interval: a wide line means we have seen too few games. Bar lengths are scaled to the widest interval on this page, so compare bars within the page only.</p>{strip}
<h2>Objectives and early game</h2><ul class="mute">{macro}</ul>
<h2>Our champions, by role</h2>
<div class="key">{key}
<span><s style="border-style:dotted;border-color:#6c7680"></s>contested: they go for it often and our edge on it is below the role median</span></div>
<p class="mute">Each square is one of our games on the champion, filled if we won; past ten games the ten squares keep the same win share (the label gives the real record). In hard Fearless, a champion played once is gone for the series.</p>{rows}
{warn}<p class="mute">Calls come from how often the opponent picks or bans each champion, not from a simulation of their replies.</p></main></html>
"""
