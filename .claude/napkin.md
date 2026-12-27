# Napkin Runbook

## Curation Rules
- Re-prioritize on every read.
- Keep recurring, high-value notes only.
- Max 10 items per category.
- Each item includes date + "Do instead".

## Execution & Validation (Highest Priority)
1. **[2026-07-03] `regions/` is 8.3 GB locally (EBD files, gitignored) — never glob/grep it blindly**
   Do instead: target specific subpaths like `regions/<county>/config.json`; never `grep -r regions/`.
2. **[2026-07-03] Pipeline outputs are local-only until pushed**
   Do instead: after any pipeline run, commit `regions/<county>/` outputs and `<county>/data/` and push to main to trigger deploy.
3. **[2026-12-26] Species codes come from `regions/<county>/species_codes.json` (append-only registry)**
   Do instead: get codes via `region_species_codes()`, never `generate_species_code()` per pipeline (fallbacks depend on the species list); repair files with `python3 scripts/sync_species_codes.py`, and commit the registry with pipeline outputs.
4. **[2026-07-03] Preview via `.claude/launch.json` server "flightcall-static" (python http.server :8642)**
   Do instead: use preview_start with that config to verify landing page and county apps; pages need a server (fetch of counties.json/data fails on file://).

## Domain Behavior Guardrails
1. **[2026-07-03] `counties.json` is the single source of truth (cards, map, deploy)**
   Do instead: to launch/scaffold counties edit the manifest (or run `scripts/new_county.py`); never hand-edit index.html cards, SVG statuses, or the deploy workflow county list.
2. **[2026-07-03] County app dirs must stay byte-identical to canonical `washtenaw/`**
   Do instead: edit the app only in `washtenaw/`, then run `python3 scripts/sync_counties.py`; verify with `--check`.
3. **[2026-12-26] The app loads only `<county>/data/app.json`, built by `scripts/build_app_data.py`**
   Do instead: after any change to pipeline outputs or hotspot content, run `python3 scripts/build_app_data.py` and commit `app.json`; match birds across files by common name, not code.
4. **[2026-07-03] ONE valley-season definition: `VALLEY_WINTER_WEEKS`/`VALLEY_SUMMER_WEEKS` in constants.py**
   Do instead: label a valley's season only via `classify_valley_season`/`valley_is_winter` in valley_detection.py; never re-hardcode winter/summer week ranges (that mismatch swapped spring/fall labels). Classify persists valleys to the CSV; timing reuses them — don't re-`detect_valleys` in the timing stage.
5. **[2026-07-03] Regenerate all live counties from committed intermediates (no EBD needed)**
   Do instead: after pipeline logic changes, loop live counties running classify→timing→merge then `cp regions/<c>/<c>_species_data.json <c>/data/` and run `build_app_data.py`; verify via git diff that only intended species changed and category totals hold.
6. **[2026-12-26] "Vagrant" must mean barely recorded, not "unusual shape"**
   Do instead: put new classification rules in `classify_with_history()` (tested directly, not via the copy in the test file); after adding a county, list vagrants with 6+ years and a 2%+ peak: there should be none. Checklist counts can't catch one bird that drew a crowd; only the years recorded can.
7. **[2026-12-26] Labels pick wording only; dates come from the valleys and must never depend on the label**
   Do instead: keep `settle_season()` to rules that fix a pattern across many birds (no species names, no one-off thresholds). After a change, compare every visit's dates in `app.json` with `main`: each one should be kept, or dropped only by the stray-record or short-gap rule. Don't make every label follow its dates: about 35 summer birds reported just under 0.5% in June would become spring or fall ones.

## User Directives
1. **[2026-07-03] Always commit and push after completing tasks; check README.md for needed updates**
   Do instead: end every task with README check + commit + push.
2. **[2026-12-26] Design rules: muted slate and yellow, no bright white, National Park only for the wordmark, field guide order by default, one-time rarities never promoted**
   Do instead: use the CSS variables in `washtenaw/css/styles.css`; keep yellow for "here"/"now" only.
3. **[2026-12-26] Useful lists beat perfect labels: don't lose arrivals, peaks or departures for accuracy, and don't make calls bird by bird**
   Do instead: before proposing a data rule, count what it removes from Arriving/At peak/Leaving and say so up front.
