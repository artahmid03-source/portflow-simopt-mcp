"""v6.8: when AIS goes silent, ships the port's list had due are presumed alongside; the backtest scores arrival
times apart from the waiting a plan adds."""
import json
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "sites"), str(ROOT)]
import ais_feed  # noqa: E402
import hamburg as hh  # noqa: E402
import run_backtest  # noqa: E402

NOW = datetime(2026, 11, 15, 14, 30, tzinfo=timezone.utc)
Z = "%Y-%m-%dT%H:%MZ"


def _store(tmp: Path, silent_h: float) -> Path:
    shutil.copytree(ROOT / "tests" / "fixtures_hamburg_store", tmp / "s")
    d = tmp / "s" / "hamburg"
    heard = NOW - timedelta(hours=silent_h)
    rows = [{"t_end": heard.strftime(Z), "near_msgs": 1500}] + ([{"t_end": (NOW - timedelta(minutes=5)).strftime(Z), "near_msgs": 0}] if silent_h else [])
    (d / "runs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (d / "expected").mkdir(exist_ok=True)
    ship = {"name": "Testship One", "imo": 1, "terminal": "CTB", "berth": "HHLA-CTB", "length_m": 200.0, "beam_m": 30.0, "draught_m": 10.0, "teu": 2500}
    first = {"fetched_utc": (NOW - timedelta(hours=8)).strftime(Z), "ships": [dict(ship, time_utc=(NOW - timedelta(hours=2)).strftime(Z)),
             dict(ship, name="Late One", time_utc=(NOW - timedelta(hours=1)).strftime(Z))]}
    second = {"fetched_utc": (NOW - timedelta(hours=1)).strftime(Z), "ships": [dict(ship, name="Late One", time_utc=(NOW + timedelta(hours=9)).strftime(Z))]}
    for doc in (first, second):
        (d / "expected" / (doc["fetched_utc"].replace(":", "") + ".json")).write_text(json.dumps(doc))
    (d / "expected" / "latest.json").write_text(json.dumps(second))
    return tmp / "s"


def test_ships_due_during_the_silence_are_presumed_alongside(tmp_path):
    lv = hh.build_live(_store(tmp_path, 5.0), NOW)
    assert lv["ais_feed"]["silent"] and lv["ais_feed"]["silent_h"] == 5.0 and "no AIS from Hamburg since" in lv["what_is_live"]
    o = next(o for o in lv["fixed_occupants"] if o["name"] == "TESTSHIP ONE")
    assert o["presumed"] and o["terminal"] == "CTB" and hh.locate(o["lat"], o["lon"])[0] == o["quay"]
    for p in lv["fixed_occupants"]:                                      # it takes a free stretch of quay
        if p is not o and p["quay"] == o["quay"]:
            assert o["berth_start_m"] + 200 + 30 <= p["berth_start_m"] or p["berth_start_m"] + p["loa_m"] + 30 <= o["berth_start_m"]
    assert "TESTSHIP ONE" not in {v["name"] for v in lv["vessels"]}
    assert "LATE ONE" in {v["name"] for v in lv["vessels"]}               # the port moved it to a later time: still inbound


def test_nothing_is_presumed_while_the_feed_works(tmp_path):
    lv = hh.build_live(_store(tmp_path, 0.0), NOW)
    assert not lv["ais_feed"]["silent"] and not any(o.get("presumed") for o in lv["fixed_occupants"])
    assert ais_feed.feed_state(tmp_path / "none", NOW) is None


def test_backtest_scores_the_arrival_time_apart_from_the_wait(tmp_path):
    d = tmp_path / "hamburg"
    (d / "plans").mkdir(parents=True)
    (d / "positions").mkdir()
    # due alongside 12:00 (ETA 06:00 + 6 h passage), the plan holds it until 20:00, it really berthed at 13:00
    (d / "plans" / "2026-11-15T04.json").write_text(json.dumps({"generated_utc": "2026-11-15T04:00:00+00:00", "rows": [
        {"vessel_id": "A", "mmsi": 1, "terminal": "CTA", "terminal_basis": "port's expected-vessel list: HHLA-CTA", "berth_start_m": 0,
         "eta_utc": "2026-11-15T06:00Z", "berth_start_utc": "2026-11-15T20:00Z", "depart_utc": "2026-11-16T20:00Z"}]}))
    (d / "positions" / "2026-11-15.jsonl").write_text(json.dumps({"t": "2026-11-15T13:00:00Z", "mmsi": 1, "lat": 53.5027, "lon": 9.93797, "sog": 0, "zone": "PORT"}) + "\n")
    doc = run_backtest.run(tmp_path, datetime(2026, 11, 17, tzinfo=timezone.utc))
    assert doc["plan"]["mae_h"] == 7.0 and doc["arrival_input"]["port_list"]["mae_h"] == 1.0 and doc["plan_wait_mean_h"] == 8.0
    assert doc["arrival_input"]["ais_eta"]["n"] == 0


def test_release_estimates_come_from_observed_stays():
    big = [40.0, 60.0, 70.0, 75.0, 80.0, 85.0, 90.0, 100.0]
    left, basis = hh.hours_left({2: big}, 400.0, 50.0, 48.0)
    assert left == 30.0 and "observed stays" in basis                      # median of the stays longer than 50 h, minus 50
    assert hh.hours_left({}, 400.0, 10.0, 48.0) == (38.0, "crane work estimate")
    assert hh.hours_left({2: big}, 400.0, 120.0, 48.0)[0] == 30.0          # longer than anything seen: not "leaves in an hour"


def test_many_ships_leaving_together_still_gives_a_plan():
    """More than eight moored ships estimated to leave in the same hours used to break the pilot limit: no plan at all."""
    import chattogram_nct as nct
    lv = hh.build_live(ROOT / "tests" / "fixtures_hamburg_store", NOW)
    x = hh.QUAYS["CTA"]["axis_lo"]
    lv = dict(lv, fixed_occupants=[{"name": f"F{i}", "loa_m": 100.0, "beam_m": 15.0, "berth_start_m": x + 130 * i, "release_hr": 2, "quay": "CTA"} for i in range(11)])
    assert nct.run_nct_benders(lv, cfg=hh.HAM, rules=hh, sim_replications=2)["schedule"]


def test_a_ship_without_a_window_does_not_sink_the_plan(tmp_path):
    s = _store(tmp_path, 0.0)
    f = s / "hamburg" / "latest.json"
    d = json.loads(f.read_text())
    start = (NOW - timedelta(hours=2)).replace(minute=0)
    d["wind"] = {"hourly_utc_start": start.strftime("%Y-%m-%dT%H:%M:%SZ"), "speed_ms": [20.0] * 140}
    f.write_text(json.dumps(d))
    lv = hh.build_live(s, NOW)
    assert lv["vessels"] and not any(v["big_ship"] for v in lv["vessels"])
    assert any("too windy" in e["reason"] for e in lv["excluded"])


def test_the_passing_rule_can_be_lifted_for_moored_ships_only():
    lv = {"vessels": [], "fixed_occupants": [{"name": "WIDE MOORED", "beam_m": 61}], "what_is_not_live": "x."}
    vs = [{"id": "A", "beam": 61}, {"id": "B", "beam": 60}]
    pairs = lambda live: {frozenset(p[:2]) for p in hh.meeting_rules(live, vs)}  # noqa: E731
    assert frozenset(("A", "WIDE MOORED")) in pairs(lv)
    relaxed = hh.relax_moored_meeting(lv)
    assert pairs(relaxed) == {frozenset(("A", "B"))} and "not applied to ships already alongside" in relaxed["what_is_not_live"]
