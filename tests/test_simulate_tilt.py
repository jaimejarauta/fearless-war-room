from warroom import scout as S
from warroom.simulate import simulate_series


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
            ps = [x["p_off_plan"] for x in rows]
            assert all(0 <= p <= 1 for p in ps)
            assert ps[-1] >= ps[0]  # locks only grow through a series
    assert a["headline"]["p"] == max(v[-1]["p_off_plan"] for v in a["plan"]["by_role"].values())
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
