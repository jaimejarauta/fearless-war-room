from warroom import scout as S
from warroom import simulate as X
from warroom.simulate import save_one_pick, simulate_series


def _pair(core):
    t = core.meta()["teams"]
    return t[0]["id"], t[1]["id"]


def test_simulation_is_reproducible_and_bounded(records, core):
    me, opp = _pair(core)
    a = simulate_series(records, core.model, me, opp, n_sims=200)
    b = simulate_series(records, core.model, me, opp, n_sims=200)
    assert a == b  # fixed seed: the number in a brief or video does not move
    assert a["games"] == [1, 2, 3, 4, 5]
    for policy in ("plan", "best_first"):
        for rows in a[policy]["by_role"].values():
            ps = [x["p_fallback"] for x in rows]
            assert all(0 <= p <= 1 for p in ps)
            assert ps[-1] >= ps[0]  # locks only grow through a series
    assert a["headline"]["p"] == max(v[-1]["p_fallback"] for v in a["plan"]["by_role"].values())
    assert a["inputs"]["opp_games"] > 0 and len(a["assumptions"]) >= 4


def test_simulation_starts_from_the_board_locks(records, core):
    me, opp = _pair(core)
    plan = core.series_plan({"my_team": me, "opp_team": opp})
    first = [o["champion"] for v in plan["roles"].values() for o in v["options"]]
    out = simulate_series(records, core.model, me, opp, locked=set(first[:10]), played=2, n_sims=100)
    assert out["games"] == [3, 4, 5]
    assert not {x["champion"] for x in out["plan"]["taken"]} & set(first[:10])  # a locked champion cannot be taken again


def test_simulation_endpoint_validates(core):
    me, opp = _pair(core)
    assert core.simulate({"my_team": me, "opp_team": opp, "n_sims": 50})["n_sims"] == 50
    for bad in ({"my_team": me, "opp_team": me}, {"my_team": me, "opp_team": opp, "n_sims": 0}):
        try:
            core.simulate(bad)
        except (KeyError, ValueError):
            continue
        raise AssertionError(f"accepted {bad}")


def _game(sid, g, date, winner, fs="blue", picks=("A", "B", "C", "D", "E")):
    d = [{"action": "pick", "side": fs, "champion": "X" + sid + str(g)}]
    d += [{"action": "pick", "side": "blue", "champion": f"{c}{g}"} for c in picks]
    return {"series_id": sid, "game_in_series": g, "date": date, "winner_side": winner, "draft": d,
            "blue": {"team_id": "1"}, "red": {"team_id": "2"}}


def test_tilt_splits_on_the_previous_result_and_says_when_data_is_short():
    recs = [_game("s1", 1, "2026-01-01", "red"), _game("s1", 2, "2026-01-01", "blue"), _game("s1", 3, "2026-01-01", "blue")]
    t = S.tilt(recs, "1")
    assert t["after_loss"]["games"] == 1 and t["after_win"]["games"] == 1  # game 1 has no previous game
    assert not t["enough"] and {x["verdict"] for x in t["tells"]} == {"not enough data"}


def test_tilt_first_selection_is_compared_with_the_league():
    recs = []
    for i in range(12):  # team 1 loses game 1, then gives away first selection in game 2 every time
        recs += [_game(f"s{i}", 1, f"2026-01-{i + 1:02d}", "red"), _game(f"s{i}", 2, f"2026-01-{i + 1:02d}", "blue", fs="red"),
                 _game(f"s{i}", 3, f"2026-01-{i + 1:02d}", "red", fs="red")]
    fs = S.tilt(recs, "1")["tells"][0]
    assert fs["after_loss"]["k"] == 0 and fs["after_loss"]["n"] == 12
    assert fs["league_after_loss"] == 0.5  # team 2 lost game 2 and took first selection in game 3
    assert fs["verdict"] == "clear difference"


def test_scout_returns_tilt(core):
    t = core.meta()["teams"][0]["id"]
    assert {"after_loss", "after_win", "tells"} <= set(core.scout(t, 40, None, None)["tilt"])


def test_simulated_draft_follows_the_real_order_and_makes_legal_fallbacks(records, core):
    from warroom.app import DRAFT_ORDER
    assert [(a, "f" if s == "b" else "s") for a, s in DRAFT_ORDER] == X.ORDER  # same order as the draft board
    me, opp = _pair(core)
    ctx = X._context(records, core.model, me, opp, None, 40, 5, None)
    assert all(c not in ctx["named"] for v in ctx["fallback"].values() for c in v)  # a fallback is never one of the five
    order = X._orders(ctx)["plan"]
    gone_all = {c for v in order.values() for c in v}
    scen = {}
    out = X._play({**ctx, "locked": gone_all}, order, scen, "t/0")  # all five of every role locked: every role must fall back
    assert {r for r, g in out["fallback"]} == set(order) and len(out["fallback"]) == len(order) * len(ctx["games"])


def test_plans_are_compared_on_the_same_opponent_scenarios(records, core):
    me, opp = _pair(core)
    ctx = X._context(records, core.model, me, opp, None, 40, 5, None)
    plan = X._orders(ctx)["plan"]
    for i in range(20):
        scen = {}
        assert X._play(ctx, plan, scen, f"x/{i}") == X._play(ctx, plan, scen, f"x/{i}")  # one plan, one scenario, one result
    a = simulate_series(records, core.model, me, opp, n_sims=150)
    assert 0 <= a["headline"]["diff_se"] < 0.2 and "diff" in a["headline"]


def test_save_one_pick_compares_every_spend_on_the_same_scenarios(records, core):
    me, opp = _pair(core)
    out = save_one_pick(records, core.model, me, opp, "jng", n_sims=150)
    names = out["options"]
    assert [v["spend"] for v in out["variants"]] == names + [None]
    assert (out["first_game"], out["last_game"]) == (1, 5)
    for v in out["variants"]:
        assert set(v["last_game_open"]) == set(names) and all(0 <= p <= 1 for p in v["last_game_open"].values())
        assert 0 <= v["p_none_left"] <= 1
        if v["spend"]:
            assert v["last_game_open"][v["spend"]] == 0  # a champion spent in game 1 is locked for game 5
            assert 0 <= v["p_open_when_picked"] <= 1
    assert out == save_one_pick(records, core.model, me, opp, "jng", n_sims=150)
    for bad in ({"role": "xx"}, {"played": 4}):
        try:
            save_one_pick(records, core.model, me, opp, **{"role": "jng", **bad})
        except ValueError:
            continue
        raise AssertionError(f"accepted {bad}")


def test_save_pick_endpoint_and_replay_cutoff(core):
    me, opp = _pair(core)
    got = core.save_pick({"my_team": me, "opp_team": opp, "role": "top", "n_sims": 40})
    assert got["role"] == "top" and got["n_sims"] == 40
    late = sorted(r["date"] for r in core.records)[len(core.records) // 2]
    recs, mdl = core._view(late)
    assert recs and all(r["date"] < late for r in recs) and len(recs) < len(core.records)
    assert core._view(late)[1] is mdl and core._view(None)[0] is core.records
    assert core.save_pick({"my_team": me, "opp_team": opp, "n_sims": 20, "as_of": late})["n_sims"] == 20


def test_replay_only_sees_games_before_the_replayed_one(core):
    x = next(x for x in core.series_list() if not x.get("synthetic"))
    assert x["as_of"] and len(x["winners"]) == x["game"] - 1
    recs = core._view(x["as_of"])[0]
    assert recs and len(recs) < len(core.records) and all(r["date"] < x["as_of"] for r in recs)
    base = {"blue_team": x["blue"], "red_team": x["red"], "draft": [], "locked": x["locked"], "first_selection": x["first_selection"]}
    assert core.draft({**base, "as_of": x["as_of"]})["prediction"]  # the cutoff is accepted all the way through the board


def test_plan_uses_one_player_per_role_unless_told_otherwise(records, core):
    me, opp = _pair(core)
    plan = core.series_plan({"my_team": me, "opp_team": opp})
    d = S.dossier(records, me, last_n=40)
    for role, v in plan["roles"].items():
        assert v["player"] == (d["pools"][role][0]["player"] if d["pools"][role] else None)
        starter = {c["champion"] for c in d["pools"][role][0]["champions"]} if d["pools"][role] else set()
        assert {o["champion"] for o in v["options"]} <= starter
    other = next((p["player"] for p in d["pools"]["top"][1:]), None)
    if other:
        assert core.series_plan({"my_team": me, "opp_team": opp, "players": {"top": other}})["roles"]["top"]["player"] == other
    try:
        core.series_plan({"my_team": me, "opp_team": opp, "players": {"top": "Nobody"}})
    except ValueError:
        pass
    else:
        raise AssertionError("accepted an unknown player")


def test_late_game_table_counts_games_where_the_champion_was_still_open():
    def g(sid, n, picks_b, picks_r):
        d = [{"action": "pick", "side": "blue", "champion": c} for c in picks_b] + [{"action": "pick", "side": "red", "champion": c} for c in picks_r]
        return {"series_id": sid, "game_in_series": n, "date": "2026-02-0%d" % n, "winner_side": "blue", "draft": d,
                "blue": {"team_id": "1"}, "red": {"team_id": "2"}, "event": "L - X", "players": {}, "objectives": []}
    recs = [g("s", 1, ["A"], ["B"]), g("s", 2, ["C"], ["D"]), g("s", 3, ["E"], ["F"]), g("t", 1, ["E"], ["F"]), g("t", 2, ["A"], ["D"])]
    rows = {r["game"]: {x["champion"]: x for x in r["top_picks"]} for r in S.fearless_profile(recs, "1")["by_game"]}
    assert rows[1]["A"] == {"champion": "A", "count": 1, "open": 2}  # open in the first game of both series, picked in one
    assert rows[2]["A"]["open"] == 1  # series "s" locked A in game 1; only series "t" had it open in game 2
    assert all(x["count"] <= x["open"] for r in rows.values() for x in r.values())


def test_tilt_compares_with_the_same_league_and_the_2026_rules_period():
    recs = []
    for i in range(10):
        recs += [{**_game(f"s{i}", 1, f"2026-01-{i + 1:02d}", "red"), "event": "LEC - Spring 2026"},
                 {**_game(f"s{i}", 2, f"2026-01-{i + 1:02d}", "blue", fs="red"), "event": "LEC - Spring 2026"}]
    recs += [{**_game("old", 1, "2025-01-01", "red"), "event": "LCK - Old"}, {**_game("old", 2, "2025-01-01", "blue"), "event": "LCK - Old"}]
    t = S.tilt(recs, "1")
    assert t["leagues"] == ["LEC"] and t["since"] == "2026-01-01"
    assert t["tells"][0]["what"] == "picked first" and t["after_loss"]["games"] == 10  # the 2025 series is left out
