# Verification record for December 12, 2026

This is a local reproduction of the University Track candidate. The supplied [directions](../nfl-big-data-bowl-2027.md) and [rules](../rules/nfl-big-data-bowl-2027-rules.md) govern the manual submission.

## Current results

| Local verification | Result |
|---|---|
| Unit and integration checks | 195 passed |
| [2027-only notebook](../outputs/notebook_verification.json) | 33 cells, zero errors, 14 matched result files, 8 matching inline PNGs and captions |
| [Two-source notebook](../outputs/external_audit/defender_notebook_verification.json) | 38 cells, zero errors, 18 matched result files, 8 matching inline PNGs and captions |
| [Full article](../writeup_defender_extension.md) | 1,715 whitespace tokens, 1,915 alphanumeric runs including all Markdown, 8 figures, no tables |
| [Primary article](../writeup.md) | 1,583 whitespace tokens, 1,767 alphanumeric runs, 8 figures, no tables |
| [RouteLab data](../outputs/review_verification.json) | 106 receivers, 123 Combine traces, 2,929 NFL traces, 64 censored NFL movement windows |

Each verifier ran every cell from a fresh output folder with a nested sibling competition input mount. Both used the eight original 2027 CSVs, without a prebuilt frame cache. The two-source verifier mounted 18 extracted weekly tracking files and compared the resulting analysis with a direct ZIP run. Input hashes matched, the displayed article agreed with the saved Markdown, and the embedded PNGs matched the saved figures pixel for pixel. Numeric tolerance was `1e-10`. The final cleanup cell removed private tables, raw caches and the viewer in both runs. The [aggregate diagnostics](../outputs/diagnostics/aggregate_evidence.json) remain available to inspect.

The primary player folds held out every season for each receiver. An independent recalculation from the predictions reproduced the target splits, root mean squared errors and bootstrap intervals. Context alone beat the full separation model in ten of ten refits on the same receivers. The original uncentered comparison is retained in the aggregate evidence. See the [change log](analysis_plan.md) for how centering affects ridge.

The viewer data were checked against the private analysis table and trials. The observation text was also exercised in Node with a minimal document stub for every NFL route and the 29 players without qualifying NFL routes. The observed pass markers, target labels and half-second endpoint logic matched across 2,571 timed routes and 657 targeted releases before the endpoint. This check did not retest the full browser interface.

The generated [manual checklist](submission_checklist.md) covers publication, input access and the 2027-only alternative. Hosted execution, cross-competition attachment, eligibility, identity verification, visibility and submission remain unverified. Nothing was posted.

## Historical record from October 26, 2026

The details below refer to that older build. Current output files have since been regenerated.

The analysis uses algorithm `out-cut-v2.2-midpoint`, primary seed 2027, and fixed exploratory partition seeds 2027–2036. The dated 2026-10-24 review bundle preserves the initial study.

- `PYTHONPATH=src .venv/bin/python -m pytest -q`: **102 passed**. Analytic trajectories test turn geometry, transformations, timing boundaries and censoring. Model tests cover whole-player splits, weighting, feature restrictions and chronological holdouts. New tests cover team identity, rookie-only target construction, forecast predictor restrictions and display coordinates/censoring.
- `python -m wrstudy.pipeline`: completed extraction, validation, primary models, geometry-exclusion sensitivity, ten partition refits, rookie forecasts, review appendix, eight figures and the writeup. Runtime versions and source hashes are in `outputs/run_summary.json`.
- `python scripts/verify_notebook.py`: all **29 cells** executed in a fresh temporary output directory with spaces in its path, using no filtered-frame cache. **Zero errors and eight rendered figures.** Fourteen primary/sensitivity/robustness prediction and summary files match the package run within `1e-10`; source hashes and samples also match. The generated interactive HTML matches byte for byte. See `outputs/notebook_verification.json`.
- The evidence-viewer audit checks **all 3,052 displayed traces** (123 Combine attempts and 2,929 NFL routes): player identity, increasing time, zero-centered midpoint, agreement of the half-second endpoint with the reported metric within `1e-6` yards, and displayed coordinate bounds. All 64 censored NFL movement windows lack a half-second frame. See `outputs/review_verification.json`.
- Browser verification covered receiver and attempt selection, time scrubbing, absent NFL evidence, and a censored route beyond its last recorded frame. A narrow layout was visually inspected. The viewer is self-contained and loads no external scripts or assets.
- Team normalization preserves **3,274 route metadata rows / 78 players**, produces 32 opponent categories, and rejects invalid participant joins. Current data have no invalid participant or self-opponent links.
- Figures 1–5 retain the previously reviewed design; revised figures 6–8 were visually inspected for labels, clipping and agreement with computed results. The writeup contains **1,608 whitespace tokens including Markdown/captions**, eight figures and no tables.

The final samples are 106 Combine WRs with 123 attempts; 2,865 NFL movement outcomes from 76 players; and 2,571 separation outcomes from 76 players. The combined NFL player union is 77. Throw timing groups have 546 anticipatory, 1,100 early and 925 later routes. The separate rookie forecasts use 57 players per outcome, with 15 players in their 2025 holdout; these differ from the primary route model's 21-player class holdout.

AI_TEAM assisted with research, football/data review and statistical design. Independent review found the earlier terminal-event/timing repairs and the team alias issue. Its final numerical review found no material contradiction between the revised writeup and current output files; attribution polish was applied. New extensions are labeled exploratory and the original hypothesis remains fixed. The rookie movement CV gain is retained alongside its weaker intercept comparison and failure to recur in the 2025 holdout.

Not verified: execution on Kaggle's hosted runtime, public notebook URL, competition submission, identity verification or University Track eligibility. Publication is deliberately left to the author. The locally executed notebook and upload instructions are ready for that manual step.
