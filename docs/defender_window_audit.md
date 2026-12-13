# Defender-window feasibility and validation — 2026-10-29

## Decision

Use the external tracking as an exploratory validation supplement to the existing OUT study. The proposed strict prethrow HITCH stop-and-return measurement is not viable for a player-level model in these data: only four receivers have both a qualifying window and a measurable preliminary Combine curl. This rejects that particular operational definition, not all braking hypotheses. No new predictive model or Combine–NFL association was fitted.

This supplement preserves the primary turn detector and does not fit predictors. The December review of the primary model is documented in the [analysis plan](analysis_plan.md). The supplement checks what a separation measure means and which plays can support it.

## HITCH feasibility result

From 915 exactly aligned HITCH routes / 28 receivers, require a receiver-only downfield apex, a visible return, and all validation/smoothing support before the throw. The geometric rule is fixed before computing defender separation. It excludes stationary stops without a return and early throws; exclusions are not player-performance grades.

The result is **six complete windows / five receivers**, including **five windows / four receivers** with measurable Combine curl attempts. Only two of those windows are man coverage. Four complete windows are untargeted and two targeted. The throw follows the apex by a median 2.5 seconds: this is visibly a late-developing subset, not ordinary quick-game HITCH execution.

Five receiver-only illustrations were selected by detector status and coverage/target stratum using the lowest player/play keys, without consulting defender outcomes. Visual inspection supported the recorded geometry and exposed the timing/definition restriction. Fifteen synthetic tests verify known apex recovery, mirroring, censoring, missingness, multiple turns, fixed defender identity and incomplete windows. A test caught future missing values affecting prethrow eligibility; kinematic checks now occur after censoring.

See [specification](../outputs/external_audit/hitch_windows/specification.md), [summary](../outputs/external_audit/hitch_windows/summary.json), and [all-player counts including zero windows](../outputs/external_audit/hitch_windows/per_player_windows.csv). Existing Combine measurement-sensitivity concerns remain unresolved.

## OUT validation result

The alternative uses the existing **out-cut-v2.2-midpoint** anchors without selecting a new movement metric. It has 522 exact archive matches / 28 receivers. The original detector is rerun using only prethrow coordinates and must reproduce the same timestamp. Its full smoothing/geometry support must precede the throw and terminal events.

| Verified coverage | Routes | Receivers |
|---|---:|---:|
| Matched and coordinate-aligned OUT inputs | 522 | 28 |
| Complete prethrow fixed-defender windows | 146 | 24 |
| Complete man-coverage windows | 30 | 14 |
| Complete targeted windows | 30 | 16 |
| Complete untargeted windows | 116 | 21 |

The window spans midpoint −0.5 through +0.5 seconds. Select the **nearest observed coverage defender** at its start, retain that numeric ID, and require all eleven raw-coordinate observations. No missing frame is interpolated and no output-phase player is substituted.

In **32 of 146 windows**, the identity of the nearest observed defender changes during the turn. The endpoint check added on December 12 confirms that those same 32 windows also finish with a different closest observed defender. In 14 windows the initial defender was farther away at the end, even as the distance to the nearest observed defender decreased. Both distances start from the same gap. They answer different questions at the endpoint.

The window includes only 5–8 observed coverage defenders. Among the 32 changes, the median endpoint distance to the initial defender exceeded the closest observed distance by 2.82 yards when calculated as a paired difference. Defender identity alone cannot establish assignment, a coverage exchange or a causal effect. The script requires exactly 18 distinct 2023 weekly input CSVs in the supplied 2026 Analytics release.

Receiver counts range from 1 to 16 windows, with median 4.5. The prethrow support requirement favors later throws, and 116 of the 146 windows are untargeted. These selected observations do not support precise prospect rankings.

## Timing and independent checks

For ±0.1-second anchor shifts, the baseline defender ID stays fixed. All 146 support the earlier shift; **133 support both shifts and 13 lose later support**. Among the 133 two-sided cases, the median maximum change in measured distance gain is **0.300 yards**. Across all 146 using whichever shifts are available, it is 0.306 yards; these summaries must not be confused. This is a timing stress test, not a confidence interval or a measurement-error estimate.

An independent AI_TEAM reviewer recomputed three deterministic examples directly from raw caches: the lowest key, the first nearest-identity switch, and the first man-coverage case. Every eleven-frame window preceded the throw; selected identities and endpoint distances/changes agreed to 1e-12. The full project suite passed **139 tests** before companion-notebook verification.

## Reproduction and provenance

The October 29 version had 1,797 words and eight figures. A clean run reproduced 18 primary, sensitivity, robustness and defender CSVs at 1e-10 tolerance. Its 142 tests included output ownership and source preservation. The dated local archive preserves that version.

For the current candidate, see the [writeup](../writeup_defender_extension.md), [two-source notebook](../notebooks/wr_defender_validation.ipynb) and [notebook verification record](../outputs/external_audit/defender_notebook_verification.json). The verification compares the displayed article and images to their saved versions and checks the new aggregate results by NFL turn direction.

The OUT script rebuilds its archive indexes directly from official input CSVs. It accepts either the ZIP or its extracted folder, hashes the actual input bytes on each run, and requires no prior HITCH audit, NFLverse download, or saved defender index:

```sh
python scripts/audit_out_defender_windows.py --tracking-input path/to/official/2026/zip-or-folder
python -m pytest -q
```

It uses the primary pipeline's `data/derived/analysis_plays.parquet` and `data/cache/out_tracking.parquet`. The companion notebook rebuilds those from the official 2027 files before running the extension. The [source manifest](../outputs/external_audit/out_defender_windows/source_manifest.json) and [summary](../outputs/external_audit/out_defender_windows/summary.json) record source, intermediate and code hashes. The HITCH audit additionally rejects cached inputs that differ from its upstream recorded hashes.

All raw coordinates and row-level audit files remain local or inside the authorized competition workflow. No archive, notebook or writeup has been published. The supplied 2027 requirements remain the submission authority; [source-specific access and reuse review](bdb2026_archive_audit.md) still applies.
