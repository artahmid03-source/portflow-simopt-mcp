"""The run chain: plan when the plan is old, otherwise collect again; never twice, never after an early failure."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools")]
import chain  # noqa: E402

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)


def test_decide():
    assert chain.decide(1.0, 720, False) == "collect.yml"
    assert chain.decide(4.0, 720, False) == "daily.yml"
    assert chain.decide(None, 720, False) == "daily.yml"          # no plan yet: make one
    assert chain.decide(1.0, 60, False) is None                   # failed early: do not loop
    assert chain.decide(1.0, 720, True) is None                   # another run already queued
    assert chain.decide(1.0, 720, None) is None                   # GitHub could not be asked


def test_plan_age(tmp_path):
    (tmp_path / "hamburg").mkdir()
    (tmp_path / "hamburg" / "tower.json").write_text(json.dumps({"generated_utc": (NOW - timedelta(hours=2)).isoformat()}))
    assert abs(chain.plan_age_h(tmp_path, NOW) - 2.0) < 1e-6
    assert chain.plan_age_h(tmp_path / "missing", NOW) is None


def test_others_waiting_ignores_this_run():
    def gh(*a):
        wf = a[a.index("--workflow") + 1]
        return 0, json.dumps([{"databaseId": 7, "status": "in_progress"}] if wf == "collect.yml" else [{"databaseId": 3, "status": "completed"}])
    assert chain.others_waiting(gh, "7") is False                 # the only running one is this run
    assert chain.others_waiting(gh, "8") is True
    assert chain.others_waiting(lambda *a: (1, "no token"), "7") is None


def test_health_check_is_started_when_the_last_one_is_old(tmp_path):
    assert chain.health_due(tmp_path, NOW)                        # never checked
    for minutes, due in ((20, False), (75, True)):
        (tmp_path / "status.json").write_text(json.dumps({"checked_utc": (NOW - timedelta(minutes=minutes)).isoformat()}))
        assert chain.health_due(tmp_path, NOW) is due
