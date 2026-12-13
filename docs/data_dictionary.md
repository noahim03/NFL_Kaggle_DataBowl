# Data dictionary and joins

Inspected the supplied files on 2026-10-24. File contents determine observed counts; the supplied [dataset documentation](../documentation/doc.md), [competition directions](../nfl-big-data-bowl-2027.md) and [rules](../rules/nfl-big-data-bowl-2027-rules.md) determine meanings and requirements. This technical appendix is separate from the submission writeup.

## Files actually present

| File | Actual rows | Columns | Unit of observation | Study use |
|---|---:|---:|---|---|
| `players.csv` | 510 | 10 | Player | Identity, NFL position, draft class and selection |
| `combine_results.csv` | 510 | 18 | Player / Combine year | Position, body measurements, traditional drill baseline |
| `combine_tracking.csv` | 463,189 | 14 | Entity / drill attempt / timestamp | Raw speed-out movement and dash validation |
| `games.csv` | 1,002 | 7 | Game | Regular-season filter, season and opponent |
| `player_play.csv` | 314,197 | 64 | Player / game / play | Route, alignment, football context and supplied separation |
| `game_tracking_2023.csv` | 3,665,443 | 12 | Player / game / play / timestamp | Raw NFL movement and event timing |
| `game_tracking_2024.csv` | 7,827,944 | 12 | Player / game / play / timestamp | Same |
| `game_tracking_2025.csv` | 11,160,903 | 12 | Player / game / play / timestamp | Same |
| `player_career_successes.csv` | 510 | 9 | Player, cumulative career snapshot | Present but unused |

Row counts were read from CSV records, not inferred from file sizes. `player_play.csv` contains **314,197**, rather than the 316,338 stated in the supplied prose documentation. `games.csv` includes **PRE, REG and POST**; each season has 49 preseason, 272 regular-season and 13 postseason rows. Therefore a year filter alone does not select regular-season games.

The combined player tables contain 107 Combine WRs. Requiring NFL roster position WR produces **106**: Elijah Higgins (`nfl_id=56062`) is a Combine WR listed at NFL TE. Combine position groups are DB, DL, OL, TE and WR; a separate Combine RB group is absent.

## Combine tracking schema

All 14 columns:

| Columns | Meaning / type | Handling |
|---|---|---|
| `draft_year` | Integer Combine year | 2023–2025 |
| `event_id` | String drill-attempt identifier | Preserve as a string; never infer time from it |
| `nfl_id` | Numeric player identity | Join by ID, not name |
| `entity_type` | `PLAYER` or `BALL` | Restrict movement extraction to `PLAYER` |
| `time` | ISO 8601 timestamp | Parse mixed fractional precision explicitly; check 0.1-second spacing |
| `drill_type`, `drill_name` | Broad category and specific drill | Retain original labels; explicitly map known speed-out aliases |
| `attempt` | Integer attempt index | Do not assume one trial per player |
| `x`, `y` | Coordinates, yards | Lengthwise and widthwise field axes |
| `s` | Speed, yards/second | Entry-speed context and plausible-speed QC |
| `a` | Acceleration, yards/second² | Available; not treated as a signed braking measure |
| `dis` | Distance since previous frame, yards | Available; primary displacement comes from coordinates |
| `dir` | Motion direction, degrees | Available; movement direction is derived from smoothed coordinates |

There are **6,310 distinct `event_id` values**, 431,094 PLAYER frames and 32,095 BALL frames. `(event_id, entity_type, time)` is unique in the supplied file. Ball records can carry the associated player's `nfl_id`; an ID-only filter would mistakenly mix entities.

For this WR study, `SPEED_OUT_LEFT` and `SPEED_OUT_ROUTE_LEFT` are aliases. The strict cohort supplies 123 accepted speed-out attempts: 89 receivers have one and 17 have two. The player feature is the median of valid attempts. Repeated attempts are ordered by parsed timestamps, not lexical event IDs. The 40-yard dash supports a separate sensor-speed sanity check. Tracking duration is **not** an official dash time: the official laser timing boundary is not identified in these frames.

## NFL tracking schema

Each of the three season files has exactly these 12 columns:

| Columns | Meaning / type | Handling |
|---|---|---|
| `game_id`, `play_id`, `nfl_id` | Integer game, play and player identifiers | Together identify a player's route track |
| `time` | ISO 8601 timestamp | Frame key with the three identifiers; validate continuity |
| `x`, `y` | Coordinates, yards | Same documented field units as Combine |
| `s`, `a`, `dis` | Speed, acceleration, frame distance | yd/s, yd/s², yd respectively |
| `o`, `dir` | Body orientation and motion direction | Degrees; orientation is not movement direction |
| `event` | Milestone tag or missing | Includes snap, throw, arrival, catch/contact and terminal events |

The coordinate documentation uses field length `x=0–120` and width approximately `y=0–53.3` yards; angular zero points toward increasing `y`, clockwise positive. `play_direction` is in `player_play.csv`, not the tracking files, and is needed to align leftward and rightward plays. The extractor uses coordinate-derived direction to avoid angular wraparound errors.

Observed distinct tracked players are **156 in 2023, 318 in 2024 and 448 in 2025**. Every tracking `nfl_id` belongs to `players.csv`, and none is missing. These are selected prospect tracks, **not all 22 players**. There is no separately identified football track in these NFL files. They cannot reconstruct a receiver's nearest defender from a complete defensive field, assign matchup responsibility or recover ball flight.

The study therefore constructs NFL OUT-route movement and snap/throw/break timing from raw player tracks and uses the supplied `separation_at_pass_forward` outcome. This is distance in yards to the **nearest defender at release**, not necessarily the assigned coverage defender. `cushion` describes pre-snap distance to the primary coverage defender; the two quantities have different definitions.

## Joins and context

1. Join `players.csv` to `combine_results.csv` on **`(nfl_id, draft_year)`**, requiring one-to-one matches. Retain Combine WR / NFL WR only.
2. Join player-level Combine summaries to NFL data on **`nfl_id`**. No fuzzy names or outside ID mapping is needed.
3. Join `player_play.csv` to `games.csv` on **`game_id`**, many-to-one. Restrict `season_type == "REG"` explicitly.
4. Join play metadata to player tracks on **`(game_id, play_id, nfl_id)`**. Joining just game/play would combine different players. The supplied `player_play.csv` has unique composite keys, 497 players and 1,001 games.
5. Construct opponent from home/visitor team and the player's `team_abbr`. Construct experience year as `season - draft_year`, with zero denoting the rookie season.

The WR analysis selects `route_ran == "OUT"`, alignment `WR` or `SLOT_WR`, and `play_nullified_by_penalty == "N"`, including targeted and untargeted receivers. Relevant context includes coverage man/zone, team and opponent, motion, down/distance, cushion, year/experience, and tracked entry speed, turn angle and route depth. Missing traditional times remain missing until training-fold imputation; they never become zero. The 106-player cohort has 96 observed 40 and 10-yard times, 32 cone times and 38 shuttle times.

`player_play.csv` also contains formation, target, pass result, receiving/rushing/YAC statistics, expected points and win probabilities, protection/pressure/tackle metrics and coverage assignments. Their availability does not make them valid predictors: realized receiving yards, YAC and other outcomes are excluded from the model feature allow-list. The source spelling `visitor_team_win_probility_added` is retained. NGS draft grades and cumulative career success fields are also excluded from the baseline.

## Derived records and limitations

The operational break is the first sustained 45° crossing relative to the initial receiver stem at the Combine or the downfield axis in a game. It cannot identify a foot plant. Progress is displacement perpendicular to that reference, in the detected turn direction, over the next 0.5 seconds. Some OUT labels begin with a turn toward the field interior. The metric combines entry speed and turn execution. Full definitions and prior measurement decisions are in [the analysis plan](analysis_plan.md).

The code checks timestamps, duplicates, speed plausibility, route geometry and window completeness. NFL observations are truncated at the first arrival/contact/terminal event **before smoothing**, preventing later movement from influencing the extracted receiving window. Missing required event timing or censored windows produce explicit exclusions or missing outcomes. Counts can differ between movement and separation samples.

A verified release requires one snap, one `pass_forward` tag after the snap and through the terminal boundary, and `pass_result` of C, I or IN. Sack and scramble routes may contribute movement. A verified pass and the supplied gap are required for the separation sample. `target` is the supplied intended-receiver flag and never appears in a fitted model. The release share uses a strict `throw_after_break < 0.5` test. All four bins and the sensitivity checks are under `validation.release_timing` in the [aggregate diagnostics](../outputs/diagnostics/aggregate_evidence.json).

Current computed counts, QC reasons and per-player opportunity distributions are authoritative in `data/derived/sample_funnel.csv`, `data/derived/game_cut_audit.csv`, `outputs/models/model_sample.csv` and `outputs/validation/`. These files are regenerated by the pipeline rather than copied into this dictionary.

**Nothing essential needs downloading for this defined WR analysis.** The supplied files provide raw Combine movement, raw NFL movement, common player IDs, traditional tests, draft position and football context. Important limitations are missing traditional drill tests, only 17 players with repeated speed-out attempts, uneven NFL opportunities, partial-player tracking and incomplete receiving windows. An outside dataset cannot automatically repair these. Complete defender tracking would be needed for a different question about assigned defenders or separation reconstructed from geometry.

## Provenance and access

[sources.json](sources.json) records the eight primary files, verified counts and SHA-256 references. `player_career_successes.csv` is present and unused. The primary models require only the 2027 competition files. The input hashes are regenerated in `data/derived/input_manifest.json`. The optional [defender check](defender_window_audit.md) uses the separate official 2026 Analytics release and the [weekly input manifest](../outputs/external_audit/out_defender_windows/source_manifest.json). Optional portrait links affect only local presentation.

The supplied rules list CC BY-NC 4.0 and restrict competition-data access and redistribution in §2.4. Keep raw inputs and frame caches out of public code bundles. Attach the official competition dataset within Kaggle. Section 2.6 allows qualifying external data. Check both source agreements and accessibility before using the two-source version. Related public analyses are credited as conceptual background only.
