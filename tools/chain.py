"""Start the next collection or planning run at the end of each one, so the system does not depend on GitHub's
scheduler (which, on a free repository, sometimes skips scheduled runs for a day).

Called as the last step of collect.yml and daily.yml:

  * a plan older than 3 h 45 min      -> start daily.yml (plans), which listens to AIS first;
  * otherwise                          -> start collect.yml again;
  * a collection or planning run is already queued or running (other than this one) -> do nothing;
  * this run lasted under 5 minutes (it failed early) -> do nothing, so a broken run cannot loop quickly;
    the hourly health check and the cron schedules restart the chain later.

It also starts the health check when the last one is more than 50 minutes old: GitHub does not fire health.yml's
"after every run" trigger for runs that a workflow started, which since v6.7.2 is nearly all of them.

Both workflows share the concurrency group "collect", so only one runs at a time. Stop the chain by setting the
repository variable PORTFLOW_CHAIN to "off" (Settings > Secrets and variables > Actions > Variables).

    python tools/chain.py --store store [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional, Tuple

PLAN_EVERY_H = 3.75
MIN_RUN_S = 300
HEALTH_EVERY_MIN = 50
WORKFLOWS = ("collect.yml", "daily.yml")
WAITING = ("queued", "in_progress", "waiting", "pending", "requested")


def gh(*args: str) -> Tuple[int, str]:
    p = subprocess.run(["gh", *args], capture_output=True, text=True)
    return p.returncode, (p.stdout or p.stderr).strip()


def plan_age_h(store: Path, now: datetime) -> Optional[float]:
    try:
        t = json.loads((store / "hamburg" / "tower.json").read_text(encoding="utf-8"))["generated_utc"]
        return (now - datetime.fromisoformat(str(t).replace("Z", "+00:00"))).total_seconds() / 3600.0
    except (OSError, ValueError, KeyError, TypeError):
        return None


def health_due(store: Path, now: datetime) -> bool:
    try:
        t = json.loads((store / "status.json").read_text(encoding="utf-8"))["checked_utc"]
        return (now - datetime.fromisoformat(str(t).replace("Z", "+00:00"))).total_seconds() / 60.0 > HEALTH_EVERY_MIN
    except (OSError, ValueError, KeyError, TypeError):
        return True


def others_waiting(run_gh: Callable[..., Tuple[int, str]], self_id: str) -> Optional[bool]:
    """True if another collection or planning run is queued or running; None if GitHub could not be asked."""
    for wf in WORKFLOWS:
        code, out = run_gh("run", "list", "--workflow", wf, "--limit", "10", "--json", "databaseId,status")
        if code != 0:
            return None
        try:
            runs = json.loads(out or "[]")
        except ValueError:
            return None
        if any(str(r.get("databaseId")) != self_id and r.get("status") in WAITING for r in runs):
            return True
    return False


def decide(age_h: Optional[float], ran_s: float, waiting: Optional[bool]) -> Optional[str]:
    """Which workflow to start next, or None."""
    if ran_s < MIN_RUN_S or waiting is None or waiting:
        return None
    return "daily.yml" if age_h is None or age_h >= PLAN_EVERY_H else "collect.yml"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--store", default="store")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    now = datetime.now(timezone.utc)
    if health_due(Path(a.store), now):
        code, out = (0, "dry run") if a.dry_run else gh("workflow", "run", "health.yml", "--ref", "main")
        print(f"chain: {'started' if code == 0 else 'could not start'} health.yml {out[:200]}")
    if os.environ.get("PORTFLOW_CHAIN", "").lower() == "off":
        print("chain: switched off by the PORTFLOW_CHAIN variable")
        return 0
    started = float(os.environ.get("RUN_STARTED_S") or time.time())
    ran_s, age = time.time() - started, plan_age_h(Path(a.store), now)
    waiting = others_waiting(gh, os.environ.get("GITHUB_RUN_ID", ""))
    nxt = decide(age, ran_s, waiting)
    why = f"this run took {ran_s / 60:.1f} min; plan {'missing' if age is None else f'{age:.1f} h old'}; other run waiting: {waiting}"
    if nxt is None:
        print(f"chain: not starting another run ({why})")
        return 0
    if a.dry_run:
        print(f"chain: would start {nxt} ({why})")
        return 0
    code, out = gh("workflow", "run", nxt, "--ref", "main")
    print(f"chain: {'started' if code == 0 else 'could not start'} {nxt} ({why}) {out[:200]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
