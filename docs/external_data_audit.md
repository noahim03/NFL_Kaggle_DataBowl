# External-data and braking feasibility audit — updated 2026-10-28

**2026-10-29 window decision:** the strict prethrow HITCH stop-and-return measure leaves only six windows / five receivers, or five windows / four receivers after the Combine curl requirement. It is not suitable for the proposed player-level model. Reusing the unchanged OUT anchor instead provides 146 complete observed-defender windows / 24 receivers as a descriptive validation supplement. [Window audit and limitations](defender_window_audit.md). No new predictive fit or player ranking was produced.

**Archive now acquired and inspected:** the official 2026 ZIP is in `data/external/bdb2026/`. It contains 2023 tracking only, despite additional 2024 supplementary metadata. Exact coordinate alignment verifies 915 HITCH routes across 28 WRs; intersecting measurable Combine curl attempts leaves 702 routes / 21 WRs, or 171 man-coverage routes / 20 WRs. Complete break-and-defender windows remain unvalidated. See the [new archive audit](bdb2026_archive_audit.md) for verified timing, coverage, limitations and reproduction. No new predictive model was fitted.

## Input update — 2026-10-28

The author supplied the 2026 Analytics rules text. A byte-for-byte snapshot is saved as [2026 rules as provided](../rules/nfl-big-data-bowl-2026-analytics-rules-as-provided.txt); its SHA-256 and receipt status are in [the input receipt](../outputs/external_audit/2026_input_receipt.json). The historical access findings below describe the October 26 audit, before these rules were supplied.

The supplied text lists CC BY-NC 4.0 (line 12), permits noncommercial academic research and education (line 18), and restricts providing raw Competition Data to nonparticipants or people who have not agreed to the rules (line 20). Together with 2027 Section 2.6, this supports continuing the local academic coverage audit. It does not establish unrestricted redistribution, universal current access, or host adjudication of this particular cross-year submission. The source-data license remains distinct from the open-source license required for winning code (2027 Section 2.5).

Keep the archive, raw CSVs and embedded defender-coordinate exports out of unrestricted public bundles. The future notebook should identify the official source and its access requirements, preserve supplied attribution/license notices, and describe transformations. Kaggle input attachment behavior must be verified before claiming one-click reproduction. The [CC BY-NC 4.0 legal code](https://creativecommons.org/licenses/by-nc/4.0/legalcode.en) supplies attribution requirements; its license label does not remove separate competition terms.

The ZIP was initially absent from the supplied path. Following the author's reply, it was found on the Desktop, moved into the project without modification, and inspected. The [input receipt](../outputs/external_audit/2026_input_receipt.json) and [archive manifest](../outputs/external_audit/bdb2026/archive_manifest.json) record its hash. No additional download or rules document is needed for this local audit. Season is verified against the season table and file metadata; a numeric game ID beginning in 2024 can belong to the 2023 season.

AI_TEAM independently reviewed the supplied reuse terms, schemas and alignment code. The expanded suite has 121 passing tests; the completed submission is unchanged.

## Original October 26 findings

The following records the earlier audit before acquisition; the October 28 archive report supersedes its access and overlap uncertainties.

**Decision:** useful public context is available and joins cleanly, but the proposed defender-based prediction study has not passed its coverage or measurement gates. Keep the completed speed-out submission while investigating this exploratory extension. No new Combine-to-NFL predictive relationship has been fitted.

## What was acquired and verified

Downloaded ten public nflverse release files without credentials or payment: participation, FTN charting and play-by-play for 2023–2025, plus player IDs. URLs, retrieval timestamps, bytes, schemas and SHA-256 are recorded in [the manifest](../data/external/nflverse/manifest.json).

FTN charting and participation are explicitly CC BY-SA 4.0 and require attribution to **FTN Data via nflverse**. The play-by-play/player files are public releases governed by their underlying owners' terms; a separate dataset-specific license was not established. The nflreadr package's MIT license must not be represented as licensing these datasets. This local audit does not redistribute them or incorporate them into the submitted model.

Primary documentation: [participation](https://nflreadr.nflverse.com/reference/load_participation.html), [FTN charting](https://nflreadr.nflverse.com/reference/load_ftn_charting.html), [play-by-play](https://nflreadr.nflverse.com/reference/load_pbp.html), [player IDs](https://nflreadr.nflverse.com/reference/load_players.html), and [nflreadr data terms](https://nflreadr.nflverse.com/).

| Verified local join result | Count |
|---|---:|
| Strict Combine WR cohort | 106 players |
| Exact numeric player-ID matches in nflverse | 100 players |
| Birth-date discrepancies on otherwise matching IDs | 4 players |
| Draft-year discrepancies where external draft year exists | 0 |
| Regular-season HITCH labels before alignment/penalty eligibility | 5,640 rows / 81 players |
| WR/slot, non-nullified HITCH rows | 5,569 rows / 81 players |
| Eligible rows joined to each of play-by-play, participation and charting | 5,569 |
| Verified offensive participant memberships | 5,569 |
| Targeted HITCH rows with matching play-by-play receiver ID | 1,097 |
| Offensive-team disagreements after LA/LAR normalization | 0 |

All 81 receivers with eligible hitch opportunities have an external ID. The six missing IDs belong outside that eligible sample. The four birth-date differences are exported for review; competition fields remain unchanged and joins use the unique numeric ID. No name-only or fuzzy match was substituted. See [identity exceptions](../outputs/external_audit/player_identity_exceptions.csv).

The participation route field describes the primary receiver. It is masked for untargeted receivers in the audit output. FTN read progression, catchability, contested-catch and drop fields are also masked unless the cohort receiver is the verified target. These fields must not become attributes of every route runner on that play. Some are realized post-throw information and are unsuitable as pre-break predictors.

## Actual game-tracking availability in the supplied files

Scanning all three supplied game-tracking CSVs found **5,559 of 5,569** eligible hitch trajectories, covering all 81 receivers. All present tracks have continuous 10 Hz timestamps; 5,556 have exactly one snap event and 4,882 exactly one pass-forward event. This verifies presence and timing only. A game braking detector, clock alignment to an external release, and complete receiver-defender windows have not yet been validated.

| NFL season | Eligible receivers | HITCH rows | Man-coverage receivers | Man-coverage rows |
|---|---:|---:|---:|---:|
| 2023 | 28 | 1,183 | 26 | 288 |
| 2024 | 52 | 2,070 | 47 | 466 |
| 2025 | 65 | 2,316 | 60 | 524 |

Counts across seasons include repeated players; the union is 81. Game and player-play keys are joined explicitly, with uniqueness validation. [Full draft-class-by-season coverage](../outputs/external_audit/context_coverage_by_year.csv).

## Preliminary Combine braking measurement

Audited **218 curl/comeback attempts from 102 WRs**. All have continuous, finite input tracks. The detector uses a geometric turn apex verified by observed return, then measures path distance while speed falls from 80% to 40% of a local approach-speed reference. It avoids treating every end-of-drill slowdown as a route maneuver. The supplied acceleration column is not assumed to be signed deceleration.

The initial geometric rule rejected legitimate slow turns: it required 1 yard of forward travel during the final half-second before the apex. Review of six examples selected by player ID before measurement exposed this problem. Version 0.2 uses the preceding full second, and an analytic gradual-braking test verifies the correction. Polynomial-smoother overshoot in the approach-speed reference was also corrected using recorded-speed averages. Version 0.1 outputs/code are preserved, and no NFL outcome guided either repair.

| Preliminary measurement result | Curl | Comeback |
|---|---:|---:|
| Players with the drill | 102 | 97 |
| Attempts | 109 | 109 |
| Players with measurable 80% → 40% segment | 87 | 63 |
| Measurable attempts | 89 | 71 |
| Median local approach speed | 6.91 yd/s | 7.97 yd/s |
| Median braking distance | 1.52 yd | 2.08 yd |

Across drills, **160 attempts / 95 players** are measurable; 40 attempts do not reach the sustained 40% threshold and 18 lack the specified stop/return geometry. Those are measurement exclusions, not proof of poor athletic ability. There is one multiple-turn flag; the first qualifying turn is used under the preliminary specification.

The median braking interval spans only **0.4 seconds / four frame intervals**. Independently moving its two endpoints by ±0.1 seconds produces a median total distance range of **1.62 yards**, versus a median measured distance of 1.73 yards. This is a conservative timing stress test, not an estimated confidence interval or proof that each endpoint is wrong by one frame. Shifting only the apex usually leaves the same threshold crossings, so that simpler sensitivity alone understates dependence on crossing times.

Fifty-five players have measurements in both drills. Their unadjusted cross-drill Spearman correlation is **0.027**. Different approach speeds, route demands and measurement error could contribute; this is not a repeat-reliability estimate. It does not justify pooling both drills into one stable trait. Nineteen player/drill groups have repeated attempts; their dates are within the same day, and usable repeats are sparser still.

**Measurement recommendation:** retain curl and comeback as separate tasks. A continuous braking-profile method could be investigated without NFL outcomes, but the current threshold metric is not ready for fine prospect ranking. [Detector specification](../outputs/external_audit/combine_braking/specification.md) and [attempt-level audit](../outputs/external_audit/combine_braking/attempt_audit.csv).

## External defender tracking: unresolved access and coverage

The official [2026 Analytics](https://www.kaggle.com/competitions/nfl-big-data-bowl-2026-analytics/data) description lists 2023 weeks 1–18 input/output files, pre-throw offensive/defensive roles and CC BY-NC 4.0. Its file explorer requires agreement to competition rules. The [Prediction](https://www.kaggle.com/competitions/nfl-big-data-bowl-2026-prediction/data) description also lists 2023 files; additional evaluator assets are not evidence of additional seasons. The [NFL overview](https://operations.nfl.com/programs-initiatives/innovation/big-data-bowl) mentions a broader 2023/2024 scope, so the actual downloaded manifest must resolve that discrepancy.

No external defender trajectories were acquired: there is no configured Kaggle login here, and no account or rules acceptance has been performed. The full 2026 reuse terms were not retrievable in the source review. No unofficial mirror was substituted. [Download location and instructions](../data/external/bdb2026/README.md).

Input/output frame counters restart separately. Post-throw output is selective; do not assume every non-target receiver or defender continues. Match shared receiver coordinates against the supplied timestamped tracks before creating a common clock. Report which defenders are observed, select one at the pre-break anchor and retain that identity through a fixed-duration window. Use “nearest observed coverage defender” unless complete coverage or assignment evidence supports a stronger description. Predicting post-window distance conditional on starting distance is preferable to treating a raw difference score as free of shared measurement error.

**The current upper bound is much smaller than 106.** If the external release is 2023-only, 38 prospects are chronologically eligible, 28 have eligible local hitch opportunities, and **21 have both a preliminary curl measurement and eligible 2023 hitch routes (900 rows)**. Restricting to man coverage leaves **20 players / 224 rows**. These are local upper bounds; actual external-play overlap, timing and defender-window exclusions can only reduce them. No actual paired-window count is available.

No verified additional public raw Combine sensor cohort was found. AWS's public [Combine IQ announcement](https://aws.amazon.com/blogs/media/beyond-the-stopwatch-inside-the-nfls-new-interactive-combine-dashboard/) describes summary statistics, which cannot recreate the proposed braking trajectory.

## Decision and next gate

The public context additions are feasible. The current braking metric needs further validation. The older tracking release could support a focused mechanism check, but available evidence does not support presenting it as an expanded independent prospect sample or replacing the completed study with a proven better model.

The next required input is the official 2026 tracking archive and its applicable reuse rules. Once available, count actual matching players/plays, align clocks, and measure complete fixed-duration receiver-defender windows. Only then can a precision simulation or benchmark design be grounded in the new NFL outcome. No power claim, causal conclusion or improvement in prize chances has been demonstrated by this audit.

## Reproduction

```sh
python scripts/audit_combine_braking.py
python scripts/audit_external_overlap.py --scan-local-tracking
python -m pytest -q
```

The public downloader reuses existing files and records hashes; `--refresh` explicitly replaces them from the documented URLs. External sources can change, so retain the manifest and input snapshot when comparing runs. No new package dependencies are required. These audit outputs are separate from the eight-figure, 1,608-word submission and its verified notebook.
