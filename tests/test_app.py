import json
import subprocess
from pathlib import Path

import pytest

from warroom import scout as S

from warroom.app import DRAFT_ORDER, SIDE, draft_order


def test_draft_order_shape():
    assert len(DRAFT_ORDER) == 20 and sum(1 for a, _ in DRAFT_ORDER if a == "pick") == 10


def test_draft_endpoint_flow(core):
    meta = core.meta()
    b, r = meta["teams"][0]["id"], meta["teams"][1]["id"]
    out = core.draft({"blue_team": b, "red_team": r, "my_side": "blue", "draft": [], "locked": []})
    assert out["next"]["action"] == "ban" and out["next"]["side"] == "blue"
    assert out["recommendations"], "our ban turn must return recommendations"
    c = out["recommendations"][0]["champion"]
    nxt = core.draft({"blue_team": b, "red_team": r, "my_side": "blue",
                      "draft": [{"action": "ban", "side": "blue", "champion": c}], "locked": []})
    assert nxt["next"]["side"] == "red" and nxt["recommendations"] == []  # opponent's turn


def test_locked_champions_are_never_recommended(core):
    meta = core.meta()
    b, r = meta["teams"][0]["id"], meta["teams"][1]["id"]
    first = core.draft({"blue_team": b, "red_team": r, "my_side": "blue", "draft": [], "locked": []})
    top = first["recommendations"][0]["champion"]
    out = core.draft({"blue_team": b, "red_team": r, "my_side": "blue", "draft": [], "locked": [top]})
    assert top not in {x["champion"] for x in out["recommendations"]}


def test_scout_and_pool(core):
    t = core.meta()["teams"][0]["id"]
    s = core.scout(t, 20, None, None)
    assert s["dossier"]["games"] <= 20 and "insights" in s
    h = core.pool_health({"team": t, "locked": []})
    assert set(h["health"]) == {"top", "jng", "mid", "bot", "sup"}


def _teams(core):
    m = core.meta()["teams"]
    return m[0]["id"], m[1]["id"]


def test_red_first_selection_order():
    assert draft_order("red")[0] == ("ban", "r") and draft_order("blue")[0] == ("ban", "b")
    with pytest.raises(ValueError):
        draft_order("green")


def test_draft_rejects_illegal_input(core):
    b, r = _teams(core)
    champ = sorted(core.model.cidx)[:3]
    base = {"blue_team": b, "red_team": r, "my_side": "blue", "locked": []}
    wrong_turn = [{"action": "ban", "side": "red", "champion": champ[0]}]
    with pytest.raises(ValueError, match="must be a blue ban"):
        core.draft({**base, "draft": wrong_turn})
    with pytest.raises(ValueError, match="unknown champion"):
        core.draft({**base, "draft": [{"action": "ban", "side": "blue", "champion": "Nope"}]})
    dup = [{"action": "ban", "side": "blue", "champion": champ[0]}, {"action": "ban", "side": "red", "champion": champ[0]}]
    with pytest.raises(ValueError, match="already used"):
        core.draft({**base, "draft": dup})
    with pytest.raises(ValueError):
        core.draft({**base, "draft": [{"action": "ban", "side": "blue", "champion": champ[0]}] * 21})
    # a locked champion may not be PICKED (hard Fearless)
    order = draft_order("blue")
    steps = [{"action": a, "side": {"b": "blue", "r": "red"}[s], "champion": c}
             for (a, s), c in zip(order[:6], sorted(core.model.cidx)[3:9])]
    steps.append({"action": "pick", "side": "blue", "champion": champ[1]})
    with pytest.raises(ValueError, match="locked"):
        core.draft({**base, "draft": steps, "locked": [champ[1]]})


def test_red_first_draft_is_scored(core):
    b, r = _teams(core)
    out = core.draft({"blue_team": b, "red_team": r, "my_side": "red", "first_selection": "red", "draft": [], "locked": []})
    assert out["next"]["side"] == "red" and out["next"]["action"] == "ban" and out["recommendations"]


def test_ban_recs_only_positive(core):
    b, r = _teams(core)
    out = core.draft({"blue_team": b, "red_team": r, "my_side": "blue", "draft": [], "locked": []})
    assert all(x["expected_logit_gain"] > 0 for x in out["recommendations"])


def test_http_malformed_json_is_400(core):
    import threading
    import urllib.error
    import urllib.request
    from http.server import ThreadingHTTPServer

    from warroom.app import make_handler
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(core))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{srv.server_port}/api/draft", data=b"{not json", method="POST")
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(req)
        assert e.value.code == 400
    finally:
        srv.shutdown()


def test_scout_side_filter_reaches_macro(core):
    t = core.meta()["teams"][0]["id"]
    both = core.scout(t, None, None, None)["macro"]["games"]
    blue = core.scout(t, None, "blue", None)["macro"]["games"]
    assert 0 < blue < both


def test_no_licensed_data_tracked_in_git():
    """Data licence: nothing from the GRID starter may be committed (data files, CSV extracts, meta copies)."""
    res = subprocess.run(["git", "ls-files"], capture_output=True, text=True)
    assert res.returncode == 0, "git ls-files failed: cannot verify the licence guard"
    files = res.stdout.split()
    bad = [f for f in files if f.lower().endswith((".zst", ".jsonl", ".parquet", ".sqlite", ".duckdb", ".csv"))
           or f.endswith(("ids.txt",)) or "records.json" in f
           or f.startswith(("meta/", "lol/", "val/", "stl-", "export/", "cache/"))]
    assert bad == []


def test_brief_has_plan_and_evidence(core):
    from warroom.brief import brief
    t = core.meta()["teams"]
    md = brief(core, t[0]["id"], t[1]["id"])
    assert md.startswith("# ") and "## What they repeat" in md and "| top |" in md and "95% CI" in md


def test_brief_html_is_offline_and_escaped(core):
    from warroom.brief import brief_html
    t = core.meta()["teams"]
    h = brief_html(core, t[0]["id"], t[1]["id"])
    assert h.startswith("<!doctype html>") and "http" not in h and 'class="cell' in h


def test_brief_html_escapes_team_names(core):
    from warroom.app import Core
    from warroom.brief import brief_html
    tid = core.records[0]["blue"]["team_id"]
    recs = [{**r, **{s: {**r[s], "name": "A<b>&Co"} for s in ("blue", "red") if r[s]["team_id"] == tid}} for r in core.records]
    c = Core(recs, source="test")
    t = c.meta()["teams"]
    names = [x["name"] for x in t]
    assert "A<b>&Co" in names
    me = next(x["id"] for x in t if x["name"] == "A<b>&Co")
    opp = next(x["id"] for x in t if x["id"] != me)
    h = brief_html(c, me, opp)
    assert "A&lt;b&gt;&amp;Co" in h and "A<b>&Co" not in h


def _pair(core):
    t = core.meta()["teams"]
    return t[0]["id"], t[1]["id"]


def test_brief_never_bans_a_champion_in_our_plan(core):
    from warroom.brief import _ban_split
    me, opp = _pair(core)
    plan = core.series_plan({"my_team": me, "opp_team": opp})
    ours = {o["champion"] for r in plan["roles"].values() for o in r["options"] if o["window"] in ("early", "hold")}
    bans, keep = _ban_split(core, plan)
    assert not set(bans) & ours and set(keep) <= ours


def test_series_warning_counts_games_left(core):
    me, opp = _pair(core)
    first = core.series_plan({"my_team": me, "opp_team": opp})
    last = core.series_plan({"my_team": me, "opp_team": opp, "played": 4})
    assert first["games_left"] == 5 and last["games_left"] == 1
    assert sum(bool(r["warning"]) for r in last["roles"].values()) <= sum(bool(r["warning"]) for r in first["roles"].values())
    inferred = core.series_plan({"my_team": me, "opp_team": opp, "locked": [f"c{i}" for i in range(40)]})
    assert inferred["games_left"] == 1


def test_picker_lists_champions_seen_only_in_bans(core):
    banned = {d["champion"] for r in core.records for d in r["draft"] if d["action"] == "ban"}
    assert banned <= set(core.meta()["champions"])


def test_brief_labels_synthetic_source_and_macro(core):
    from warroom.brief import brief, brief_html
    me, opp = _pair(core)
    from warroom.app import Core
    demo = Core(core.records, source="SYNTHETIC DEMO DATA (not real matches)")
    for h in (brief(demo, me, opp), brief_html(demo, me, opp)):
        assert "synthetic demo data" in h and "official GRID" not in h and "no jungle positions" not in h.lower()
    assert "official GRID data" in brief(Core(core.records, source="GRID"), me, opp)


def test_games_left_wording_follows_games_remaining(core):
    me, opp = _pair(core)
    early = core.series_plan({"my_team": me, "opp_team": opp})["advice"]
    late = core.series_plan({"my_team": me, "opp_team": opp, "played": 4})["advice"]
    assert "last three games" in early["keep"] and early["spend"] != "now"
    assert late["keep"] is None and "game 1" not in late["early"] and "games 3" not in late["hold"]


def test_board_uses_server_warning_and_advice():
    html = open("web/index.html", encoding="utf-8").read()
    assert "best-of-5 may need" not in html and "game 1 or 2" not in html and "games 3 to 5" not in html
    assert "v.warning" in html and "r.advice" in html


def test_html_brief_shows_pool_warnings_and_capped_records(core):
    from warroom.brief import brief_html
    me, opp = _pair(core)
    plan = core.series_plan({"my_team": me, "opp_team": opp})
    h = brief_html(core, me, opp)
    assert ("Pool warnings" in h) == any(r["warning"] for r in plan["roles"].values())
    big = {**plan["roles"]["top"]["options"][0], "my_games": 12, "my_win": 6}
    from warroom.app import Core
    fresh = Core(core.records, source="test")  # not the shared fixture: we replace its plan
    fresh.series_plan = lambda _q: {**plan, "roles": {**plan["roles"], "top": {**plan["roles"]["top"], "options": [big]}}}
    assert "6-6, 10 shown" in brief_html(fresh, me, opp)


def test_last_game_labels_say_play_now(core):
    me, opp = [t["id"] for t in core.meta()["teams"]][:2]
    last = core.series_plan({"my_team": me, "opp_team": opp, "played": 4})["advice"]["label"]
    assert last["early"] == last["hold"] == "play now"
    assert core.series_plan({"my_team": me, "opp_team": opp})["advice"]["label"]["hold"] == "save"


def _draft_until_my_last_pick(core):
    """A legal blue-first draft cut right before blue's fifth pick, built from a real record's champions."""
    from warroom.recommend import champion_roles
    roles, order = champion_roles(core.records), draft_order("blue")
    pool = sorted(roles, key=lambda c: (roles[c], c))
    by_role = {r: [c for c in pool if roles[c] == r] for r in ("top", "jng", "mid", "bot", "sup")}
    mine = [by_role[r][0] for r in ("top", "jng", "bot", "sup")]  # blue fills everything but mid
    rest = iter(c for c in pool if c not in mine)
    steps, nb = [], 0
    for action, sd in order:
        if action == "pick" and sd == "b":
            if nb == 4:
                break
            c, nb = mine[nb], nb + 1
        else:
            c = next(rest)
        steps.append({"action": action, "side": SIDE[sd], "champion": c})
    return steps, roles


def test_pick_advice_only_for_open_roles(core):
    me, opp = _pair(core)
    steps, roles = _draft_until_my_last_pick(core)
    out = core.draft({"blue_team": me, "red_team": opp, "my_side": "blue", "draft": steps, "locked": []})
    assert out["next"]["action"] == "pick"
    assert out["recommendations"], "must suggest at least one pick"
    assert {x["role"] for x in out["recommendations"]}.isdisjoint(out["pick_roles"].values())


def test_flex_pick_fills_the_role_the_team_needs():
    """Jan 24 shape: Aurora is usually mid but was picked top next to Taliyah mid; only support is open."""
    from collections import Counter
    from warroom.recommend import assign_picked
    counts = {"Aurora": Counter(mid=9, top=4), "Taliyah": Counter(mid=8, jng=1), "Ornn": Counter(top=7)}
    got = assign_picked(["Aurora", "Taliyah"], counts)
    assert got == {"Aurora": "top", "Taliyah": "mid"}
    assert assign_picked(["Aurora", "Ornn"], counts) == {"Aurora": "mid", "Ornn": "top"}


def test_ban_advice_skips_champions_in_our_plan(core):
    from warroom.recommend import plan_champions
    me, opp = _pair(core)
    out = core.draft({"blue_team": me, "red_team": opp, "my_side": "blue", "draft": [], "locked": []})
    ours = plan_champions(core.series_plan({"my_team": me, "opp_team": opp}))
    assert not {x["champion"] for x in out["recommendations"]} & ours


def test_jungle_tie_of_many_zones_says_how_many_more():
    from warroom.recommend import _zone_text
    top = [{"zone": z} for z in "abcde"]
    assert _zone_text(top) == "a, b, c and 2 more"
    assert _zone_text(top[:2]) == "a or b" and _zone_text(top[:1]) == "a"


def test_print_css_keeps_champion_grid_in_columns():
    from warroom.brief import CSS
    printed = CSS[CSS.index("@media print"):]
    assert ".row{grid-template-columns:44px repeat(5,1fr)!important" in printed


def test_user_role_overrides_the_inferred_role(core):
    """The role a user sets on a pick wins over the inferred one."""
    me, opp = _pair(core)
    steps, roles = _draft_until_my_last_pick(core)
    mine = [s["champion"] for s in steps if s["action"] == "pick" and s["side"] == "blue"]
    body = {"blue_team": me, "red_team": opp, "my_side": "blue", "locked": []}
    base = core.draft({**body, "draft": steps})
    assert sorted(base["pick_roles"].values()) == sorted(set(base["pick_roles"].values()))  # one champion per role
    want = next(r for r in ("top", "jng", "mid", "bot", "sup") if r != base["pick_roles"][mine[0]])
    forced = [{**s, "role": want} if s["champion"] == mine[0] else s for s in steps]
    out = core.draft({**body, "draft": forced})
    assert out["pick_roles"][mine[0]] == want
    with pytest.raises(ValueError):
        core.draft({**body, "draft": [{**steps[0], "role": "carry"}] + steps[1:]})


REAL = Path(__file__).resolve().parent.parent / "cache" / "records.jsonl"


@pytest.mark.skipif(not REAL.exists(), reason="needs the git-ignored real-data cache")
def test_feb9_neeko_mid_leaves_support_open():
    from warroom import ingest
    from warroom.app import Core
    recs = ingest.load(REAL)
    core = Core(recs, source="test")
    g = next(r for r in recs if r["date"].startswith("2026-02-09") and "FlyQuest" in (r["blue"]["name"], r["red"]["name"]))
    me = "blue" if g["blue"]["name"].startswith("Cloud9") else "red"
    steps = sorted(g["draft"], key=lambda d: d["seq"])
    first = steps[0]["side"]
    mine_idx = [i for i, d in enumerate(steps) if d["action"] == "pick" and d["side"] == me]
    cut = steps[:mine_idx[-1]]  # before our last pick, which was Rakan (support)
    assert steps[mine_idx[-1]]["champion"] == "Rakan"
    cut = [{"action": d["action"], "side": d["side"], "champion": d["champion"],
            **({"role": "mid"} if d["champion"] == "Neeko" else {})} for d in cut]
    out = core.draft({"blue_team": g["blue"]["team_id"], "red_team": g["red"]["team_id"], "my_side": me,
                      "first_selection": first, "draft": cut, "locked": []})
    assert out["pick_roles"]["Neeko"] == "mid"
    assert out["recommendations"] and {x["role"] for x in out["recommendations"]} == {"sup"}


def test_two_picks_set_to_the_same_role_keep_the_newest(core):
    me, opp = _pair(core)
    steps, _ = _draft_until_my_last_pick(core)
    mine = [s["champion"] for s in steps if s["action"] == "pick" and s["side"] == "blue"]
    forced = [{**s, "role": "top"} if s["champion"] in mine[:2] else s for s in steps]
    out = core.draft({"blue_team": me, "red_team": opp, "my_side": "blue", "draft": forced, "locked": []})
    assert out["pick_roles"][mine[1]] == "top" and out["pick_roles"][mine[0]] != "top"
    assert len(set(out["pick_roles"].values())) == len(mine)
    assert out["note"]


def test_last_edited_role_wins_and_displaced_override_is_reported(core):
    me, opp = _pair(core)
    steps, _ = _draft_until_my_last_pick(core)
    mine = [s["champion"] for s in steps if s["action"] == "pick" and s["side"] == "blue"]
    # the earlier pick was edited last (higher sequence number), so it keeps "top" even though the later slot is newer
    forced = [{**s, "role": "top", "role_seq": 2 if s["champion"] == mine[0] else 1} if s["champion"] in mine[:2] else s for s in steps]
    out = core.draft({"blue_team": me, "red_team": opp, "my_side": "blue", "draft": forced, "locked": []})
    assert out["pick_roles"][mine[0]] == "top" and out["pick_roles"][mine[1]] != "top"
    assert out["displaced"] == [mine[1]] and out["note"]
    # once the UI drops the displaced override, nothing is displaced and the winner keeps its role
    clear = [{k: v for k, v in s.items() if k not in ("role", "role_seq")} if s["champion"] == mine[1] else s for s in forced]
    out = core.draft({"blue_team": me, "red_team": opp, "my_side": "blue", "draft": clear, "locked": []})
    assert out["displaced"] == [] and out["pick_roles"][mine[0]] == "top" and out["pick_roles"][mine[1]] != "top"


def test_a_ban_can_be_skipped(core):
    me, opp = _pair(core)
    out = core.draft({"blue_team": me, "red_team": opp, "my_side": "blue", "locked": [],
                      "draft": [{"action": "ban", "side": "blue", "champion": None},
                                {"action": "ban", "side": "red", "champion": None}]})
    assert out["next"]["step"] == 2 and out["next"]["action"] == "ban"
    with pytest.raises(ValueError):  # only bans may be skipped
        picks = [{"action": "ban", "side": s, "champion": None} for s in "blue red blue red blue red".split()]
        core.draft({"blue_team": me, "red_team": opp, "my_side": "blue", "locked": [],
                    "draft": picks + [{"action": "pick", "side": "blue", "champion": None}]})


def test_series_plan_counts_opponent_bans_as_contest(records, core):
    import copy
    from warroom import recommend as R, scout as S
    me, opp = _pair(core)
    plan = R.plan_series(records, core.model, me, opp)
    held = next(o["champion"] for v in plan["roles"].values() for o in v["options"] if o["window"] == "hold")
    recs = copy.deepcopy(records)
    for r, s in S.team_games(recs, opp):  # they never pick it but ban it every game
        r["draft"] = [d for d in r["draft"] if not (d["champion"] == held and d["side"] == s)]
        r["draft"].append({"action": "ban", "side": s, "champion": held, "seq": 99})
    rows = [o for v in R.plan_series(recs, core.model, me, opp)["roles"].values() for o in v["options"] if o["champion"] == held]
    assert rows and rows[0]["opp_bans"] > 0 and rows[0]["window"] != "hold"


def test_pick_advice_allows_every_role_the_team_really_plays_a_champion(records, core):
    import copy
    from collections import Counter
    from warroom import recommend as R, scout as S
    me, _ = _pair(core)
    recs = copy.deepcopy(records)
    games = S.team_games(recs, me, last_n=40)
    use = Counter(d["champion"] for r, s in games for d in r["draft"] if d["action"] == "pick" and d["side"] == s)
    c = use.most_common(1)[0][0]
    n = 0
    for r, s in games:  # mostly mid, but two real games in top
        for pl in r["players"][s]:
            if pl["champion"] == c:
                pl["role"] = "top" if n < 2 else "mid"
                n += 1
    assert R.champion_roles(recs, me)[c] == "mid"
    out = R.recommend_picks(recs, core.model, me, set(), open_roles={"top"}, top_k=50)
    assert c in {x["champion"] for x in out if x["role"] == "top"}


def test_brief_keeps_overall_first_dragon_next_to_the_jungle_line():
    from warroom.brief import _macro_lines
    m = {"n": 20, "k": 12, "median_time_s": 400}
    s = {"insights": [{"kind": "macro", "tag": "jungle", "text": "Before first dragon: jungler near the pit."}],
         "macro": {k: {"n": 0, "k": 0, "median_time_s": None} for k in ("first_herald", "first_grub", "first_tower")} | {"first_dragon": m}}
    assert any(l.startswith("- First dragon: 12/20") for l in _macro_lines(s))


def test_game_one_plan_does_not_claim_a_different_matchup():
    html = (Path(__file__).resolve().parent.parent / "web" / "index.html").read_text()
    assert "is a different matchup" not in html


def test_docs_describe_role_inference_and_cache_rebuild():
    root = Path(__file__).resolve().parent.parent
    for f in ("README.md", "docs/DATA.md"):
        t = (root / f).read_text().lower()
        assert "rebuild" in t and "champion's usual role" not in t and "usual roles" not in t


def test_hold_has_an_absolute_contest_cutoff(records, core):
    import copy
    from warroom import recommend as R, scout as S
    me, opp = _pair(core)
    role, v = next((k, v) for k, v in R.plan_series(records, core.model, me, opp)["roles"].items() if len(v["options"]) >= 3)
    target, others = v["options"][0]["champion"], {o["champion"] for o in v["options"][1:]}
    recs = copy.deepcopy(records)
    for i, (r, s) in enumerate(S.team_games(recs, opp, last_n=40)):  # rivals in the role always banned, target in two games of three
        r["draft"] = [d for d in r["draft"] if not (d["side"] == s and d["champion"] in others | {target})]
        r["draft"] += [{"action": "ban", "side": s, "champion": c, "seq": 90 + j} for j, c in enumerate(others)]
        if i % 3 != 0:  # a ban counts for half a pick, so two games in three is a contest rate of one third
            r["draft"].append({"action": "ban", "side": s, "champion": target, "seq": 99})
        r["draft"] += [{"action": "ban", "side": s, "champion": f"Filler{k}", "seq": 100 + k} for k in range(10)]  # complete ban log
    got = next(o for o in R.plan_series(recs, core.model, me, opp)["roles"][role]["options"] if o["champion"] == target)
    assert 0.3 < got["opp_contest"] < 0.4 and got["window"] != "hold"


def test_flex_role_with_one_recent_game_is_offered(records, core):
    import copy
    from collections import Counter
    from warroom import recommend as R, scout as S
    me, _ = _pair(core)
    recs = copy.deepcopy(records)
    games = S.team_games(recs, me, last_n=40)
    use = Counter(d["champion"] for r, s in games for d in r["draft"] if d["action"] == "pick" and d["side"] == s)
    c = use.most_common(1)[0][0]
    n = 0
    for r, s in games:
        for pl in r["players"][s]:
            if pl["champion"] == c:
                pl["role"] = "top" if n < 1 else "mid"
                n += 1
    out = R.recommend_picks(recs, core.model, me, set(), open_roles={"top"}, top_k=50)
    assert c in {x["champion"] for x in out if x["role"] == "top"}


def test_contest_wording_and_noban_button():
    from warroom.brief import _picked
    root = Path(__file__).resolve().parent.parent
    assert _picked(0, 14, 40) == "0 picks, 14 bans in 40"
    for f in ("web/index.html", "warroom/brief.py", "README.md"):
        t = (root / f).read_text()
        assert "pick rate" not in t.lower(), f
    html = (root / "web/index.html").read_text()
    assert "Opponent picks / bans" in html and "Opp contest score" not in html  # the main row shows counts, not a ranking number
    assert "d_noban').disabled" in (root / "web/index.html").read_text()


def test_data_notes_do_not_promise_twenty_events():
    assert "20 per game" not in (Path(__file__).resolve().parent.parent / "docs/DATA.md").read_text()


def test_same_team_on_both_sides_does_not_error(core):
    t = core.meta()["teams"][0]["id"]
    out = core.draft({"blue_team": t, "red_team": t, "my_side": "blue", "draft": [], "locked": []})
    assert out["recommendations"] == [] and "different teams" in out["note"]


def test_team_names_work_as_well_as_ids(core):
    t = core.meta()["teams"]
    by_id = core.draft({"blue_team": t[0]["id"], "red_team": t[1]["id"], "my_side": "blue", "draft": [], "locked": []})
    by_name = core.draft({"blue_team": t[0]["name"], "red_team": t[1]["name"], "my_side": "blue", "draft": [], "locked": []})
    assert by_id["prediction"]["blue_win"] == by_name["prediction"]["blue_win"]


def test_ban_advice_frees_plan_champions_of_roles_we_already_filled(core, monkeypatch):
    from warroom import recommend as R
    me, opp = _pair(core)
    steps, _ = _draft_until_my_last_pick(core)
    steps = steps[:13]  # blue has locked three picks; the next step is our second phase ban
    seen = {}
    real = R.recommend_bans
    monkeypatch.setattr(R, "recommend_bans", lambda *a, **k: seen.setdefault("un", a[4]) and real(*a, **k))
    out = core.draft({"blue_team": me, "red_team": opp, "my_side": "blue", "draft": steps, "locked": []})
    assert out["next"] == {"done": False, "action": "ban", "side": "blue", "step": 13}
    plan = core.series_plan({"my_team": me, "opp_team": opp})
    filled = list(out["pick_roles"].values())
    freed = R.plan_champions(plan, filled) - {s["champion"] for s in steps}
    still = R.plan_champions(plan, [r for r in R.ROLES if r not in filled])
    assert still <= seen["un"] and not freed & seen["un"]


def test_role_select_fits_inside_its_draft_slot():
    """Rendered in headless Chrome the select was cut off: a 120 px minimum inside a 64 px slot. The slot may grow
    and the select must be allowed to shrink to the slot."""
    html = (Path(__file__).resolve().parent.parent / "web" / "index.html").read_text()
    assert ".slot select{" in html and "min-width:0" in html.split(".slot select{")[1].split("}")[0]
    assert ".slot{min-height:50px" in html


# ---- audit round 11 ----
def _js(expr: str):
    """Run front-end helpers (the one-line `const` helpers in web/index.html) in node."""
    import shutil
    if not shutil.which("node"):
        pytest.skip("needs node")
    html = (Path(__file__).resolve().parent.parent / "web" / "index.html").read_text()
    helpers = "\n".join(l for l in html.splitlines() if l.startswith(("const myTeam=", "const blocked=", "const seriesOver=")))
    out = subprocess.run(["node", "-e", helpers + f"\nconsole.log(JSON.stringify({expr}))"], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_scout_uses_our_actual_side():
    assert _js("myTeam('C9','TL','red')") == "TL"  # we are red: our team is the red one
    assert _js("myTeam('C9','TL','blue')") == "C9"
    html = (Path(__file__).resolve().parent.parent / "web" / "index.html").read_text()
    assert "my_team:$('#d_blue').value" not in html and "myTeam($('#d_blue').value,$('#d_red').value,$('#d_me').value)" in html


def test_locked_champions_can_be_banned_but_not_picked_on_the_board():
    ban, pick = {"action": "ban"}, {"action": "pick"}
    assert _js("blocked('Rakan',[],['Rakan'],%s)" % json.dumps(ban)) is False
    assert _js("blocked('Rakan',[],['Rakan'],%s)" % json.dumps(pick)) is True
    assert _js("blocked('Ahri',[{champion:'Ahri'}],[],%s)" % json.dumps(ban)) is True  # already in this draft
    html = (Path(__file__).resolve().parent.parent / "web" / "index.html").read_text()
    assert "used.has(c)" not in html  # the picker no longer greys out every lock


def test_phase_two_bans_target_roles_the_opponent_has_not_filled(core):
    from warroom import recommend as R
    me, opp = _pair(core)
    steps, _ = _draft_until_my_last_pick(core)
    steps = steps[:13]
    theirs = [s["champion"] for s in steps if s["action"] == "pick" and s["side"] == "red"]
    filled = set(R.assign_picked(theirs, R.role_counts(core.records, opp)).values())
    assert len(filled) == 3
    out = core.draft({"blue_team": me, "red_team": opp, "my_side": "blue", "draft": steps, "locked": []})
    assert out["next"]["action"] == "ban" and out["recommendations"]
    played = {(pl["champion"], pl["role"]) for r, s in S_games(core, opp) for pl in r["players"][s]}
    for x in out["recommendations"]:
        roles = {r for r in R.ROLES if (x["champion"], r) in played} or {x["role"]}
        assert roles - filled, f"{x['champion']} only plays {roles}, all filled by the opponent"


def S_games(core, team):
    from warroom import scout as S
    return S.team_games(core.records, team, last_n=40)


def test_fearless_pool_counts_are_not_limited_by_the_top_eight_cap(records, core):
    import copy
    from warroom import recommend as R, scout as S
    me, opp = _pair(core)
    recs = copy.deepcopy(records)
    for i, (r, s) in enumerate(S.team_games(recs, me, last_n=40)):  # twelve junglers, each in several games
        for pl in r["players"][s]:
            if pl["role"] == "jng":
                pl["champion"] = f"J{i % 12}"
    pool = S.pool_for_team(recs, me, last_n=40)["jng"]
    assert len(pool) == 12
    top5 = {c for c, _ in pool[:5]}
    plan = R.plan_series(recs, core.model, me, opp, locked=top5)
    assert plan["roles"]["jng"]["depth"] == 7  # twelve minus the five locked, not eight minus five


def test_brief_ranks_bans_after_dropping_protected_picks_and_keeps_its_window(core, monkeypatch):
    from warroom import brief as B
    seen = []

    def fake(records, model, me, opp, unavailable, last_n=40, top_k=6, **kw):
        seen.append(last_n)
        return [{"champion": c} for c in "ABCDEFGH" if c not in unavailable][:top_k]
    monkeypatch.setattr(B, "recommend_bans", fake)
    monkeypatch.setattr(B, "plan_champions", lambda plan, roles=None: {"A", "B", "C", "D"})
    me, opp = _pair(core)
    plan = core.series_plan({"my_team": me, "opp_team": opp})
    assert B._ban_split(core, plan, 20) == (list("EFGH"), list("ABCD"))
    assert set(seen) == {20}
    assert "banning E, F, G" in B.brief(core, me, opp, last_n=20)


def test_contest_ignores_cut_off_ban_logs(records, core):
    import copy
    from warroom import recommend as R, scout as S
    me, opp = _pair(core)
    held = next(o["champion"] for v in R.plan_series(records, core.model, me, opp)["roles"].values() for o in v["options"])
    recs = copy.deepcopy(records)
    for r, s in S.team_games(recs, opp, last_n=40):  # every opponent game has a log cut to 4 bans, one of them ours
        bans = [d for d in r["draft"] if d["action"] == "ban"][:3] + [{"action": "ban", "side": s, "champion": held, "seq": 98}]
        r["draft"] = [d for d in r["draft"] if d["action"] != "ban"] + bans
    row = next(o for v in R.plan_series(recs, core.model, me, opp)["roles"].values() for o in v["options"] if o["champion"] == held)
    assert row["opp_bans"] == 0 and row["opp_ban_games"] == 0


def test_a_one_game_ban_weighs_less_than_a_series_locking_pick(records, core):
    import copy
    from warroom import recommend as R, scout as S
    me, opp = _pair(core)
    held = next(o["champion"] for v in R.plan_series(records, core.model, me, opp)["roles"].values() for o in v["options"])

    def contest(action):
        recs = copy.deepcopy(records)
        for r, s in S.team_games(recs, opp, last_n=40):
            r["draft"] = [d for d in r["draft"] if not (d["champion"] == held and d["side"] == s)]
            r["draft"].append({"action": action, "side": s, "champion": held, "seq": 99})
        return next(o for v in R.plan_series(recs, core.model, me, opp)["roles"].values()
                    for o in v["options"] if o["champion"] == held)["opp_contest"]
    assert contest("ban") < contest("pick")


def test_legend_does_not_call_a_low_contest_rate_likely_taken():
    root = Path(__file__).resolve().parent.parent
    for f in ("web/index.html", "warroom/brief.py"):
        assert "likely taken" not in (root / f).read_text(), f


def test_docs_do_not_call_rakan_a_plain_ban():
    root = Path(__file__).resolve().parent.parent
    for f in ("README.md", "docs/VIDEO_SCRIPT.md"):
        t = (root / f).read_text()
        assert not [l for l in t.splitlines() if "Rakan" in l and ("an candidate" in l or "priority ban" in l)], f


def test_demo_cli_leaves_no_temp_dir(monkeypatch, tmp_path):
    import argparse, tempfile
    from warroom import cli
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    cli._core(argparse.Namespace(demo=True, records="x"))
    assert list(tmp_path.iterdir()) == []


def test_board_keeps_the_draft_on_perspective_change():
    html = open("web/index.html", encoding="utf-8").read()
    assert "$('#d_me').onchange=refresh" in html  # perspective change no longer clears the draft
    assert html.count("confirm(") >= 4 and "localStorage" in html  # destructive controls ask; reload restores
    assert 'id="d_series"' in html  # a new series with the same teams has its own button


NODE_RELOAD = r"""
const fs = require('fs'), vm = require('vm');
const html = fs.readFileSync('web/index.html', 'utf8');
const js = html.slice(html.indexOf('<script>') + 8, html.lastIndexOf('</script>'));
const el = () => ({value: 'x', options: [{value: 'x'}], dataset: {}, classList: {add() {}, remove() {}}});
const saved = JSON.stringify({ST: {draft: JSON.parse(process.argv[1]), locked: [], games: []}, sel: ['x', 'x', 'x', 'x']});
const ctx = {document: {querySelector: el, querySelectorAll: () => []}, fetch: () => new Promise(() => {}),
  localStorage: {getItem: () => saved, setItem() {}}, location: {hash: ''}, confirm: () => true};
vm.createContext(ctx);
vm.runInContext(js, ctx);
vm.runInContext('restore()', ctx);
console.log(vm.runInContext('EDIT', ctx));
"""


def test_role_edit_after_reload_beats_an_older_saved_edit(core):
    """Reload restores the saved role edits; the next edit must get a higher number than every saved one."""
    import shutil
    if not shutil.which("node"):
        pytest.skip("node not installed")
    me, opp = _pair(core)
    steps, _ = _draft_until_my_last_pick(core)
    mine = [s["champion"] for s in steps if s["action"] == "pick" and s["side"] == "blue"]
    old, new = mine[0], mine[1]
    saved = [{**s, "role": "mid", "role_seq": 7} if s["champion"] == old else s for s in steps]
    edit = int(subprocess.run(["node", "-e", NODE_RELOAD, json.dumps(saved)], capture_output=True, text=True,
                              check=True).stdout)
    assert edit >= 7  # the counter is restored from the saved edits, not reset to 0
    edited = [{**s, "role": "mid", "role_seq": edit + 1} if s["champion"] == new else s for s in saved]
    out = core.draft({"blue_team": me, "red_team": opp, "my_side": "blue", "draft": edited, "locked": []})
    assert out["pick_roles"][new] == "mid" and out["displaced"] == [old]


def test_last_game_does_not_hold_reserves_back(core):
    """Game 5 (40 locks): the plan says reserves are 'play now', so pick advice must not filter them out."""
    me, opp = _pair(core)
    champs = sorted(core.model.cidx)
    locked = champs[:40]
    plan = core.series_plan({"my_team": me, "opp_team": opp, "locked": locked, "played": 4})
    assert plan["advice"]["keep"] is None
    reserves = {o["champion"] for v in plan["roles"].values() for o in v["options"] if o["window"] == "hold"}
    assert reserves, "fixture needs a reserve"
    order = draft_order("blue")
    steps, used = [], set(locked)
    pool = [c for c in champs if c not in locked and c not in reserves]
    while order[len(steps)] != ("pick", "b"):
        a, sd = order[len(steps)]
        c = next(c for c in pool if c not in used)
        used.add(c)
        steps.append({"action": a, "side": SIDE[sd], "champion": c})
    out = core.draft({"blue_team": me, "red_team": opp, "my_side": "blue", "draft": steps, "locked": locked})
    assert {r["champion"] for r in out["recommendations"]} & reserves


def test_spending_a_reserve_early_is_explained(core, monkeypatch):
    """Early game with the plan holding every option back: the board falls back to a reserve and says what that costs."""
    me, opp = _pair(core)
    real = core.series_plan

    def all_held(body):
        plan = real(body)
        for v in plan["roles"].values():
            for o in v["options"]:
                o["window"] = "hold"
        plan["roles"]["top"]["options"] += [{"champion": c, "window": "hold"} for c in core.model.cidx]  # no champion is free
        return plan
    monkeypatch.setattr(core, "series_plan", all_held)
    steps, _ = _draft_until_my_last_pick(core)
    out = core.draft({"blue_team": me, "red_team": opp, "my_side": "blue", "draft": steps, "locked": []})
    assert out["next"]["action"] == "pick" and out["recommendations"]
    assert "reserve" in out["note"]


NODE_UI = r"""
const fs = require('fs'), vm = require('vm');
const html = fs.readFileSync('web/index.html', 'utf8');
const js = html.slice(html.indexOf('<script>') + 8, html.lastIndexOf('</script>'));
const els = {}, saves = [];
const el = s => els[s] || (els[s] = {value: 'x', options: [{value: 'x'}, {value: 'y'}], dataset: {}, classList: {add() {}, remove() {}}, textContent: '', innerHTML: '', click() {}});
const META = {source: 'test', games: 1, first_date: 'a', last_date: 'b', teams: [{id: 'x', name: 'X', games: 1}, {id: 'y', name: 'Y', games: 1}],
  draft_order: [], champions: [], roles: {}};
const pending = [];
const ctx = {URLSearchParams, document: {querySelector: el, querySelectorAll: () => []},
  fetch: url => new Promise(res => { if (String(url).includes('/api/meta')) res({json: async () => META}); else pending.push({url: String(url), res}); }),
  localStorage: {getItem: () => null, setItem: (k, v) => saves.push(v)}, location: {hash: ''}, confirm: () => ctx.answer};
vm.createContext(ctx);
vm.runInContext(js, ctx);
const tick = () => new Promise(r => setTimeout(r, 5));
const reply = (i, body) => pending[i].res({json: async () => body});
const run = s => vm.runInContext(s, ctx);
(async () => {
  await tick(); await tick();
  const out = {};
  // late answers never overwrite a newer request: plan, then Scout
  pending.length = 0;
  el('#p_me').value = 'x'; el('#p_opp').value = 'y'; run('plan()');
  el('#p_opp').value = 'x'; run('plan()');
  reply(0, {}); await tick();
  out.plan = el('#p_out').textContent;
  pending.length = 0;
  el('#s_n').value = '40'; run('scout()'); el('#s_n').value = '10'; run('scout()');
  reply(1, {error: 'new'}); await tick(); reply(0, {error: 'old'}); await tick();
  out.scout = el('#s_out').textContent;
  // destructive controls
  Object.assign(ctx, {answer: false});
  run("ST.draft=[{action:'ban',side:'blue',champion:'A'}];ST.locked=['B'];ST.games=[20]");
  el('#d_series').onclick(); out.cancelled = run('ST.draft.length+ST.locked.length+ST.games.length');
  el('#d_me').value = 'red'; el('#d_me').onchange(); out.perspective = run('ST.draft.length+ST.locked.length');
  ctx.answer = true; const before = saves.length;
  el('#d_series').onclick(); out.confirmed = run('ST.draft.length+ST.locked.length+ST.games.length'); out.saved = saves.length > before;
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""


def test_late_answers_and_destructive_controls_in_the_real_page_script():
    import shutil
    if not shutil.which("node"):
        pytest.skip("node not installed")
    out = json.loads(subprocess.run(["node", "-e", NODE_UI], capture_output=True, text=True, check=True).stdout)
    assert out["plan"] == "Choose two different teams."  # an older plan answer must not replace the warning
    assert out["scout"] == "new"  # the last Scout request wins
    assert out["cancelled"] == 3  # cancelling New series keeps everything
    assert out["perspective"] == 2  # changing "We are" keeps the draft and locks
    assert out["confirmed"] == 0 and out["saved"]  # confirming clears and saves


def _all_held(core, monkeypatch):
    real = core.series_plan

    def held(body):
        plan = real(body)
        for v in plan["roles"].values():
            for o in v["options"]:
                o["window"] = "hold"
        plan["roles"]["top"]["options"] += [{"champion": c, "window": "hold"} for c in core.model.cidx]
        return plan
    monkeypatch.setattr(core, "series_plan", held)


def test_no_reserve_notice_when_the_fallback_finds_nothing(core, monkeypatch):
    from warroom import recommend as R
    me, opp = _pair(core)
    _all_held(core, monkeypatch)
    monkeypatch.setattr(R, "recommend_picks", lambda *a, **k: [])
    steps, _ = _draft_until_my_last_pick(core)
    out = core.draft({"blue_team": me, "red_team": opp, "my_side": "blue", "draft": steps, "locked": []})
    assert not out["recommendations"] and "reserve" not in (out["note"] or "")


def test_role_conflict_and_reserve_notices_both_show(core, monkeypatch):
    me, opp = _pair(core)
    _all_held(core, monkeypatch)
    steps, _ = _draft_until_my_last_pick(core)
    mine = [s for s in steps if s["action"] == "pick" and s["side"] == "blue"]
    for n, s in enumerate(mine[:2]):
        s["role"], s["role_seq"] = "mid", n + 1
    out = core.draft({"blue_team": me, "red_team": opp, "my_side": "blue", "draft": steps, "locked": []})
    assert out["displaced"] and "same role" in out["note"] and "reserve" in out["note"]


def test_shared_pycharm_serve_configuration_runs_the_module():
    import xml.etree.ElementTree as ET
    root = Path(__file__).resolve().parent.parent
    o = {e.get("name"): e.get("value") for e in ET.parse(root / ".idea/runConfigurations/Serve_War_Room.xml").iter("option")}
    # in module mode PyCharm runs `python -m SCRIPT_NAME PARAMETERS`
    assert o["MODULE_MODE"] == "true" and o["SCRIPT_NAME"] == "warroom.cli" and o["PARAMETERS"] == "serve"
    d = {e.get("name"): e.get("value") for e in ET.parse(root / ".idea/runConfigurations/Serve_War_Room_Demo.xml").iter("option")}
    assert d["MODULE_NAME"] == "warroom.cli" and d["PARAMETERS"] == "serve --demo"


def test_video_voice_and_captions_do_not_name_the_game():
    root = Path(__file__).resolve().parent.parent / "docs" / "video"
    for f in ("narration.py", "captions.srt"):
        assert "League of Legends" not in (root / f).read_text(), f  # the video rule bans third-party trademarks


def test_warroom_http_defaults_resolve_on_real_cache_names():
    """The shipped defaults must name teams the way the real cache does (no sponsor suffix) and cover every endpoint."""
    text = (Path(__file__).resolve().parent.parent / "warroom.http").read_text()
    assert "Cloud9 Kia" not in text and "@me = Cloud9\n" in text
    for ep in ("meta", "scout", "plan", "series", "draft", "pool", "backtest"):
        assert f"/api/{ep}" in text, ep


def test_warroom_http_file_requests_all_succeed(core):
    """Every request in warroom.http runs against the real handler (synthetic team names swapped in)."""
    import re
    import threading
    import urllib.parse
    import urllib.request
    from http.server import ThreadingHTTPServer

    from warroom.app import make_handler
    text = (Path(__file__).resolve().parent.parent / "warroom.http").read_text()
    names = {t["name"]: t["id"] for t in core.meta()["teams"]}
    swap = {"Cloud9": next(iter(names)), "Karmine Corp": list(names)[1]}
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(core))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        variables = dict(re.findall(r"^@(\w+) = (.*)$", text, re.M))
        variables["host"] = f"http://127.0.0.1:{srv.server_port}"
        variables.update({k: swap.get(v, v) for k, v in variables.items() if k != "host"})
        blocks = [b for b in text.split("\n###")[1:]]
        assert len(blocks) == 7
        for b in blocks:
            for k, v in variables.items():
                b = b.replace("{{" + k + "}}", v)
            lines = b.strip().splitlines()[1:]
            method, url = lines[0].split(" ", 1)
            url = urllib.parse.quote(url, safe=":/?&=")
            body = "\n".join(lines[3:]).encode() if method == "POST" else None
            req = urllib.request.Request(url, data=body, method=method, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req) as r:
                assert r.status == 200, b
                assert isinstance(json.loads(r.read()), (dict, list))
    finally:
        srv.shutdown()


def test_macro_small_sample_is_a_lead_not_a_weakness(records, monkeypatch):
    from warroom import recommend as R
    team = records[0]["blue"]["team_id"]
    base = R.macro(records, team)
    def fake(k, n):
        lo, hi = __import__("warroom.stats", fromlist=["x"]).wilson(k, n)
        return {**base, "first_grub": {"k": k, "n": n, "p": k / n, "lo": lo, "hi": hi, "median_time_s": 400}}
    def grub(k, n):
        monkeypatch.setattr(R, "macro", lambda *a, **kw: fake(k, n))
        return [i for i in R.insights(records, team) if i["head"].startswith("First Void Grubs")][0]
    weak = grub(15, 40)  # interval 24%-53% still holds an even split
    assert weak["tag"] == "lead" and "weak spot" not in weak["tag"] and "Small sample" in weak["text"]
    assert grub(10, 40)["tag"] == "weak spot"  # interval 14%-40%, clearly under half
    assert grub(30, 40)["tag"] == "contest"


# ---- played-series loader ----
def test_series_list_carries_recorded_first_selection_and_date(records, core):
    from warroom.fearless import series_index
    ix = series_index(records)
    starts = [x for x in core.series_list() if not x.get("synthetic")]
    for x in starts:
        r = ix[x["series_id"]][x["game"] - 1]
        assert x["first_selection"] == next(d["side"] for d in r["draft"] if d["action"] == "pick")
        assert x["date"] == r["date"][:10] and x["event"] == r["event"]


def test_series_list_opens_at_game_three_with_earlier_picks_locked(records, core):
    from warroom.fearless import picks_of, series_index
    starts = [x for x in core.series_list() if not x.get("synthetic")]
    assert starts and all(x["game"] >= 3 for x in starts)
    ix = series_index(records)
    for x in starts[:10]:
        g = ix[x["series_id"]]
        assert x["locked"] == [c for r in g[:x["game"] - 1] for c in picks_of(r)]
        assert len(x["locked"]) == 10 * (x["game"] - 1) and len(set(x["locked"])) == len(x["locked"])
        assert (x["blue"], x["red"]) == (g[x["game"] - 1]["blue"]["team_id"], g[x["game"] - 1]["red"]["team_id"])
        # the board accepts these locks as they are
        out = core.draft({"blue_team": x["blue"], "red_team": x["red"], "my_side": "blue", "draft": [], "locked": x["locked"]})
        assert out["next"]["action"] == "ban"


def test_series_endpoint_and_board_selector(core):
    import threading
    from http.client import HTTPConnection
    from http.server import ThreadingHTTPServer
    from warroom.app import make_handler
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(core))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        c = HTTPConnection("127.0.0.1", srv.server_port)
        c.request("GET", "/api/series")
        got = json.loads(c.getresponse().read())
    finally:
        srv.shutdown()
    assert got == core.series_list()
    html = (Path(__file__).resolve().parent.parent / "web" / "index.html").read_text()
    assert 'id="d_load"' in html and "ST.games=Array(x.game-1).fill(20)" in html


def test_best_of_three_decider_has_one_game_left(records, core):
    starts = core.series_list()
    real = [x for x in starts if not x.get("synthetic")]
    assert real and all(x["best_of"] == 3 for x in real)  # synthetic data is all best-of-three
    a, b = real[0]["blue"], real[0]["red"]
    plan = core.series_plan({"my_team": a, "opp_team": b, "locked": real[0]["locked"], "best_of": 3})
    assert plan["games_left"] == 1 and plan["best_of"] == 3
    assert core.series_plan({"my_team": a, "opp_team": b, "locked": real[0]["locked"]})["games_left"] == 3


def test_series_best_of_from_results():
    from warroom.fearless import series_best_of
    g = lambda w: {"blue": {"team_id": "A"}, "red": {"team_id": "B"}, "winner_side": w}
    assert series_best_of([g("blue"), g("red"), g("blue")]) == 3
    assert series_best_of([g("blue"), g("blue"), g("blue")]) == 5
    assert series_best_of([g("blue"), g("red"), g("blue"), g("red")]) == 5


def test_synthetic_game5_has_forty_locks(core):
    x = core.series_list()[-1]
    assert x["synthetic"] and x["game"] == 5 and x["best_of"] == 5 and len(x["locked"]) == 40
    plan = core.series_plan({"my_team": x["blue"], "opp_team": x["red"], "locked": x["locked"], "played": 4})
    assert plan["games_left"] == 1
    assert not set(x["locked"]) & {o["champion"] for v in plan["roles"].values() for o in v["options"]}


def test_best_of_three_ends_at_three_games_and_is_sent_to_the_api():
    assert _js("[seriesOver(1,3),seriesOver(2,3),seriesOver(3,5),seriesOver(4,5)]") == [False, True, False, True]
    html = (Path(__file__).resolve().parent.parent / "web" / "index.html").read_text()
    assert "best_of:same?ST.bo:5" in html and "best_of:ST.bo" in html and "Bo3" in html and "up to ${left}" in html


def test_series_starts_carry_winners_and_the_replay_cutoff(records):
    from warroom.fearless import series_starts
    starts = series_starts(records)
    assert starts and all(len(x["winners"]) == x["game"] - 1 and x["as_of"].startswith(x["date"]) for x in starts)


def test_board_closes_a_finished_series_and_resets_the_format():
    html = (Path(__file__).resolve().parent.parent / "web" / "index.html").read_text()
    assert 'id="d_win"' in html and "ST.won.push" in html and "Series over" in html
    assert "ST.won=[];ST.asof=null;ST.bo=5;refresh()" in html  # a new matchup is a best of five again, without winners or a cutoff


def test_series_over_when_a_team_has_the_majority_of_wins():
    import shutil
    if not shutil.which("node"):
        pytest.skip("needs node")
    html = (Path(__file__).resolve().parent.parent / "web" / "index.html").read_text()
    helpers = "\n".join(l for l in html.splitlines() if l.startswith(("const wins=", "const won=")))
    run = lambda won, bo: json.loads(subprocess.run(["node", "-e", f"const ST={{won:{json.dumps(won)},bo:{bo}}};\n{helpers}\nconsole.log(JSON.stringify(won().over))"],
                                                   capture_output=True, text=True, check=True).stdout)
    assert run(["a", "a", "a"], 5) and not run(["a", "a", "b"], 5) and run(["a", "b", "a"], 3) and not run(["a", "b"], 3)
    assert not run([None, None, None], 5)  # unknown winners never close a series


def test_series_starts_carry_winners_and_the_replay_cutoff(records):
    from warroom.fearless import series_starts
    starts = series_starts(records)
    assert starts and all(len(x["winners"]) == x["game"] - 1 and x["as_of"].startswith(x["date"]) for x in starts)


def test_board_closes_a_finished_series_and_resets_the_format():
    html = (Path(__file__).resolve().parent.parent / "web" / "index.html").read_text()
    assert 'id="d_win"' in html and "ST.won.push" in html and "Series over" in html
    assert "ST.won=[];ST.asof=null;ST.bo=5;refresh()" in html  # a new matchup is a best of five again, without winners or a cutoff


def test_series_over_when_a_team_has_the_majority_of_wins():
    import shutil
    if not shutil.which("node"):
        pytest.skip("needs node")
    html = (Path(__file__).resolve().parent.parent / "web" / "index.html").read_text()
    helpers = "\n".join(l for l in html.splitlines() if l.startswith(("const wins=", "const won=")))
    run = lambda w, bo: json.loads(subprocess.run(["node", "-e", f"const ST={{won:{json.dumps(w)},bo:{bo}}};\n{helpers}\nconsole.log(JSON.stringify(won().over))"],
                                                  capture_output=True, text=True, check=True).stdout)
    assert run(["a", "a", "a"], 5) and not run(["a", "a", "b"], 5) and run(["a", "b", "a"], 3) and not run(["a", "b"], 3)
    assert not run([None, None, None], 5)  # unknown winners never close a series
