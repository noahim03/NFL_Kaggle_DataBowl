# WR cut recovery and NFL throw timing

Status: exploratory study specification, fixed before predictive modeling on 2026-10-23.

## Question

Does movement immediately after a Combine speed-out cut add information about NFL OUT-route execution and separation when the quarterback releases the ball soon after the break?

The study is observational. A more useful metric, a null result, or a data-quality limitation are all valid outcomes. We will not search many metrics and present the best one as prespecified.

## Population and measurement

- Combine position WR, NFL roster position WR; exclude converted TE Elijah Higgins from the primary cohort.
- Combine years 2023–2025. Filter entity_type=PLAYER. Treat SPEED_OUT_LEFT and SPEED_OUT_ROUTE_LEFT as aliases; retain the original label and year for audits.
- NFL regular season only, route OUT, aligned WR or SLOT_WR, not nullified by penalty. Use all qualifying routes, not only targets.
- Detect the first sustained 45-degree departure from the incoming stem, an operational turn midpoint, using position trajectories in both settings. Require continuous 10 Hz frames, adequate observations before/after the turn, plausible turn angles, and forward progress into the route. Record explicit exclusions.
- Primary Combine feature: displacement perpendicular to the incoming stem, toward the OUT side, in the first 0.5 s after the turn midpoint, in yards. This is outward progress during turn execution, not a foot-plant or isolated muscle-power measure. Entry speed and heading change accompany this feature to distinguish progress from simply entering faster or making a shallower turn. Aggregate attempts by player median.
- Construct a matching NFL movement measure from raw tracking. Use the supplied separation_at_pass_forward as a secondary football outcome; incomplete defender tracking prevents recomputing all-defender separation.
- Construct throw_after_break from the raw pass_forward event and detected break timestamp. Negative values denote anticipatory throws. Do not interpret observed throw timing as exogenous or a causal intervention.
- Audit windows of 0.3 and 0.7 s as measurement sensitivity, not a search for the best predictive result. The primary window remains 0.5 s.

## Analysis

- Display the full eligibility funnel, per-player sample distribution, and coverage by draft year and experience. No claim of generalization to prospects without NFL route opportunities.
- Validate extracted movement using trajectory plots, frame continuity, repeat attempts when available, traditional 40 / 10-yard / cone / shuttle associations, and agreement with the analogous NFL movement. Missing drill times are not zero.
- Player-level cross-validation: all seasons and plays for a receiver remain in one fold. All imputers, encoders, scaling and tuning are fitted on training players only. Geometry is included as jointly adjusted covariates; there is no separate residualization step.
- Compare context-only, context plus traditional Combine measurements/draft position, and the same baseline plus Combine sensor features. Include a sensor-by-throw-timing interaction for the separation outcome. No NFL outcome may be part of a Combine predictor.
- Account for opponent, offensive team, coverage, WR/slot role, motion, route depth/geometry, cushion, down/distance, season and rookie versus later experience. These are observed-context comparisons, not pre-draft career-volume forecasts. Keep models small and regularized.
- Weight players equally in evaluation; report route-weighted results separately if used. Shrinkage/regularization and per-player counts protect against tiny samples.
- Report paired player-bootstrap intervals for out-of-fold error differences. These intervals condition on fitted fold models; say so. A draft-class holdout is a sensitivity analysis where sample sizes permit.
- Report both movement translation and separation results even when neither improves the baseline. Fixed seed 2027. Do not call associations causal or label players draft busts on this evidence.

## Measurement-development log (before predictive fitting)

2026-10-24: Initial local-curvature detector required 45 degrees of rotation within a short neighborhood and accepted only 11/123 Combine attempts. Visual inspection showed rounded, sustained turns in the rejected tracks. Replaced it with the first sustained 45-degree heading crossing, a definition that covers rounded and sharp routes without selecting on exit speed or NFL separation. The first revision accepted all 123 Combine attempts (106 players) and 2,870 NFL routes before a censor-boundary repair. No predictive results were examined to choose this change. Test geometry under rotations, reflections, translations, frame gaps, and post-terminal coordinate perturbations. Report +/-0.1 s anchor sensitivity. NFL filters use only observations before pass arrival/catch/contact/terminal events, including when smoothing.

## Review-driven corrections and sensitivity (after initial model results)

2026-10-24: The first predictive results showed no clear incremental value. Independent review identified an exact 0.5-second lag represented as 0.5000000000000004 and missing sack/slide terminal events. Round timestamp differences to six decimals (well below sensor precision); include qb_sack, qb_strip_sack, qb_slide, dropped_pass and touchback as censoring events. Add regression tests and regenerate every result. The final v2.2 extraction has 2,929 usable cuts, 2,865 complete movement outcomes and 2,571 separation/throw-timing outcomes. Each outcome has 76 players; the union has 77. These repairs are measurement validity corrections, not feature selection. The earlier 2,870 count in the development log refers to complete movement windows rather than all detected NFL cuts.

NFL geometry can overlap the outcome window. Add a transparently post-review sensitivity excluding game_entry_speed, game_turn_angle and break_depth from every model, preserving the metric, samples and folds. Constant empty preprocessing columns have zero centered contribution. Keep the primary context-adjusted results and report the sensitivity regardless of direction. Both specifications remain retrospective; throw timing is endogenous. Do not change the primary 0.5-second metric or select a new project based on these null results.

## Deliverables and boundaries

### Turn direction follow-up, 2026-11-27

This exploratory check follows review of the pooled results. The WR speed-out labels in the Combine source all specify left. Before scoring any NFL direction subset, check the rotational sense of the recorded drill paths against those labels. For NFL routes orient the downfield axis using play direction and classify each detected turn by its signed lateral displacement. Report both directions and both original outcomes using the original held-out predictions, with equal weight per receiver within each group. Compare the model with Combine entry speed and turn angle to the model adding half-second progress (and its throw-timing interaction for separation). Use 2,000 paired receiver bootstrap draws. The comparison describes performance within each direction. It cannot measure a receiver's bilateral Combine ability or establish a difference between directions. Retain every result.

### Extension specification, 2026-10-26 (before new fits)

The user requested a deeper winner-informed revision and will publish manually. Preserve the primary metric/outcomes; retain all new results regardless of sign. Correct observed LA/LAR aliases before opponent construction, keeping raw labels. The 2026-10-24 package is preserved in the dated review bundle.

- Refit the current conditional models with ten fixed outer-fold seeds 2027 through 2036, including inner preprocessing/tuning. Seed 2027 remains primary. Summarize median and full range of improvement as partition sensitivity, not a confidence interval or ten independent replications.
- Separately forecast each player's mean eligible rookie outcome with at least five routes for that outcome. One row per player; equal-player nested five/three-fold Ridge, intercept/traditional/geometry/sensor comparisons, and a 2025 holdout trained on 2023/24 rookies. Inputs are traditional tests/draft position and Combine features only; no NFL covariates, throw-timing interaction, future exposure or player identity. This is an opportunity-selected post-draft forecast, not a pure pre-draft evaluation or causal effect. No new minimum-route thresholds or feature searches will be added based on these results.
- Audit same-session repeat differences by draft year and show entry speed/angle alongside progress. Do not estimate population reliability from 17 selected repeated players or label all variation sensor noise.
- Default review-card receiver: closest to the median Combine metric among players with two attempts and at least 20 complete NFL movement routes, ties by NFL ID. Select chronological first routes/attempts, never outcome extremes. Availability thresholds are illustration rules, not validated reliability standards.
- Flag initial turns toward the field interior relative to the snap-side sideline for visual review; retain them in analysis because the intended route cannot be established without film.
- Eight numbered submission figures at most; long method and interactive inspection live in the notebook/appendix. Publication is manual by explicit user instruction.

- Reproducible Python package and CLI, frozen environment, source manifest, tests of substantive geometry and split behavior.
- A standalone Kaggle notebook that rebuilds derived data from the official competition input and runs top to bottom. No internet dependency for the initial analysis.
- At most eight numbered figures/tables in the writeup, fewer than 2,000 words; long code in the notebook appendix.
- Publication needs a verified Kaggle destination/account. Do not claim a notebook is public until the platform confirms it.
- Do not redistribute raw competition data. Outside data may be added only when it adds necessary context and satisfies the supplied rules; document URL, access date, license, joins and coverage.

## December 12 review of the analysis

These changes followed the initial results. The half-second feature, cut detector, population, outcomes, ridge penalty grid and held-out receiver design remain fixed.

- Require a single forward-pass tag after the snap and through the terminal boundary on a completion, incompletion or interception. This suppresses 11 spurious tags on sack/scramble routes in RouteLab. Seven tags came after censoring. Neither outcome sample changes. Keep untimed movement, and preserve the raw event status for inspection.
- Center Combine progress using the training receivers' mean inside each inner and outer fold before multiplying by the clipped throw lag. The raw product correlated 0.99762 with lag. Standardizing the raw product alone effectively introduced a second version of the same timing predictor into ridge. The main effects remain. The original separation fit is retained under `uncentered_separation_check` in the aggregate diagnostics. No seed or penalty was chosen from the final assessment.
- Compare the full model directly with context alone on the same predictions. Report this alongside both the traditional and geometry baselines even when the simpler comparison wins. Evaluate target status only after prediction. Extra contrasts have a separate random stream to preserve the earlier bootstrap sequence.
- Count verified releases strictly before midpoint +0.5 s in all timed, targeted and untargeted routes. A throw at exactly +0.5 s belongs to the at-or-after group. The historical 0–0.5 s model subgroup still includes its right endpoint. The timing audit resamples whole receivers 2,000 times and recomputes a route-weighted share. Equal-receiver, season, complete-window and one-frame endpoint checks describe sensitivity. These intervals omit shared-game dependence and uncertainty in the detected midpoint.
- Compare the distance to the original closest observed defender with the minimum observed gap at the window end. Same initial gap, fixed start identity, no substituted coordinates. This post-review diagnostic uses the existing selected 2023 windows. It has no role in fitting or selecting a model.

## File ownership during development

- Main agent: tracking extraction, package configuration, orchestration, notebook, README, source manifest, writeup.
- Modeling agent: src/wrstudy/modeling.py and tests/test_modeling.py.
- Review agent: method review and tests/test_tracking.py after the extraction interface is available; no production-code changes.

## Modeling interface

`run_models(plays: pandas.DataFrame, output_dir: pathlib.Path, seed=2027) -> dict` writes reproducible CSV/JSON results. It must gracefully return a clear insufficient-data result when too few players remain.

One row per (game_id, play_id, nfl_id), with player identifiers and context plus:

`combine_exit_distance_05`, `combine_entry_speed`, `combine_turn_angle`, `combine_cut_speed`, `combine_n_attempts`, `game_exit_distance_05`, `game_entry_speed`, `game_turn_angle`, `break_depth`, `throw_after_break`, `time_to_throw`, `separation_at_pass_forward`, `season`, `draft_year`, `experience_year`, `team_abbr`, `opponent`, `team_coverage_man_zone`, `lined_up_position`, `in_motion_at_ball_snap`, `cushion`, `down`, `yards_to_go`, `forty`, `ten_yd_split`, `three_cone`, `short_shuttle`, `combine_height`, `combine_weight`, `draft_overall_pick`, `undrafted`.

Some outcomes/covariates may be missing. Never silently require complete traditional agility tests. The extraction layer supplies QC flags and cohort selection; modeling must report any further exclusions.
