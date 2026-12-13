# Official 2026 Analytics archive audit — 2026-10-28

**Follow-up, 2026-10-29:** receiver/defender windows have now been checked. The strict HITCH definition leaves six windows / five receivers; the existing OUT anchor yields 146 complete prethrow windows / 24 receivers. The [window audit](defender_window_audit.md) supersedes the pending-window statements in this earlier acquisition report.

## Decision

The supplied archive resolves the missing defender-tracking input. It supplies exact, synchronized receiver overlap for a useful descriptive extension, but does not enlarge the number of independent Combine prospects beyond the previously anticipated 2023 cohort. No new Combine-to-NFL model or separation finding has been fitted. Complete braking-and-defender windows remain unvalidated.

The archive was moved from the author's Desktop into `data/external/bdb2026/nfl-big-data-bowl-2026-analytics.zip`, retaining its bytes. ZIP CRC checks passed. Its SHA-256 is `360a32614d528e69220cacb39f6beddc580bfd2b9818c22194f1c3c394ccc1a1`. The [manifest](../outputs/external_audit/bdb2026/archive_manifest.json) records every member's SHA-256, size, schema, row count and missingness. This is the user-provided official download; no unofficial mirror, account creation, rules acceptance, or publication was performed.

## Actual contents and schemas

The 107,953,117-byte ZIP contains 37 CSVs with 863,837,579 uncompressed bytes: 18 input files, 18 output files and one supplementary table. Members are read inside the ZIP without extracting or executing content.

- **Input tracking:** 4,880,579 rows, 173,150 player/play trajectories, 14,108 plays. Files cover **2023 weeks 1–18 only**. The 23 columns include numeric `game_id`, `play_id`, `nfl_id`, file-local `frame_id`, player identity/role/side, play direction, raw `x/y`, speed, acceleration, direction and orientation. `player_to_predict` determines selective output membership; it is not an input inclusion rule. Output duration and future ball landing coordinates are not valid pre-break predictors.
- **Output tracking:** 562,936 rows, 46,045 player/play trajectories. Its six columns are `game_id`, `play_id`, `nfl_id`, `frame_id`, `x`, `y`. Every output identity is present in input. There are 14,108 targeted receiver trajectories and 31,937 selected coverage-defender trajectories. Other route runners are absent from output.
- **Supplementary metadata:** 18,009 unique `(game_id, play_id)` rows and 41 columns. There are 14,108 plays from 2023 and 3,901 from 2024 weeks 14–18. **Those 2024 metadata rows have no accompanying 2024 tracking files.** Target-route labels describe the targeted receiver; use the supplied 2027 player-play labels for each cohort receiver's HITCH classification. Realized play results, EPA and other future information are not pre-break context.

All 219,195 input/output trajectories have unique, contiguous frame IDs and finite coordinates. Input role/side/position/direction/prediction-flag metadata are constant within each trajectory. Players within a play share the same first/last frame counter in each phase. These checks establish clock consistency, not complete player coverage.

Defender coverage is selective: 9,547 of 14,108 plays contain seven observed defenders, while only six contain eleven. One play contains none. Use **nearest observed coverage defender** unless fuller evidence supports assignment or all-defender claims. Do not treat the closest observed defender as necessarily the receiver's assigned cover player.

## Exact joins and usable receiver overlap

Join numeric `(game_id, play_id, nfl_id)` to the existing non-nullified regular-season WR/slot HITCH cohort. Names are not join keys. NFLverse string game IDs belong to another namespace and map through `old_game_id`. Season comes from the supplied season table and verified archive file metadata: January 2024 dates can belong to season 2023.

| Coverage stage | Receivers | Receiver-route observations |
|---|---:|---:|
| Eligible local HITCH observations in 2023 | 28 | 1,183 |
| Matching archive input with verified coordinate alignment | 28 | 915 |
| Aligned input plus measurable preliminary Combine curl segment | 21 | 702 |
| Above, restricted to man coverage | 20 | 171 |
| Matching receiver output, before any Combine requirement | 24 | 211 |

The 915 aligned routes cover 910 distinct plays and 198 games: 211 targeted and 704 untargeted receiver opportunities. All role, direction and season checks agree. The 702 curl-overlap routes cover 701 plays and 171 games; per-player route counts range from 5 to 94, with median 23. These remain **upper bounds on complete braking/defender windows**, not a claim of statistical power. Route counts do not create additional independent Combine prospects.

Full [sample funnel](../outputs/external_audit/bdb2026/sample_funnel.csv), [per-player coverage](../outputs/external_audit/bdb2026/per_player_coverage.csv), and [summary](../outputs/external_audit/bdb2026/summary.json).

## Clock verification

The audit searches integer 10 Hz offsets using raw receiver coordinates only. Before inspecting alignment results, it specified at least 10 matching frames and 80% external-track overlap, RMSE at most 0.03 yards, maximum point error at most 0.06 yards, and at least 0.02 yards between the best and next-best offset's RMSE. These are matching tolerances, not sensor-accuracy estimates. Local clocks must stay within 0.006 seconds of the fixed grid without accumulated drift; timestamps are reconstructed with integer milliseconds.

**All 915 inputs match every external receiver frame exactly: zero coordinate residual, 100% trajectory overlap.** The smallest runner-up RMSE margin is approximately 0.070 yards. Multiple cohort receivers on the same play agree on the clock. In all 915 cases, input frame 1 corresponds to the snap, and the final input frame is **0.1 seconds before `pass_forward`**. These are observed results, not assumptions made to obtain alignment.

Output restarts its counter at 1. Of the 211 shared receiver outputs, 117 are long enough for independent alignment under the predeclared ten-frame criterion; 94 are shorter. A separate check tests every output coordinate on the continuation clock inferred from input. All 211 match exactly, with output frame 1 at `pass_forward`, one frame after the final input. Short outputs are described as input-anchored continuation checks, not independent clock estimates. Missing output for untargeted receivers is not filled or inferred.

AI_TEAM independently reviewed schemas and alignment code. Review caught float-second timestamp rounding and an insufficient accumulated-clock check; integer ticks and synthetic drift tests now protect the boundary mapping. All 121 project tests passed. Existing submission source, writeup and notebooks remain byte-identical.

## Remaining scientific checks

The acquisition and coordinate-alignment barriers are resolved. Next, validate a receiver-only NFL HITCH break anchor, censor at terminal events before smoothing, and require complete fixed-duration receiver/defender windows. Select the observed defender at the pre-break anchor and retain that identity throughout the window; report nearest-player switches and selective output loss. Do not replace missing defenders with whichever player becomes nearest later.

The earlier Combine curl measurement sensitivity is unchanged. A stable Combine measure and adequate complete-window coverage must both be demonstrated before modeling incremental value. The already-examined 2025 class cannot become an untouched confirmation set, and this archive provides no 2024/2025 tracking expansion. No predictive improvement, causal effect, or improvement in prize chances follows from this coverage audit alone.

## Reproduction and publication

```sh
python scripts/audit_bdb2026.py
python -m pytest -q
```

Paths default to the project directory; `--root` and `--archive` accept alternatives. The audit uses the existing eligible-route and preliminary Combine audit outputs. No additional dependency, credential or download is needed. Private coordinate caches are written under `data/cache/bdb2026/`; audit exports are under `outputs/external_audit/bdb2026/`.

Source: National Football League, *NFL Big Data Bowl 2026 – Analytics*, [official Kaggle competition](https://www.kaggle.com/competitions/nfl-big-data-bowl-2026-analytics/data), CC BY-NC 4.0 and the [supplied rules](../rules/nfl-big-data-bowl-2026-analytics-rules-as-provided.txt). The rules support noncommercial academic analysis while restricting raw-data redistribution. Preserve source/license notices and identify transformations. Public code should reference authorized official inputs; do not publish the ZIP, raw CSVs or coordinate caches as separate datasets. Final Kaggle input access and output packaging remain to be checked by the manual publication workflow.
