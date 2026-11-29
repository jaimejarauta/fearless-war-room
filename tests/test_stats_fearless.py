import pytest

from warroom.fearless import FearlessSeries, detect_fearless, picks_of
from warroom.stats import shrink, wilson


def test_wilson_bounds():
    lo, hi = wilson(5, 10)
    assert 0.2 < lo < 0.5 < hi < 0.8
    assert wilson(0, 0) == (0.0, 1.0)


def test_shrink_pulls_to_prior():
    assert shrink(1, 1, 0.5, 8) == pytest.approx(0.5555, abs=1e-3)
    assert shrink(50, 100, 0.5, 8) == pytest.approx(0.5)


def _g(blue, red):
    return {"draft": [{"action": "pick", "side": "blue", "champion": c} for c in blue]
            + [{"action": "pick", "side": "red", "champion": c} for c in red]}


def test_detect_fearless():
    games = [_g("ab", "cd"), _g("ef", "gh"), _g("ij", "kl")]
    assert detect_fearless(games)
    assert not detect_fearless([_g("ab", "cd"), _g("ae", "gh"), _g("ij", "kl")])
    assert not detect_fearless(games[:2])  # too short to tell
    assert picks_of(games[0], "blue") == ["a", "b"]


def test_series_locks_and_pinch():
    s = FearlessSeries(best_of=3)
    s.record_game(["Ahri"], ["Azir"], "blue")
    assert not s.available("Ahri") and s.available("Jhin")
    h = s.pool_health({"mid": [("Ahri", 9), ("Azir", 5), ("Viktor", 3)]})
    assert h["mid"]["locked"] == ["Ahri", "Azir"]
    assert h["mid"]["remaining"][0][0] == "Viktor"
    assert h["mid"]["pinch"] == pytest.approx(2 / 3)
    s.record_game([], []), s.record_game([], [])
    with pytest.raises(ValueError):
        s.record_game([], [])


def test_soft_fearless_locks_nothing():
    s = FearlessSeries(hard=False)
    s.record_game(["Ahri"], ["Azir"])
    assert s.available("Ahri")


def test_scout_ban_rate_never_exceeds_one_with_partial_ban_feeds():
    from warroom import scout

    def g(n_ban):
        d = [{"action": "ban", "side": ("blue", "red")[i % 2], "champion": "Ahri" if i == 0 else f"C{i}"} for i in range(n_ban)]
        d += [{"action": "pick", "side": "blue", "champion": "Vi"}]
        return {"draft": d, "blue": {"team_id": "1"}, "red": {"team_id": "2"}, "winner_side": "blue", "patch": "1", "date": "2026-01-01",
                "players": {"blue": [], "red": []}}
    recs = [g(10)] + [g(3) for _ in range(5)]
    out = scout.dossier(recs, "1")  # must not raise in wilson()
    assert out["ban_games"] == 1


def test_fearless_profile_counts_two_game_sweeps():
    from warroom import scout

    def g(sid, n, bp, rp):
        d = [{"action": "pick", "side": "blue", "champion": c} for c in bp] + [{"action": "pick", "side": "red", "champion": c} for c in rp]
        return {"series_id": sid, "game_in_series": n, "draft": d, "blue": {"team_id": "1"}, "red": {"team_id": "2"}, "winner_side": "blue",
                "patch": "1", "date": "2026-01-01", "players": {"blue": [], "red": []}}
    recs = [g("s", 1, "ab", "cd"), g("s", 2, "ef", "gh")]
    assert scout.fearless_profile(recs, "1")["fearless_series"] == 1


def test_ban_recommendation_depends_on_my_team(core, records):
    from warroom import recommend

    teams = [t["id"] for t in core.meta()["teams"]]
    opp = teams[0]
    outs = [recommend.recommend_bans(records, core.model, t, opp, set(), last_n=None, top_k=50) for t in teams[1:]]
    gains = [{r["champion"]: round(r["expected_logit_gain"], 9) for r in o} for o in outs]
    assert any(g != gains[0] for g in gains[1:])  # not identical for every team facing the same opponent


def test_plan_depth_counts_whole_pool_not_the_top_five(core, records):
    from warroom import recommend
    a, b = [t["id"] for t in core.meta()["teams"][:2]]
    plan = recommend.plan_series(records, core.model, a, b, per_role=1)
    for v in plan["roles"].values():
        assert len(v["options"]) <= 1 and v["depth"] >= sum(1 for o in v["options"] if o["role_games"] >= 2)
