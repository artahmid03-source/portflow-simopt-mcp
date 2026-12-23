# Changelog

## 6.8.1 · 23 Dec 2026 · Screenshots, and a flicker after copilot commands

- README screenshots retaken with v6.8; new picture of the page during an AIS outage.
- For one frame after a copilot command the tide lamp could read "NaN"; fixed.

## 6.8.0 · 23 Dec 2026 · Silent AIS feed, missing quay, and plans that no longer fail

- **Silent feed.** AISStream sent nothing from Hamburg for 27 hours in all on 19-20 Dec, and for some hours on 22 and 23 Dec, while the collector ran on time without errors. `sites/ais_feed.py` detects this; the health check has a new `ais_feed` check (notice at once, failure and an alert issue after 3 h, at most one reminder every 12 h), a plan made on old positions is no longer "ok", and the page shows when ships were last heard, with a banner while the feed is silent.
- **Ships due during the silence.** The port's lists say which ships were due while nothing was heard. They are presumed alongside at their terminal, on a free stretch of quay, and marked as presumed. In the December gaps all seven ships presumed this way were later seen at that terminal.
- **Missing quay.** Burchardkai's Elbe front, where 43 container ships moored between 15 Nov and 23 Dec, was not in the model; a "Parkhafen" segment where no ship ever moored was. Corrected from the AIS moorings, with the short west berth: Burchardkai now measures 2,810 m (the port publishes 2,850 m). The backtest sees 420 quay calls instead of 345.
- **Plans that failed.** Replaying 36 plan times (4-21 Dec), 16 gave no plan at all with v6.7. Causes: more than eight moored ships estimated to leave in the same hours broke the pilot limit; one ship with no tide or wind window sank the whole plan; and the river passing rule was enforced against moored ships' estimated departure times. Now 1 of 36 fails.
- **Departure estimates learned from observed stays.** For ships of 200 m and over, the median remaining stay of ships that size seen on AIS in the last three weeks. On held-out plan times the mean error fell from 27.9 h to 21.0 h for ships of 330 m and over, and the overall bias from +16 h to about +2 h. Feeders keep the crane-work estimate, which did better for them.
- **Backtest split.** A plan is a proposal, not a forecast: it holds ships back for a berth where the port brings them straight in. The arrival times used are now scored apart from that waiting: from the port's list (used since v6.4 for every ship on it) 5.5 h mean and 2.3 h median error; from the ship's own AIS ETA 20 h. The distance between plan and reality itself (about 11 h) did not improve measurably.
- **Health checks again every hour.** GitHub does not fire "after every run" triggers for runs a workflow started, so since v6.7.2 the health check ran only when the cron did. The run chain now starts it when the last one is over 50 minutes old.
- **Known limits.** Large ships really stay about 77 h; the plan assumes about 48 h of crane work for inbound ones, so planned turnaround is optimistic. The learned arrival-time correction is off: with 654 matched ETAs it lowers the error by only 2%, below the 10% it must reach.

## 6.7.2 · 3 Dec 2026 · Runs no longer wait for GitHub's scheduler

GitHub ran the "every 15 minutes" collector and the "every 4 hours" plans far less often than scheduled: on 2-3 Dec there was a 24-hour gap with no collection, no plan and no health check. Each collection or planning run now starts the next one when it ends (`tools/chain.py`): the plans workflow when the plan is 3 h 45 min old, otherwise another collection. It never starts a second run while one is queued or running, and never after a run that failed within 5 minutes, so a broken run cannot loop. The cron schedules and the health workflow stay as a backup that restarts the chain. Setting the repository variable `PORTFLOW_CHAIN` to `off` stops it. New test `tests/test_chain.py`.

## 6.7.1 · 29 Nov 2026 · Copilot fixes

- The built-in command parser reads each part of a sentence on its own. "ANINA is 8 hours late and one quay crane is down" used to give the crane an 8-hour outage (the delay's hours); the crane now gets its own length (24 h by default). A reason after a comma ("fog in the German Bight") no longer delays the same ship twice, and "ANINA and EDITH are 6 hours late" delays both.
- While the server CP-SAT engine solves (up to about a minute on the free host), the log shows "asking the server" at once and "still waiting (15 s, 30 s ...)", instead of staying silent until the answer.
- New test `web/test_copilot.cjs` (9 checks), run in CI.

## 6.7.0 · 24 Nov 2026 · Hamburg only: the live Chattogram tower is retired

The live Chattogram tower had found no ship since 17 Nov: no AIS receiver reaches the Bay of Bengal (a week of listening across Sri Lanka to the South China Sea heard no ship declaring Chattogram), the port authority does not allow automated reading of its due list, and the only carrier schedule API with Chattogram calls (Maersk DCSA) is a 30-day trial, then from USD 1,000 a month. The live system now runs for the Port of Hamburg only.

- Removed: `sites/chattogram_live.py`, `ingest/carrier_schedule.py`, the Chattogram tower page and its saved plan, its fixture, screenshots and tests, its steps in the planning workflow, its checks in the health workflow, the planning API's Chattogram site, the collector's third (Chattogram) connection, the Karnaphuli map in the page bundle, and the hand-entered due list.
- Kept: the NCT model (`sites/chattogram_nct.py`, on which the Hamburg site is built), the 13 Nov 2026 Chattogram snapshot study (`run_nct_pipeline.py`, `nct_control_tower_data.json`, re-run in CI), the MCP tools, and the retired tower's history on the data branch.
- README, case study and Notion page rewritten around the Hamburg tower; the snapshot study is presented as where the method was validated.
- 109 tests; tower page test 29 checks.

## 6.6.0 · 24 Nov 2026 · Operations: fewer failure points, self-healing, alerts

An audit of the live system (runs of 18-24 Nov) found: the collector ran 3-4 times a day instead of every 30 minutes; most runs had AISStream handshake timeouts; a failed port-list download would have skipped saving the AIS data; ships moored between sparse AIS reports were planned as new arrivals, and the backtest scored plans against calls that began before the plan (Hamburg plan error 20 h, of which the "seen moored" group alone was 34 h with a -34 h bias); Chattogram had no automatic source.

- Hamburg: ships heard moored within 48 h stay alongside until their estimated working time ends, then count as sailed; backtest ignores calls that began before the plan.
- Collector: staggered connections, 30 s handshake timeout, jittered backoff, offline time per run; every 15 minutes; the planning run listens for 8 minutes first.
- Workflows: every input step may fail without stopping the run; data is always saved, with a retrying push (`tools/push_store.sh`); the planning API is woken after each plan; workflows are linted in CI.
- Health workflow (`tools/health.py`): freshness of every source, both plans, the API and the pages; `status.json` and a PIPELINE lamp on the tower pages; restarts stale runs; opens and closes a GitHub issue alert; keeps schedules alive.
- Chattogram: carrier port schedule (Maersk DCSA `port-schedules`), active once the `MAERSK_CONSUMER_KEY` secret is set; its status is shown in the empty-queue note and the health report.
- Plan lamp turns amber when the plan is more than 8 hours old.
- 123 tests; tower page test 35 checks.

## 6.5.1 · 22 Nov 2026 · Empty live queues

- When a live run finds no ship (Chattogram since 17 Nov: AIS hears no ship declaring it, the 13 Nov schedule has run out and the due list is not updated), the tower pages show the last plan that had ships (`<site>/tower_last_ok.json`, kept by `run_tower.py`) or the embedded 13 Nov plan, with an information banner that says why, instead of an error-style banner and the old v6.0 snapshot. The lamp reads SAVED PLAN for embedded plans.
- Collector: more spellings of Chattogram matched (BDCTG, BD CTG, CHATTAGRAM), and a running count of destinations declared in the feeder region (`chattogram/destinations_seen.json`) to check the match.
- The planning API re-plans only the plan the page shows (latest run or last good run, matched by its timestamp) and answers 409 otherwise, so the page re-plans in the browser instead of mixing plans.
- 110 tests; tower page test 33 checks.

## 6.5.0 · 16 Nov 2026 · Server engine for the copilot, yard ledger, learned arrival times

- Planning API (`api/app.py`, standard library over the engine): `POST /plan` runs the CP-SAT + yard-simulation Benders loop for a page scenario on that day's data; Dockerfile and Render blueprint. The tower pages use it first when configured and fall back to the in-browser planner.
- Yard ledger across the whole plan with background flows; per-ship slowdown fed back into the planner with a damped fixed-point loop (`run_tower.ledger_refine`), reporting when it does not settle. Panel and "Why it waits" column on the page; Python/JS parity checked in CI.
- Cut validity written up (Forbes et al. 2024): cuts keyed by (crane mode, size class) are exact for the simulated response; the ledger is a heuristic.
- Declared-ETA log in the collector and a cross-validated arrival-time model (`run_eta_model.py`), applied to Hamburg ETAs only once it beats the declared ones.
- 103 tests (15 new); API browser test.
- Plans, tide forecast, backtest and arrival-time model now refresh every 4 hours instead of once a day (no free always-on host without a card was found; see the README); plans archived per run, first of each day scored.
- Deployed at https://portflow-api.onrender.com; yard simulations cached per data version and warmed at start-up for the free host's fraction of a CPU.

## 6.4.0 · 16 Nov 2026 · Review: realism, speed, usefulness

- Port of Hamburg expected-vessel list (HVCC) ingested every half hour; terminal and time from the port replace guesses; feeders added.
- Elbe passing-box meeting rule, wind limit for big ships, Köhlbrand width limit for Altenwerder; hourly wind forecast in the daily update.
- Chattogram: 10 m / 200 m limits, high-water movement windows, stale schedule ships dropped, hand-entered port due list (`data/chattogram_due.csv`).
- Yard simulation sized per ship class, gate pickups scaled, overflow instead of deadlock; cuts keyed by mode and class.
- CP-SAT crane pool as a cumulative over optional intervals (snapshot pipeline 80 s → 24 s, same optima), warm start from yesterday's plan, multi-thread and multi-process options.
- Cost objective, just-in-time speed and fuel advice, tide-window risk (`sites/advice.py`, mirrored in the page).
- Plan against reality: daily plan archive and `run_backtest.py`; panel on the Hamburg page.
- Collector: 12 minutes every half hour, always-on mode and deployment files.
- Page: re-planning in a Web Worker; new KPI tiles, table columns and footer notes. In-page planner searches constrained-first orders and shuffles.
- 88 tests (9 new); browser test of the public pages now checks the worker, the cost tile and the backtest panel.

## 6.3.0 · 16 Nov 2026 · Control towers for Hamburg and Chattogram on live data

- **Hamburg control tower** (`sites/hamburg.py`): five quay segments on four terminals from the OpenStreetMap outlines, one crane pool per terminal, ships alongside placed from their AIS positions, inbound ships assigned by past moorings or a carrier-to-terminal map, and the Elbe tide rule (tide-independent and tide-dependent draughts for the two ship classes) checked against the six-gauge forecast plus its lead-time error.
- **Chattogram on live data** (`sites/chattogram_live.py`): ships declaring Chattogram heard by AIS in Singapore, the Malacca Strait and Colombo (third collector connection), dead-reckoned along the sea route when the ETA is missing; ships from the carrier schedule still to come; Open-Meteo sea level calibrated to the Chittagong table (0.11 m RMSE) with a harmonic fallback and a daily cross-check; sunrise and sunset per day.
- Planner generalised: rules module per site (gate windows, vessels), quay segments as unions of intervals, crane pools, hourly tide series, tide margin. The NCT results are unchanged (the reproducibility check passes).
- `run_tower.py`: the daily plan for one site → `<site>/tower.json` on the data branch; FCFS baseline falls back when it does not fit the horizon.
- In-page engine: gate masks, quay segments and crane pools; matches CP-SAT on the Hamburg cases.
- HMI: one page for both ports. Hamburg gets a real Leaflet map with the plan animated along the Elbe and terminal bands in the berth chart; the page loads the daily plan at runtime and falls back to the embedded plan with a banner. Public pages `docs/tower/hamburg.html` and `docs/tower/chattogram.html`.
- Chattogram gets the same real map: Bay of Bengal sea routes from Singapore/Malacca and Colombo, the outer anchorage, the Karnaphuli river line and the NCT and CCT quays from OpenStreetMap; the schematic chart remains only where Leaflet is not loaded.
- Coverage probe removed (its finding stands: no AIS at Chattogram); the third connection now follows Chattogram-bound ships.
- 79 tests; a second browser test for the public pages.

## 6.2.0 · 15 Nov 2026 · Hamburg as the live-data site

- Collector is site-aware; default site Hamburg (German Bight, Elbe, port; discovery across the Channel and North Sea). Positions are kept for cargo ships of 100 m or more; data is stored under `<site>/` on the `data` branch.
- `sites/tides.py`: PEGELONLINE client, robust 16-constituent harmonic fit, surge carry-over, hold-out and lead-time skill.
- `run_daily.py` + `daily.yml`: daily tide forecast for six Elbe gauges and the vessel picture (bound for Hamburg, on the Elbe, in port), written to `hamburg/latest.json`.
- Public Hamburg live page (`docs/index.html`, GitHub Pages): real maps (Leaflet, OpenStreetMap, OpenSeaMap sea marks) with ship positions, port close-up, 8-day tide forecast, ship tables; covered by the browser test.
- Destinations written FROM>TO count only the TO port; inland vessels (no IMO number) are excluded.
- 64 tests.

## 6.1.0 · 15 Nov 2026 · CI and continuous AIS collection

- **CI** (`.github/workflows/ci.yml`): ruff, 54 tests, a full pipeline re-run compared with the committed results, page build, in-page engine drift check and an asserted browser test.
- **Scheduled collector** (`ingest/collect.py`, `.github/workflows/collect.yml`): hourly AISStream listening on two connections (all ships near Chattogram; ships bound for Chattogram across the feeder region), stored as JSONL on the `data` branch; `ingest/build_db.py` loads it into SQLite.
- `web/test_page.cjs` replaces the print-only browser script with assertions; `validate.mjs --check` fails on drift from CP-SAT.
- Lint clean under ruff (E, F, W).
- Coverage probe: a third connection counts ships heard at 19 candidate ports (`ingest/probe_ports.json`) and logs them to `coverage.jsonl`, after the first run heard nothing at Chattogram.

## 6.0.0 · 13 Nov 2026 · Chattogram NCT, live queue

**Site model**
- New `sites/chattogram_nct.py`: NCT configuration, hourly tide curve from predicted highs and lows (half-cosine), bar gate per hour (tide ≥ draught + clearance − channel depth; 10.0 m only on spring highs; daylight-only for ships over 170 m or 9.0 m).
- CP-SAT plan for the live queue: tide-legal entry and departure domains, 2-D quay no-overlap including ships already alongside, hourly quay-crane pool with outages, FCFS baseline option.
- **Upgrade: pilots and tugs as a cumulative resource** over inbound and outbound river passages.
- Benders loop for the live queue with the yard DES per crane mode.
- Draught check (bar windows at planning vs AIS-reported draught) and night cut-off check (17:09 sunset vs 18:00).

**Data**
- `data/live_chattogram_2026-11-13.json`: eight ships bound for Chattogram plus one alongside, with the source and basis of every field; tide predictions 13–21 Nov.
- `ingest/aisstream_ingest.py`: AISStream websocket ingester for positions, speed, course, AIS draught and ETA; `PORTFLOW_LIVE_FILE` selects the file the pipeline plans against.

**Engine**
- Yard step stacks the lead ship's actual parcel (was always the 180-box test manifest) and exports customs-channel and dangerous-goods grids.
- DES can trace yard occupancy every 10 minutes without changing results.
- `server.py` stdio entry point; 13 MCP tools.

**HMI**
- Rebuilt: animated traffic chart, berth Gantt with tide strip, gate-open ticks and night bands, CSS-3D 40-bay yard with grooming replay, KPI tiles that count to new values, occupancy and reefer charts.
- Copilot now re-plans in the page: Claude turns the message into structured actions, `engine.js` (JavaScript DES + berth planner + Benders loop) recomputes, and the new plan plays back. A built-in parser is used when Claude is not available.
- In-page engine validated against eight CP-SAT reference cases.

**Tests:** 48 (19 engine invariants, 25 NCT rules, 4 AIS parser).
