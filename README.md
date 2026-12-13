# Was the ball already out?

This NFL Big Data Bowl 2027 study links the first half-second of a receiver's Combine speed-out to regular-season OUT routes. On **657 of 874 targets**, release preceded the end of that half-second. Check when the ball left the quarterback's hand before using separation at release to grade the break.

The sensor feature gave no clear held-out improvement over traditional inputs and draft position. Game context alone had lower separation error in all ten player splits. An exploratory rookie movement improvement over the traditional baseline disappeared on the 2025 holdout.

**Start with the [manual submission checklist](docs/submission_checklist.md).** The notebooks, writeups, and figures are included in this repository.

- With access to both competition inputs, use the [full article](writeup_defender_extension.md) and [defender notebook](notebooks/wr_defender_validation.ipynb). The extra check follows the same observed defender throughout 146 selected windows. In 14 cases the two ways of measuring the gap moved in opposite directions.
- With only the 2027 files, use the [primary article](writeup.md) and [2027-only notebook](notebooks/wr_cut_translation.ipynb). The primary timing and predictive findings are identical. Both editions use the same eight figures.
- For local inspection, generate RouteLab with the pipeline and open `outputs/review/movement_review.html`. See the [verification record](docs/verification.md). Keep the viewer, raw files and local review ZIP private.

## Run locally

Use Python 3.12, from this directory:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
python -m pip install --no-deps -e .
python -m wrstudy.pipeline
python -m pytest -q
```

The lock records the tested environment; the macOS-only `appnope` entry has a platform marker. For another compatible environment, `python -m pip install -e '.[dev]'` uses the declared dependency ranges. Results can differ slightly across library versions; the actual runtime versions and source hashes are recorded with each run.

Place the official files in `nfl-big-data-bowl-2027/`, or specify them explicitly:

```sh
python -m wrstudy.pipeline --data-dir path/to/official/files --work-dir study-output
```

The eight required files are `players.csv`, `combine_results.csv`, `combine_tracking.csv`, `games.csv`, `player_play.csv`, and `game_tracking_2023.csv` through `game_tracking_2025.csv`. `player_career_successes.csv` is supplied but unused. Nothing essential is missing for this WR analysis. Complete defender tracking is unavailable, so separation uses the provided nearest-defender outcome.

The pipeline hashes its inputs, streams large tracking CSVs in chunks, and caches only matching eligible WR trajectories. Every run rebuilds metrics, models and figures. Add `--force` to rescan raw tracking. Seed defaults to 2027. No runtime downloads are required.

## Rebuild the submission files

Follow the [supplied directions](nfl-big-data-bowl-2027.md) and [2027 rules](rules/nfl-big-data-bowl-2027-rules.md). The 2027-only notebook writes to `wr-study-output/`. The two-source notebook writes to `wr-defender-validation-output/`. Use an empty directory for each and run the final cleanup cell. Set `WRSTUDY_KEEP_PRIVATE_ARTIFACTS=1` only for authorized local inspection.

The notebooks support `WRSTUDY_DATA_DIR`, `WRSTUDY_WORK_DIR` and `KAGGLE_INPUT_DIR`. The supplemental edition also supports `BDB2026_TRACKING_INPUT` for an official ZIP or extracted directory with the 18 weekly 2023 input CSVs. Each edition checks its input hashes, renders eight figures with alt text and captions, and retains aggregate diagnostics under `outputs/diagnostics/`. Neither notebook needs network access or a local checkout.

To regenerate both editions from this checkout after running the main pipeline, place the official archive in `data/external/bdb2026/` and run the following in order.

```sh
python scripts/audit_out_defender_windows.py
python scripts/verify_review.py
python scripts/build_notebook.py
python scripts/build_defender_notebook.py
python scripts/verify_notebook.py
python scripts/verify_defender_notebook.py
python scripts/build_submission_files.py
python scripts/build_review_bundle.py
```

For the 2027-only workflow, the main pipeline, `build_notebook.py` and `verify_notebook.py` suffice. Import the verified clean notebook and use its matching Markdown and the PNG files in `outputs/figures/`. On Kaggle each PNG must be embedded in the editor. A local relative path does not transfer the image.

The verifiers rebuild in temporary directories with Kaggle-style nested input mounts, compare numerical results with the local pipeline, check exact article text and figure pixels, and verify cleanup. An executed notebook is for inspecting results. The clean version is for import.

## Movement review and the deeper revision

After running the pipeline, open `outputs/review/movement_review.html` in a browser. Select the receiver’s name to change players, then choose a Combine attempt and an NFL play. The team shown is the receiver’s team on that play.

For a quick walkthrough, select **Malik Heath**, **Attempt 1** and **vs NYG · Play 3898 · 2023**. Choose **Overlay**. The teal diamond marks the receiver’s position at release, 0.2 seconds before the turn midpoint. The yellow segment starts at the midpoint. Click a recorded position, drag the speed chart or use the timeline’s arrow keys to move both routes in 0.1-second steps. If tracking ends, the marker disappears. A dash marks an unavailable measurement.

The charts, speed traces and table work offline. Optional portraits load from NFL.com through verified nflverse player links, with initials as a fallback. Keep the viewer private because it contains derived competition observations. The notebook recreates it locally and removes it during public output cleanup.

[Winner research](docs/winner_research.md) documents the verified 2023–2026 precedents and their limits. The revision adds same-session repeat context, a representative scouting evidence card, ten fixed player-fold refits, and a rookie player-mean forecast with inputs available after the draft. No best seed or alternative movement metric is selected. The dated local review archive preserves the initial study.

## Design and outputs

The [external-data and braking feasibility audit](docs/external_data_audit.md) is a separate exploratory follow-up. It downloads public nflverse/FTN context, checks exact player/play joins, scans local HITCH tracking and evaluates a preliminary curl/comeback braking measurement. Run `python scripts/audit_combine_braking.py` followed by `python scripts/audit_external_overlap.py --scan-local-tracking`. The official 2026 archive is now acquired: `python scripts/audit_bdb2026.py` reproduces its [schema, overlap and clock audit](docs/bdb2026_archive_audit.md). It adds exactly aligned input for 915 HITCH routes / 28 WRs, including 702 routes / 21 WRs with measurable preliminary Combine curls. It contains 2023 tracking only. The subsequent window audit below resolves part of the measurement question; Combine braking stability remains unresolved. These outputs live in `outputs/external_audit/`; they are separate from the primary fitted model and its eight figures. See [source access and reuse notes](data/external/bdb2026/README.md).

The subsequent [defender-window audit](docs/defender_window_audit.md) found that the strict prethrow HITCH stop-and-return definition leaves only six windows / five WRs, including four WRs with measurable Combine curls. It is unsuitable for the proposed player-level model. Reusing the unchanged OUT anchor produces 146 complete prethrow windows / 24 WRs. The nearest observed defender changes identity during 32 windows, supporting fixed-identity measurement as a validation supplement. This does not demonstrate new predictive value. Run `python scripts/audit_out_defender_windows.py` after the primary pipeline; use `--tracking-input` for another official ZIP or extracted folder.

- [Analysis plan and change log](docs/analysis_plan.md): fixed primary metric and transparent review-driven repairs/sensitivity.
- [Data dictionary](docs/data_dictionary.md) and [source manifest](docs/sources.json): actual schemas, joins, hashes, provenance and coverage.
- `src/wrstudy/tracking.py`: geometry, continuity checks and event censoring before smoothing.
- `src/wrstudy/modeling.py`: nested player-grouped Ridge comparisons, player weights, paired bootstrap intervals and chronological holdout.
- `outputs/validation/`: traditional-test associations, repeat agreement, rank sensitivity and sample coverage.
- [Turn-direction audit](outputs/diagnostics/turn_direction.json) records the direction of the measured Combine reps and reports held-out error for both NFL turn directions, with player counts and paired bootstrap intervals for each outcome.
- `outputs/models/`: fold assignments, predictions, tuning, uncertainty and context/experience/count strata.
- `outputs/sensitivity_no_game_geometry/`: post-review sensitivity removing overlapping NFL execution geometry.
- `outputs/robustness/`: all partition results, post-draft rookie forecasts, tuning and class holdout.
- `outputs/review/`: recorded-movement viewer, measurement cards, direction-review flags and same-session repeat audit.
- `outputs/figures/`: eight numbered PNG/SVG pairs with captions and alt text in a JSON manifest.
- `outputs/run_summary.json`: runtime versions, code hashes, sample sizes and submission limits.

The primary models evaluate held-out receivers conditional on observed context. They are retrospective, not live or pre-draft forecasts. NFL geometry can overlap the outcome; the sensitivity addresses that adjustment concern. The separate rookie forecast uses only Combine and draft inputs, but its target is limited to players with observed NFL opportunities. Throw timing remains observational. The uncertainty intervals condition on fitted folds and do not include full refitting or shared-game dependence. Sparse repeats and selected NFL opportunity limit scouting conclusions.

AI_TEAM assisted with measurement tests, statistical review, data provenance and figures. Synthetic trajectories appear only in unit tests; no fabricated observations enter the study. Raw competition data, caches and player-level derived tables should not be republished as separate datasets. The notebook rebuilds them from authorized competition inputs.
