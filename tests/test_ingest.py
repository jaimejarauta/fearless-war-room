from pathlib import Path

import pytest

from warroom import ingest, synth
from warroom.feed import read_jsonl_zst


def test_feed_roundtrip(tmp_path):
    synth.generate(tmp_path, n_series=2)
    f = next((tmp_path / "lol").glob("*.zst"))
    envs = list(read_jsonl_zst(f))
    assert envs and envs[0]["sequenceNumber"] == 1


def test_records_have_full_draft(records):
    assert len(records) >= 80
    for r in records:
        assert len(r["draft"]) == 20
        assert sum(1 for d in r["draft"] if d["action"] == "pick") == 10
        assert r["winner_side"] in ("blue", "red")
        assert len(r["players"]["blue"]) == 5


def test_draft_follows_event_order(records):
    r = records[0]
    assert [d["seq"] for d in r["draft"]] == sorted(d["seq"] for d in r["draft"])


def test_objectives_have_times_and_sides(records):
    objs = [o for r in records for o in r["objectives"]]
    assert objs and all(o["side"] in ("blue", "red") and o["t"] > 0 for o in objs)


def test_rolled_back_game_dropped(tmp_path):
    import json
    synth.generate(tmp_path, n_series=1)
    f = next((tmp_path / "lol").glob("*.zst"))
    lines = list(read_jsonl_zst(f))
    gid = lines[0]["events"][0]["seriesState"]["games"][0]["id"]
    rb = {"id": "x", "correlationId": "c", "occurredAt": lines[-1]["occurredAt"], "seriesId": "1000",
          "sequenceNumber": 9999, "events": [{"id": "z", "type": "series-!started-game", "actor": {"type": "series", "id": "1000"},
                                               "action": "!started", "target": {"type": "game", "id": gid},
                                               "seriesState": {"games": [{"id": gid}]}, "includesFullState": False}]}
    scanned = ingest.scan_feed(f)
    assert gid in scanned
    from warroom.synth import _write_zst
    _write_zst(f, "\n".join(json.dumps(x) for x in lines + [rb]) + "\n")
    assert gid not in ingest.scan_feed(f)


def test_assign_roles_recovers_true_roles_from_mostly_ordered_rosters():
    """Roster order is right in most games and scrambled in some: true roles must be recovered everywhere."""
    import random
    truth = {"Gnar": "top", "Vi": "jng", "Ahri": "mid", "Jhin": "bot", "Rell": "sup"}
    rnd = random.Random(1)
    games = []
    for i in range(40):
        order = list(truth)  # already in top, jng, mid, bot, sup order
        if i % 5 == 0:  # 20% of games scrambled, like Team Liquid's roster rows
            rnd.shuffle(order)
        pls = [{"role": ingest.ROLES[k], "player": f"p{c}", "player_id": c, "champion": c} for k, c in enumerate(order)]
        games.append({"players": {"blue": pls, "red": [dict(p) for p in pls]}})
    ingest.assign_roles(games)
    for g in games:
        for side in ("blue", "red"):
            assert {p["champion"]: p["role"] for p in g["players"][side]} == truth


def test_a_team_with_always_scrambled_roster_rows_is_fixed_by_the_others():
    """One team's roster rows are always rotated; two others list theirs in order. The scrambled team's own
    labels must not teach the player history, so every team ends with the true roles."""
    truth = {"Gnar": "top", "Vi": "jng", "Ahri": "mid", "Jhin": "bot", "Rell": "sup"}
    champs = list(truth)

    def team(tag, shift):
        order = champs[shift:] + champs[:shift]
        return [{"role": ingest.ROLES[k], "player": f"{tag}{c}", "player_id": f"{tag}{c}", "champion": c} for k, c in enumerate(order)]
    games = [{"players": {"blue": team("a", 0), "red": team("b", 0)}} for _ in range(20)]
    games += [{"players": {"blue": team("c", 2), "red": team("a", 0)}} for _ in range(20)]
    ingest.assign_roles(games)
    for g in games:
        for side in ("blue", "red"):
            assert {p["champion"]: p["role"] for p in g["players"][side]} == truth


def test_flex_champion_takes_the_role_of_the_player_who_picked_it():
    """Aug 1 shape: Corki is usually a support pick in the data, but Thanatos (always top) took it."""
    names = ["Thanatos", "Blaber", "APA", "Zven", "Vulcan"]

    def team(swap):
        champs = ["Ornn", "Vi", "Ahri", "Jhin", "Corki"]  # Corki is a support in the history
        if swap:
            champs[0], champs[4] = "Corki", "Rell"
        return [{"role": ingest.ROLES[k], "player": n, "player_id": n, "champion": champs[k]} for k, n in enumerate(names)]
    games = [{"players": {"blue": team(False), "red": team(False)}} for _ in range(30)]
    last = {"players": {"blue": team(True), "red": team(False)}}
    ingest.assign_roles(games + [last])
    by = {p["champion"]: p["role"] for p in last["players"]["blue"]}
    assert by["Corki"] == "top" and by["Rell"] == "sup"


CACHE = Path(__file__).resolve().parent.parent / "cache" / "records.jsonl"
needs_cache = pytest.mark.skipif(not CACHE.exists(), reason="needs the git-ignored real-data cache")


@needs_cache
def test_cached_aug1_corki_is_labelled_by_player_role():
    g = next(r for r in ingest.load(CACHE) if r["game_id"] == "9619cd50-2f99-4298-aa98-8f8ab72f166d")
    side = "blue" if g["blue"]["name"].startswith("Cloud9") else "red"
    by = {p["champion"]: p["role"] for p in g["players"][side]}
    assert by["Corki"] == "top" and by["Camille"] == "sup"


def test_nameless_draft_entries_do_not_crash_the_brief(records, tmp_path):
    """Codex-style fixture: a pick and a ban with champion None in the cache must not break scouting or the brief."""
    from warroom.app import Core
    from warroom.brief import brief, brief_html
    recs = [dict(r, draft=[dict(d) for d in r["draft"]]) for r in records]
    for r in recs[:30]:
        r["draft"][0]["champion"] = None
        r["draft"][6]["champion"] = None
    p = tmp_path / "r.jsonl"
    ingest.save(recs, p)
    core = Core(ingest.load(p), source="test")
    t = core.meta()["teams"]
    assert brief(core, t[0]["id"], t[1]["id"]) and brief_html(core, t[0]["id"], t[1]["id"])


def test_herald_readings_survive_past_ten_minutes(records):
    """Herald is slain after 14:00. The ingest used to keep positions for ten minutes only, so no Herald reading existed."""
    from warroom import scout as S
    assert max(t for r in records for side in r["jng_pos"].values() for t, *_ in side) > 600
    herald = [S.jungle(records, tid)["first_objective"]["herald"]["readings"] for tid in S.team_ids(records)]
    assert sum(herald) > 0


def test_synthetic_champions_keep_one_role(records):
    seen = {}
    for r in records:
        for side in ("blue", "red"):
            for p in r["players"][side]:
                assert seen.setdefault(p["champion"], p["role"]) == p["role"], p["champion"]


def test_synthetic_role_pools_split_the_champion_list():
    flat = [c for p in synth.ROLE_POOLS for c in p]
    assert sorted(flat) == sorted(synth.CHAMPS)
