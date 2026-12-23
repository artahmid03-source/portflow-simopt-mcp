"""Is the AIS feed actually delivering Hamburg? A collection run can succeed (connected, no errors) and still hear
nothing near the port: AISStream's coverage of the lower Elbe drops out now and then (19-20, 22 and 23 Dec 2026).
Read by the planner (sites/hamburg.py) and the health check (tools/health.py). Standard library only.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

MIN_NEAR_MSGS = 100        # a normal 8-12 minute run hears 1,000-2,500 messages near Hamburg


def feed_state(site_dir: Path, now: datetime) -> Optional[Dict[str, Any]]:
    """{silent, last_heard_utc, silent_h}: silent when the latest run up to `now` heard (almost) nothing near the port.
    None when no run is recorded."""
    f = site_dir / "runs.jsonl"
    if not f.exists():
        return None
    latest = heard = None
    for line in reversed(f.read_text(encoding="utf-8").splitlines()):
        try:
            r = json.loads(line)
            end = datetime.fromisoformat(r["t_end"].replace("Z", "+00:00"))
        except (ValueError, KeyError):
            continue
        if end > now:
            continue
        latest = latest or r
        if (r.get("near_msgs") or 0) >= MIN_NEAR_MSGS:
            heard = end
            break
    if latest is None:
        return None
    return {"silent": (latest.get("near_msgs") or 0) < MIN_NEAR_MSGS, "last_heard_utc": heard.strftime("%Y-%m-%dT%H:%MZ") if heard else None,
            "silent_h": round((now - heard).total_seconds() / 3600.0, 1) if heard else None}
