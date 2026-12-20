"""Application core + tiny stdlib HTTP server (no web framework, no network calls)."""
from __future__ import annotations

import json
from collections import Counter
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import model as M
from . import recommend as R
from . import scout as S
from .simulate import N_SIMS, save_one_pick, simulate_series
from .fearless import FearlessSeries, picks_of, series_starts

WEB = Path(__file__).resolve().parent.parent / "web"

# Standard pro draft order: 3 bans each, 3 picks, 2 bans each, 2 picks. b = blue, r = red.
DRAFT_ORDER = ([("ban", s) for s in "brbrbr"] + [("pick", s) for s in "brrbbr"]
               + [("ban", s) for s in "rbrb"] + [("pick", s) for s in "rbbr"])
SIDE = {"b": "blue", "r": "red"}
FLIP = {"b": "r", "r": "b"}


def draft_order(first: str = "blue") -> list[tuple[str, str]]:
    """Draft sequence as (action, 'b'|'r'). `first` is the side with first selection (acts first),
    independent of map side: in 2026 either team may hold first selection."""
    if first not in ("blue", "red"):
        raise ValueError("first_selection must be 'blue' or 'red'")
    return DRAFT_ORDER if first == "blue" else [(a, FLIP[s]) for a, s in DRAFT_ORDER]


class Core:
    def __init__(self, records: list[dict], source: str = "GRID"):
        if not records:
            raise ValueError("no game records: run `warroom build` first")
        self.records, self.source = records, source
        self.model = M.DraftModel.fit(records)
        self._backtest = None
        self._lock = threading.Lock()
        self._views: dict[str, tuple] = {}

    def _view(self, as_of: str | None = None):
        """(records, model) as they stood before `as_of`: a replay of a played game must not see that game or anything later."""
        if not as_of:
            return self.records, self.model
        if not isinstance(as_of, str):
            raise ValueError("as_of must be a date string")
        with self._lock:
            if as_of not in self._views:
                recs = [r for r in self.records if r["date"] < as_of]
                if len(recs) < 10:
                    raise ValueError("too few games before that date to replay it")
                self._views[as_of] = (recs, M.DraftModel.fit(recs))
            return self._views[as_of]

    # ----- queries -----
    def meta(self) -> dict:
        names = S.team_ids(self.records)
        counts: dict[str, int] = {}
        for r in self.records:
            for s in ("blue", "red"):
                counts[r[s]["team_id"]] = counts.get(r[s]["team_id"], 0) + 1
        teams = sorted(({"id": t, "name": n, "games": counts[t], "elo": round(self.model.elo.get(t))}
                        for t, n in names.items()), key=lambda x: -x["games"])
        return {"source": self.source, "games": len(self.records), "teams": teams,
                "champions": sorted(set(self.model.cidx) | {d["champion"] for r in self.records for d in r["draft"] if d["champion"]}), "patches": sorted({r["patch"] for r in self.records}),
                "roles": R.champion_roles(self.records),
                "first_date": self.records[0]["date"][:10], "last_date": self.records[-1]["date"][:10],
                "draft_order": [{"action": a, "side": SIDE[s]} for a, s in DRAFT_ORDER], "max_games": 5}

    def scout(self, team: str, last_n: int | None, side: str | None, my_team: str | None) -> dict:
        tid = S.find_team(self.records, team)
        if not tid:
            raise KeyError(f"unknown team {team}")
        if side not in (None, "blue", "red"):
            raise ValueError("side must be blue or red")
        d = S.dossier(self.records, tid, last_n=last_n, side=side)
        me = S.find_team(self.records, my_team) if my_team else None
        ours = R.plan_champions(R.plan_series(self.records, self.model, me, tid, last_n=last_n or 40)) if me and me != tid else set()
        return {"team": {"id": tid, "name": self.model.names.get(tid, tid)}, "dossier": d, "side": side,
                "macro": S.macro(self.records, tid, last_n=last_n, side=side),
                "jungle_map": S.jungle_map(self.records, tid, last_n=last_n, side=side),
                "fearless": S.fearless_profile(self.records, tid),  # always both sides: series-level
                "tendencies": S.tendencies(self.records, tid, last_n=last_n),
                "tilt": S.tilt(self.records, tid),  # all history: one game per series step is too few for a window
                "insights": R.insights(self.records, tid, my_team, last_n, side=side, ours=ours)}

    def series_list(self) -> list[dict]:
        """Real Fearless series the board can open at game 3, 4 or 5, with the locks of the games before."""
        names = S.team_ids(self.records)
        out = [{**x, "blue_name": names[x["blue"]], "red_name": names[x["red"]]} for x in series_starts(self.records)]
        return out + self._synthetic_game5(names)

    def _synthetic_game5(self, names: dict) -> list[dict]:
        """Made-up Game 5 with 40 locked champions (the 40 most picked by the two busiest teams): shows fearless pool pressure."""
        games = Counter(r[s]["team_id"] for r in self.records for s in ("blue", "red"))
        c9 = S.find_team(self.records, "Cloud9")
        ids = ([c9] if c9 else []) + [t for t, _ in games.most_common() if t != c9]
        if len(ids) < 2:
            return []
        a, b = ids[:2]
        use = Counter(c for r in self.records if {r["blue"]["team_id"], r["red"]["team_id"]} & {a, b} for c in picks_of(r))
        return [{"series_id": "synthetic-game5", "game": 5, "best_of": 5, "blue": a, "red": b, "blue_name": names[a],
                 "red_name": names[b], "locked": [c for c, _ in use.most_common(40)], "first_selection": "blue",
                 "date": "synthetic", "event": "made-up scenario, not a played series", "synthetic": True}]

    def series_plan(self, body: dict) -> dict:
        recs, mdl = self._view(body.get("as_of"))
        me, opp = S.find_team(self.records, body["my_team"]), S.find_team(self.records, body["opp_team"])
        if not me or not opp or me == opp:
            raise KeyError("pick two different known teams")
        return R.plan_series(recs, mdl, me, opp, set(body.get("locked", [])), body.get("last_n", 40),
                            played=body.get("played"), best_of=body.get("best_of", 5), players=body.get("players"))

    def simulate(self, body: dict) -> dict:
        """Monte Carlo of the rest of the series: how often each role runs out of its five plan champions."""
        recs, mdl = self._view(body.get("as_of"))
        me, opp = S.find_team(self.records, body["my_team"]), S.find_team(self.records, body["opp_team"])
        if not me or not opp or me == opp:
            raise KeyError("pick two different known teams")
        n = int(body.get("n_sims", N_SIMS))
        if not 1 <= n <= 20000:
            raise ValueError("n_sims must be between 1 and 20000")
        return simulate_series(recs, mdl, me, opp, set(body.get("locked", [])), body.get("last_n", 40),
                               best_of=body.get("best_of", 5), played=body.get("played"), n_sims=n, players=body.get("players"))

    def save_pick(self, body: dict) -> dict:
        """'Save one pick': spend each named champion of one role in the next game and see what is left for the last game."""
        recs, mdl = self._view(body.get("as_of"))
        me, opp = S.find_team(self.records, body["my_team"]), S.find_team(self.records, body["opp_team"])
        if not me or not opp or me == opp:
            raise KeyError("pick two different known teams")
        n = int(body.get("n_sims", N_SIMS))
        if not 1 <= n <= 20000:
            raise ValueError("n_sims must be between 1 and 20000")
        return save_one_pick(recs, mdl, me, opp, body.get("role", "jng"), set(body.get("locked", [])), body.get("last_n", 40),
                             best_of=body.get("best_of", 5), played=body.get("played"), n_sims=n, players=body.get("players"))

    def backtest(self) -> dict:
        with self._lock:
            if self._backtest is None:
                self._backtest = M.backtest(self.records)
            return self._backtest

    def validate_draft(self, body: dict) -> tuple[list[dict], set[str], str, str]:
        """Reject illegal drafts (wrong turn, duplicates, locked/unknown champions) with ValueError."""
        if not isinstance(body, dict):
            raise ValueError("body must be a JSON object")
        my_side = body.get("my_side", "blue")
        if my_side not in ("blue", "red"):
            raise ValueError("my_side must be blue or red")
        first = body.get("first_selection", "blue")
        order = draft_order(first)
        steps, locked = body.get("draft", []), body.get("locked", [])
        if not isinstance(steps, list) or not isinstance(locked, list):
            raise ValueError("draft and locked must be lists")
        if len(steps) > len(order):
            raise ValueError("draft has more than 20 steps")
        known = set(self.model.cidx) | {d["champion"] for r in self.records for d in r["draft"] if d["champion"]}
        seen: set[str] = set()
        for i, st in enumerate(steps):
            if not isinstance(st, dict):
                raise ValueError("bad draft step")
            action, side = order[i][0], SIDE[order[i][1]]
            if st.get("action") != action or st.get("side") != side:
                raise ValueError(f"step {i + 1} must be a {side} {action}")
            c = st.get("champion")
            if c is None and action == "ban":  # an explicit "no ban" step
                continue
            if c not in known:
                raise ValueError(f"unknown champion {c!r}")
            if c in seen:
                raise ValueError(f"{c} is already used in this draft")
            if action == "pick" and c in locked:
                raise ValueError(f"{c} is locked by Fearless Draft")
            if st.get("role") is not None and st["role"] not in S.ROLES:
                raise ValueError(f"unknown role {st['role']!r}")
            seen.add(c)
        return steps, set(locked), my_side, first

    def draft(self, body: dict) -> dict:
        """Score the draft so far and recommend the next action."""
        steps, locked, my_side, first = self.validate_draft(body)
        recs, mdl = self._view(body.get("as_of"))
        order = draft_order(first)
        blue = S.find_team(self.records, body["blue_team"]) if body.get("blue_team") else None  # id or name, as everywhere else
        red = S.find_team(self.records, body["red_team"]) if body.get("red_team") else None
        picks = {"blue": [s["champion"] for s in steps if s["action"] == "pick" and s["side"] == "blue"],
                 "red": [s["champion"] for s in steps if s["action"] == "pick" and s["side"] == "red"]}
        used = {s["champion"] for s in steps if s["champion"]} | locked
        pred = mdl.predict(blue, red, picks["blue"], picks["red"])
        step = len(steps)
        nxt = {"done": True}
        recs_out, reserve_note = [], None
        # our picked champions' roles: the user's own correction wins, then this team's history of the champion
        mine = [s for s in steps if s["action"] == "pick" and s["side"] == my_side]
        my_id = S.find_team(self.records, (blue if my_side == "blue" else red) or "")
        # two picks set to one role: the one edited last wins (role_seq from the UI, else the later slot)
        edits = sorted((s for s in mine if s.get("role")), key=lambda s: s.get("role_seq", steps.index(s)))
        by_role = {s["role"]: s["champion"] for s in edits}
        fixed = {c: r for r, c in by_role.items()}
        displaced = [s["champion"] for s in edits if s["champion"] not in fixed]
        note = "Two picks were set to the same role. The one you changed last kept it; the other was placed again." if displaced else None
        pick_roles = R.assign_picked([s["champion"] for s in mine], R.role_counts(recs, my_id), fixed)
        if step < len(order):
            action, sd = order[step]
            side = SIDE[sd]
            nxt = {"done": False, "action": action, "side": side, "step": step}
            my_team = blue if my_side == "blue" else red
            opp_team = red if my_side == "blue" else blue
            if my_team and opp_team and my_team != opp_team:  # the same team on both sides: no matchup to advise on
                if action == "ban" and side == my_side:
                    plan = self.series_plan({"my_team": my_team, "opp_team": opp_team, "locked": sorted(locked), "as_of": body.get("as_of")})
                    # keep only the plan champions for roles we have not filled yet
                    theirs = [x["champion"] for x in steps if x["action"] == "pick" and x["side"] != my_side]
                    their_roles = R.assign_picked(theirs, R.role_counts(recs, opp_team))
                    recs_out = R.recommend_bans(recs, mdl, my_team, opp_team,
                                            used | R.plan_champions(plan, [r for r in S.ROLES if r not in pick_roles.values()]),
                                            open_roles={r for r in S.ROLES if r not in their_roles.values()})
                elif action == "pick" and side == my_side:
                    # the series plan holds some champions for later games: do not spend them now unless nothing else is left
                    plan = self.series_plan({"my_team": my_team, "opp_team": opp_team, "locked": sorted(locked),
                                             "played": len(locked) // 10, "best_of": body.get("best_of", 5), "as_of": body.get("as_of")})
                    # in the last game nothing is saved for later (the plan labels reserves "play now")
                    held = {o["champion"] for v in plan["roles"].values() for o in v["options"] if o["window"] == "hold"} \
                        if plan["advice"]["keep"] else set()
                    open_r = {r for r in S.ROLES if r not in pick_roles.values()}
                    recs_out = R.recommend_picks(recs, mdl, my_team, used | held, open_roles=open_r)
                    if not recs_out and held:
                        recs_out = R.recommend_picks(recs, mdl, my_team, used, open_roles=open_r)
                        if recs_out:
                            reserve_note = ("Only champions the series plan keeps for later games are left in this role, "
                                        "so the advice spends one now. That gives up a reserve for the last games.")
        return {"prediction": pred, "next": nxt, "recommendations": recs_out, "locked": sorted(locked), "pick_roles": pick_roles,
                "first_selection": first, "note": " ".join(n for n in (note, reserve_note) if n) or ("Pick two different teams to get advice." if blue and blue == red else None),
                "displaced": displaced}

    def pool_health(self, body: dict) -> dict:
        tid = S.find_team(self.records, body["team"])
        if tid is None:
            raise KeyError("unknown team")
        series = FearlessSeries(best_of=5)
        locked = body.get("locked", [])
        series.history = [{"blue": locked, "red": [], "winner": None}] if locked else []
        pool = S.pool_for_team(self._view(body.get("as_of"))[0], tid, last_n=body.get("last_n", 40))
        return {"team": tid, "health": series.pool_health(pool)}


def make_handler(core: Core):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet
            pass

        def _json(self, obj, code=200):
            data = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            u = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            try:
                if u.path == "/api/meta":
                    return self._json(core.meta())
                if u.path == "/api/scout":
                    ln = int(q["last_n"]) if q.get("last_n") else None
                    return self._json(core.scout(q["team"], ln, q.get("side") or None, q.get("my_team")))
                if u.path == "/api/series":
                    return self._json(core.series_list())
                if u.path == "/api/backtest":
                    return self._json(core.backtest())
                if u.path in ("/", "/index.html"):
                    data = (WEB / "index.html").read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                if u.path == "/favicon.ico":
                    self.send_response(204)
                    self.end_headers()
                    return
                self._json({"error": "not found"}, 404)
            except (KeyError, ValueError, TypeError) as e:
                self._json({"error": str(e)}, 400)

        def do_POST(self):
            try:
                n = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(n) or b"{}")
                if self.path == "/api/draft":
                    return self._json(core.draft(body))
                if self.path == "/api/plan":
                    return self._json(core.series_plan(body))
                if self.path == "/api/simulate":
                    return self._json(core.simulate(body))
                if self.path == "/api/save_pick":
                    return self._json(core.save_pick(body))
                if self.path == "/api/pool":
                    return self._json(core.pool_health(body))
                self._json({"error": "not found"}, 404)
            except (KeyError, ValueError, TypeError) as e:  # JSONDecodeError is a ValueError
                self._json({"error": str(e)}, 400)

    return H


def serve(core: Core, host: str = "127.0.0.1", port: int = 8780):
    srv = ThreadingHTTPServer((host, port), make_handler(core))
    print(f"Fearless War Room on http://{host}:{port}  (source: {core.source}, games: {len(core.records)})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
