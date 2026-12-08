import numpy as np
import pytest

from warroom import model as M
from warroom import recommend as R
from warroom import scout as S


def test_elo_no_leakage(records):
    """Features of game i must not depend on game i's result or later games."""
    cidx = M.champion_index(records)
    X, y, _ = M.build_matrix(records, cidx)
    flipped = [dict(r) for r in records]
    flipped[10] = {**records[10], "winner_side": "red" if records[10]["winner_side"] == "blue" else "blue"}
    X2, _, _ = M.build_matrix(flipped, cidx)
    assert np.allclose(X[:11], X2[:11])  # same through the flipped game itself
    assert not np.allclose(X[11:], X2[11:])  # only later games change


def test_backtest_is_chronological(records):
    b = M.backtest(records)
    assert b["train_until"] <= b["test_from"]
    for k in ("baseline_blue_rate", "elo_side", "elo_side_draft", "side_draft_no_elo"):
        assert 0 < b[k]["log_loss"] < 2 and b[k]["n"] == b["test_games"]


def test_partial_draft_prediction(records):
    m = M.DraftModel.fit(records)
    t = sorted(m.names)
    empty = m.predict(t[0], t[1], [], [])
    some = m.predict(t[0], t[1], [next(iter(m.cidx))], [])
    assert 0 < empty["blue_win"] < 1 and some["blue_win"] != empty["blue_win"]
    assert {d["name"] for d in some["drivers"]} >= {"Team strength (Elo)", "Blue side edge"}
    side = next(d["logit"] for d in some["drivers"] if d["name"] == "Blue side edge")
    assert side == pytest.approx(m.clf.intercept_[0]) and side != 0
    assert "Baseline" not in {d["name"] for d in some["drivers"]}


def test_no_constant_feature_column(records):
    """A constant column (the old always-1 blue-side flag) carries no information and shows a meaningless +0.00."""
    X, _, _ = M.build_matrix(sorted(records, key=lambda r: r["date"]), M.champion_index(records))
    assert (X.std(axis=0) > 0)[0] and X.shape[1] == 1 + len(M.champion_index(records))
    assert not any(np.ptp(X[:, j]) == 0 and X[0, j] == 1.0 for j in range(X.shape[1]))


def test_dossier_counts_consistent(records):
    tid = sorted(S.team_ids(records))[0]
    d = S.dossier(records, tid)
    assert d["games"] == len(S.team_games(records, tid))
    assert all(p["count"] <= d["games"] for p in d["picks"])
    assert d["wins"] <= d["games"]
    assert S.find_team(records, S.team_ids(records)[tid][:4]) is not None


def test_macro_rates_bounded(records):
    m = S.macro(records, sorted(S.team_ids(records))[0])
    for k in ("first_dragon", "first_herald"):
        assert 0 <= m[k]["p"] <= 1 and m[k]["k"] <= m[k]["n"]


def test_ban_recs_exclude_unavailable_and_show_evidence(records):
    m = M.DraftModel.fit(records)
    t = sorted(m.names)
    recs = R.recommend_bans(records, m, t[0], t[1], unavailable=set())
    assert recs and all(r["opp_sample"] >= r["opp_games"] > 0 for r in recs)
    banned = {recs[0]["champion"]}
    again = R.recommend_bans(records, m, t[0], t[1], unavailable=banned)
    assert recs[0]["champion"] not in {r["champion"] for r in again}
    assert all(recs[i]["expected_logit_gain"] >= recs[i + 1]["expected_logit_gain"] for i in range(len(recs) - 1))


def test_insights_carry_sample_size(records):
    ins = R.insights(records, sorted(S.team_ids(records))[1])
    assert all("n" in i and i["n"] > 0 for i in ins)


def test_fearless_profile(records):
    f = S.fearless_profile(records, sorted(S.team_ids(records))[0])
    assert f["fearless_series"] > 0
    assert [g["game"] for g in f["by_game"]] == sorted(g["game"] for g in f["by_game"])


def test_series_plan_and_tendencies(core, records):
    a, b = [t["id"] for t in core.meta()["teams"][:2]]
    plan = core.series_plan({"my_team": a, "opp_team": b})
    assert set(plan["roles"]) == {"top", "jng", "mid", "bot", "sup"}
    opts = [o for r in plan["roles"].values() for o in r["options"]]
    assert opts and {o["window"] for o in opts} <= {"early", "hold", "contested"}
    champs = [o["champion"] for o in opts]
    assert len(champs) == len(set(champs))  # a champion is listed under one role only
    t = core.scout(a, None, None, None)["tendencies"]
    assert t["by_side"]["blue"]["games"] + t["by_side"]["red"]["games"] == core.scout(a, None, None, None)["dossier"]["games"]
    assert t["by_patch"]
    locked = {opts[0]["champion"]}
    again = core.series_plan({"my_team": a, "opp_team": b, "locked": list(locked)})
    assert all(o["champion"] not in locked for r in again["roles"].values() for o in r["options"])


def test_jungle_readings_and_first_objective(records):
    """The synthetic feed puts blue's jungler in its top jungle and red's in its bot jungle at 1:30, 2:30 and 3:15."""
    tid = sorted(S.team_ids(records))[0]
    for side, want in (("blue", "own top side"), ("red", "own bot side")):
        j = S.jungle(records, tid, side=side)
        assert all(x["readings"] > 0 and x["zones"][0]["zone"] == want for x in j["times"])
    jb = S.jungle(records, tid, side="blue")["first_objective"]
    used = [v for v in jb.values() if v["readings"]]
    assert used and all(v["near_pit"] == v["readings"] for v in used)
    assert all(v["near_pit"] == 0 for v in S.jungle(records, tid, side="red")["first_objective"].values() if v["readings"])


def test_first_objective_is_per_objective(records):
    """Dragon, grubs and Herald are reported apart, each with its own median (the pooled figure mixed them)."""
    tid = sorted(S.team_ids(records))[0]
    fo = S.jungle(records, tid)["first_objective"]
    assert set(fo) == {"dragon", "grub", "herald"}
    firsts = {o: [] for o in fo}
    for r, sd in S.team_games(records, tid):
        mine = sorted((o["t"], o["obj"]) for o in r["objectives"] if o["side"] == sd and o["obj"] in fo)
        if mine:
            firsts[mine[0][1]].append(mine[0][0])
    for obj, v in fo.items():
        assert v["games"] == len(firsts[obj]) and v["median_time_s"] == (S.median(firsts[obj]) if firsts[obj] else None)


def test_tied_zones_show_both(records, monkeypatch):
    tid = sorted(S.team_ids(records))[0]
    fake = lambda *a, **k: {"first_objective": {o: {"readings": 0} for o in ("dragon", "grub", "herald")},
                            "times": [{"t": 90, "readings": 18, "games": 30,
                                       "zones": [{"zone": "own top side", "count": 9}, {"zone": "own bot side", "count": 9}]}]}
    monkeypatch.setattr(R, "jungle", fake)
    t = [i["text"] for i in R.insights(records, tid) if i["tag"] == "jungle"][0]
    assert "own top side or own bot side at 1:30 (9 of 18 each" in t


def test_jungle_insight_states_sample_size(records):
    tid = sorted(S.team_ids(records))[0]
    ins = [i for i in R.insights(records, tid) if i["tag"] == "jungle"]
    assert ins and all(i["n"] >= 5 and ("sample" in i["text"] or "pit" in i["text"]) for i in ins)


def test_jungle_on_cached_real_data():
    import pathlib
    cache = pathlib.Path(__file__).parent.parent / "cache" / "records.jsonl"
    if not cache.exists():
        pytest.skip("no local GRID cache")
    from warroom import ingest
    recs = ingest.load(cache)
    if not recs or "jng_pos" not in recs[0]:
        pytest.skip("cache built before jungle readings; run warroom build")
    tid = S.find_team(recs, "Team Liquid")
    j = S.jungle(recs, tid, last_n=40)
    assert all(0 < x["readings"] <= x["games"] for x in j["times"][1:])
    assert all(v["readings"] <= v["games"] for v in j["first_objective"].values())


def _game(sd, pos, kill_t=300):
    return {"patch": "16.1", "date": "2026-01-01", "winner_side": sd, "blue": {"team_id": "T"}, "red": {"team_id": "X"},
            "objectives": [{"t": kill_t, "side": sd, "team_id": "T", "obj": "dragon"}],
            "jng_pos": {"blue": pos, "red": []}}


def test_near_pit_is_not_just_the_jungler_already_fighting_the_objective():
    """The old reading (30 s before, 20 s either side) counted a jungler who was already slaying the dragon.
    Now the reading is 60 to 90 s before the kill: a jungler at the pit only in the last 30 s is not 'near'."""
    px, py = S.PITS["dragon"]
    late = [[270, px, py]]  # at the pit 30 s before the kill, far away 75 s before
    early = [[225, px, py]]  # at the pit 75 s before the kill
    far = [[225, 1000, 1000]]
    fo = lambda pos: S.jungle([_game("blue", pos)] * 6, "T")["first_objective"]["dragon"]
    assert (fo(late)["readings"], fo(late)["near_pit"]) == (0, 0)  # no reading 60-90 s before: not counted at all
    assert (fo(early)["readings"], fo(early)["near_pit"]) == (6, 6)
    assert (fo(far)["readings"], fo(far)["near_pit"]) == (6, 0)
    with_both = [[225, 1000, 1000], [270, px, py]]
    assert fo(with_both)["near_pit"] == 0  # being at the pit at the last moment no longer makes him "near"


def test_series_plan_never_calls_a_rarely_touched_champion_contested(core):
    ids = [t["id"] for t in core.meta()["teams"]]
    for me in ids:
        for opp in ids:
            if me != opp:
                for role in core.series_plan({"my_team": me, "opp_team": opp})["roles"].values():
                    assert all(o["opp_contest"] >= R.CONTEST_MIN for o in role["options"] if o["window"] != "hold")


def test_scout_tags_agree_with_our_plan(core):
    from warroom.recommend import plan_champions
    ids = [t["id"] for t in core.meta()["teams"]]
    me, opp = ids[0], ids[1]
    ours = plan_champions(core.series_plan({"my_team": me, "opp_team": opp}))
    tagged = [i["head"].split(":")[0] for i in core.scout(opp, 40, None, me)["insights"] if i.get("tag") == "ban"]
    assert not set(tagged) & ours


def test_brief_bans_come_from_the_ban_recommender(core):
    from warroom.brief import _ban_split
    from warroom.recommend import plan_champions, recommend_bans
    ids = [t["id"] for t in core.meta()["teams"]]
    plan = core.series_plan({"my_team": ids[0], "opp_team": ids[1]})
    bans, keep = _ban_split(core, plan)
    rec = [b["champion"] for b in recommend_bans(core.records, core.model, ids[0], ids[1], set())]
    ours = plan_champions(plan)
    assert bans == [b["champion"] for b in recommend_bans(core.records, core.model, ids[0], ids[1], ours)]
    assert keep == [c for c in rec if c in ours]
    assert not set(bans) & plan_champions(plan)


def test_copy_has_no_doubled_words(core):
    import re
    from warroom.brief import brief, brief_html
    ids = [t["id"] for t in core.meta()["teams"]]
    texts = [i["text"] + " " + i["head"] for t in ids for i in R.insights(core.records, t)]
    texts += [brief(core, ids[0], ids[1]), re.sub(r"<style>.*?</style>|<[^>]+>", " ", brief_html(core, ids[0], ids[1]), flags=re.S)]
    assert not [t for t in texts if re.search(r"\b([A-Za-z]+) \1\b", t, re.I)]


def _draft_game(first_side, picks_blue, picks_red, winner="blue", n=1):
    """A game whose draft starts with `first_side` picking; picks alternate B R R B B R R B B R style, simplified."""
    other = "red" if first_side == "blue" else "blue"
    seq = [(first_side, picks_blue[0] if first_side == "blue" else picks_red[0]), (other, picks_red[0] if first_side == "blue" else picks_blue[0])]
    draft = [{"action": "pick", "side": sd, "champion": c} for sd, c in seq]
    return {"patch": "16.1", "date": f"2026-01-0{n}", "winner_side": winner, "blue": {"team_id": "T"}, "red": {"team_id": "X"},
            "draft": draft, "players": {"blue": [], "red": []}, "objectives": []}


def test_opening_pick_counts_only_games_the_team_opened():
    """T opens twice with Jarvan IV and answers once with Jarvan IV after X opened: only the two openings count."""
    games = [_draft_game("blue", ["Jarvan IV"], ["Ahri"], n=1), _draft_game("blue", ["Jarvan IV"], ["Ahri"], n=2),
             _draft_game("red", ["Jarvan IV"], ["Ahri"], n=3)]  # red (X) opened with Ahri; T's Jarvan IV came second
    d = S.dossier(games, "T")
    assert d["open_games"] == 2 and d["games"] == 3
    assert [(r["champion"], r["count"], r["rate"]["n"]) for r in d["first_pick"]] == [("Jarvan IV", 2, 2)]
    assert S.tendencies(games, "T")["by_side"]["blue"]["first_pick"] == [{"champion": "Jarvan IV", "count": 2}]
    assert S.tendencies(games, "T")["by_side"]["red"]["opened"] == 0  # T was blue-side or second picker there


def test_fearless_insight_compares_game3_with_game1_of_the_same_series(core):
    ids = [t["id"] for t in core.meta()["teams"]]
    for t in ids:
        f = S.fearless_profile(core.records, t)
        m1, m3 = f["game1_of_game3_series"], f["game3_of_game3_series"]
        assert m1["n"] == m3["n"]  # both rates come from the same series (game 1 and game 3 both recorded)
        g3 = next((g for g in f["by_game"] if g["game"] == 3), None)
        if g3:
            assert m3["n"] <= g3["games"]
        for i in R.insights(core.records, t):
            if i["kind"] == "fearless":
                assert "both games recorded" in i["text"] and "ended earlier" in i["text"] and i["tag"] == "compare" and "worse for them" not in i["text"]


def test_pick_advice_keeps_held_champions_for_later_games(core):
    ids = [t["id"] for t in core.meta()["teams"]]
    me, opp = ids[0], ids[1]
    plan = core.series_plan({"my_team": me, "opp_team": opp})
    held = {o["champion"] for v in plan["roles"].values() for o in v["options"] if o["window"] == "hold"}
    assert held, "fixture needs at least one held champion"
    order = [(a, "blue" if s == "b" else "red") for a, s in __import__("warroom.app", fromlist=["x"]).DRAFT_ORDER]
    steps, used = [], set()
    pool = [c for c in sorted(core.model.cidx) if c not in held]
    while order[len(steps)][0] == "ban" or order[len(steps)][1] != "blue":
        a, sd = order[len(steps)]
        c = next(c for c in pool if c not in used)
        used.add(c)
        steps.append({"action": a, "side": sd, "champion": c})
    out = core.draft({"blue_team": me, "red_team": opp, "my_side": "blue", "draft": steps, "locked": []})
    assert out["next"]["action"] == "pick" and out["next"]["side"] == "blue"
    assert out["recommendations"] and not {r["champion"] for r in out["recommendations"]} & held


def test_sponsor_suffix_is_not_shown_in_team_names():
    from warroom.stats import clean_name
    assert clean_name("Cloud9 Kia") == "Cloud9" and clean_name("Team Liquid Alienware") == "Team Liquid"
    assert clean_name("Dplus KIA") == "Dplus"
    assert clean_name("Kia Tigers") == "Kia Tigers" and clean_name("Cloud9") == "Cloud9"
    games = [{**_draft_game("blue", ["Ahri"], ["Jinx"], n=1), "blue": {"team_id": "T", "name": "Cloud9 Kia"}, "red": {"team_id": "X", "name": "Team Liquid Alienware"}}]
    assert S.team_ids(games) == {"T": "Cloud9", "X": "Team Liquid"}


def test_last_n_below_one_is_rejected(records):
    tid = records[0]["blue"]["team_id"]
    for bad in (0, -5):
        with pytest.raises(ValueError):
            S.team_games(records, tid, last_n=bad)


def test_jungle_map_bins_own_side_readings(records):
    """Blue's synthetic jungler sits in its top jungle; red's readings are turned around, so both land in the same squares."""
    tid = sorted(S.team_ids(records))[0]
    for side in ("blue", "red"):
        m = S.jungle_map(records, tid, side=side)
        assert [x["label"] for x in m][:3] == ["1:30", "2:30", "3:15"] and m[3]["label"].startswith("60 to 90")
        for x in m[:3]:
            assert x["readings"] == sum(c for _, _, c in x["cells"]) > 0 and x["readings"] <= x["games"]
    b, r = (S.jungle_map(records, tid, side=s)[0] for s in ("blue", "red"))
    assert all(0 <= i < 10 and 0 <= j < 10 for i, j, _ in b["cells"] + r["cells"])
    assert {j > i for i, j, _ in b["cells"]} == {True}  # top side: y above x
    assert {j > i for i, j, _ in r["cells"]} == {False}  # red's synthetic jungler is in its own bot side, same square family as zone()
