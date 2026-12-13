"""Render the short submission draft directly from computed results."""

from __future__ import annotations

import json
from pathlib import Path
import re

import pandas as pd


def submission_limits(text: str, filename: str) -> dict:
    """Check the author's eight-visual budget and leave room for Kaggle's editor."""
    words = len(text.split())
    # Also count number fragments, hyphens, alt text, links and paths separately.
    strict = len(re.findall(r"[^\W_]+", text))
    images = re.findall(r"!\[Figure (\d+)\. [^\]\n]+\]\(outputs/figures/[^)\n]+\.png\)", text)
    if max(words, strict) >= 2000:
        raise ValueError(f"Trim the article before submission. Counts are {words} and {strict}.")
    if (images != list("12345678") or text.count("![") != 8 or
            re.search(r"(?im)^\s*\|? *:?-{3,}:? *\||<(?:table|img|figure)\b", text)):
        raise ValueError("Use exactly the eight numbered PNG figures and no other tables or images.")
    return {"file": filename, "words": words, "strict_word_count": strict,
            "figures": len(images), "word_count_method": "Whitespace and separate alphanumeric runs, including all Markdown"}


def write_report(work: Path, figures: list[dict]) -> dict:
    models = pd.read_csv(work / "outputs/models/model_metrics.csv")
    gains = pd.read_csv(work / "outputs/models/model_improvements.csv")
    holdout = pd.read_csv(work / "outputs/models/class_holdout_improvements.csv")
    sensitivity = pd.read_csv(work / "outputs/sensitivity_no_game_geometry/model_improvements.csv")
    validation = json.loads((work / "outputs/validation/validation_summary.json").read_text())
    robustness = json.loads((work / "outputs/robustness/robustness_summary.json").read_text())
    review = json.loads((work / "outputs/review/review_summary.json").read_text())
    direction_check = json.loads((work / "outputs/diagnostics/turn_direction.json").read_text())
    directions = pd.DataFrame(direction_check["groups"]).set_index(["outcome", "direction"])
    card = pd.read_csv(work / "outputs/review/review_cards.csv").set_index("nfl_id").loc[review["default_player_id"]]
    case_trials = pd.read_csv(work / "data/derived/combine_attempts.csv")
    case_trials = case_trials[case_trials.nfl_id.eq(review["default_player_id"])
                              & case_trials.qc_status.eq("ok") & case_trials.exit_distance_05.notna()].copy()
    case_trials["order"] = pd.to_datetime(case_trials.break_timestamp, format="ISO8601", utc=True)
    case_trials = case_trials.sort_values("order")
    first, second = case_trials.iloc[0], case_trials.iloc[1]
    samples = validation["samples"]
    movement, separation = samples["movement"], samples["separation"]

    def result(outcome, baseline="traditional", subset="all", frame=gains):
        return frame.loc[frame.outcome.eq(outcome) & frame.baseline.eq(baseline)
                         & frame.subset.eq(subset) & frame.augmented.eq("sensor")].iloc[0]

    def interval(row, digits=4):
        return (f"{row.rmse_improvement:+.{digits}f} yd "
                f"(95% interval {row.ci_low:+.{digits}f} to {row.ci_high:+.{digits}f})")

    def rmse(outcome, variant):
        return models.loc[models.outcome.eq(outcome) & models.subset.eq("all")
                          & models.model.eq(variant), "player_weighted_rmse"].iloc[0]

    def figure(number, caption):
        item = next(f for f in figures if f["number"] == number)
        return f"![Figure {number}. {item['title']}]({item['file']})\n\n*Figure {number}. {caption}*"

    move = "game_exit_distance_05"
    sep = "separation_at_pass_forward"
    timing = validation["release_timing"]
    targets, other = timing["targeted"], timing["untargeted"]
    full = targets["complete_movement"]
    thresholds = targets["thresholds"]
    repeats = validation["repeat_attempts"]
    feature_qc = json.loads((work / "data/derived/feature_summary.json").read_text())
    model_check = json.loads((work / "outputs/models/model_summary.json").read_text())
    original = pd.DataFrame(model_check["uncentered_separation_check"]["gains"])
    partitions = pd.DataFrame(robustness["partition_summary"])
    rookie = pd.DataFrame(robustness["rookie_comparisons"])
    rookie_held = pd.DataFrame(robustness["holdout_comparisons"])

    def extension(frame, outcome, baseline="traditional"):
        return frame[frame.outcome.eq(outcome) & frame.baseline.eq(baseline)
                     & frame.augmented.eq("sensor")].iloc[0]

    context_check = extension(partitions, sep, "context")
    rookie_move, rookie_test = extension(rookie, move), extension(rookie_held, move)
    rookie_rmse = pd.read_csv(work / "outputs/robustness/rookie_cv_metrics.csv").set_index(["outcome", "model"]).rmse
    associations = pd.DataFrame(validation["traditional_associations"]).set_index(["x", "y"])
    sensitivity_rho = [r["spearman_rho"] for r in validation["measurement_sensitivity"]]

    def assoc(x, y="combine_exit_distance_05"):
        row = associations.loc[(x, y)]
        return f"ρ={row.spearman_rho:.2f}, n={int(row.n_players)}"

    illustrated = next(item for item in figures if item["number"] == 8)["example"]
    lag = illustrated["throw_after_break"]
    target_status = "was targeted" if illustrated["targeted"] else "was not targeted"
    before = result(sep, "geometry", "targeted_before_endpoint")
    later = result(sep, "geometry", "targeted_at_or_after_endpoint")
    # Do not silently carry narrative claims to a revised data release.
    comparisons = [result(outcome, base, frame=data)
                   for outcome in [move, sep] for base in ["traditional", "geometry"]
                   for data in [gains, sensitivity, holdout]]
    comparisons += [before, later, rookie_test, extension(rookie, sep), extension(original, sep, "geometry")]
    opposite = directions.loc[(sep, "opposite")]
    comparisons += [directions.loc[(move, side)] for side in ("same", "opposite")]
    comparisons.append(directions.loc[(sep, "same")])
    if (not all(row.ci_low <= 0 <= row.ci_high for row in comparisons)
            or not (lag < 0 and context_check.maximum_improvement < 0 and review["repeat_all_same_day"])
            or opposite.ci_low > 0 or movement["players"] != separation["players"]
            or not (rookie_move.ci_low > 0 and rookie_rmse.loc[(move, "sensor")] > rookie_rmse.loc[(move, "intercept")])
            or before.routes != targets["before_endpoint"] or before.routes + later.routes != targets["routes"]
            or separation["routes"] != targets["routes"] + other["routes"]):
        raise ValueError("Evidence changed. Review the interpretation and counts before publishing.")
    text = f"""# Was the ball already out?

**What half a second on a Combine speed-out can tell us about an NFL receiver**

A scout sees a receiver burst out of his break. The game chart shows separation at the throw. How much credit should the break get if the quarterback had already let go?

On **{targets['before_endpoint']} of {targets['routes']} targeted NFL OUT routes ({targets['share_before_endpoint']:.1%})**, the ball was already out by the time the receiver was half a second past the turn midpoint. That count excludes throws exactly at the half-second mark. Measuring the same movement at the Combine gave no clear improvement in predicting NFL movement or separation for unseen receivers.

Start with two speed-outs by {card['name']}. He entered at {first.entry_speed:.2f} and {second.entry_speed:.2f} yards per second, yet moved {first.exit_distance_05:.2f} and {second.exit_distance_05:.2f} yards sideways. His exit angles were {first.turn_angle:.1f}° and {second.turn_angle:.1f}°. A quarter-yard difference between prospects can also show up between two attempts by one receiver.

{figure(1, 'The diamond starts the clock. Dots are 0.1 seconds apart. Brackets show lateral progress on a common scale. The example is closest to the median among repeat participants with at least 20 complete NFL movement routes.')}

**Measure the same turn twice**

[Earlier work on speed-outs](https://github.com/usufalbaz/nfl-big-data-bowl-2027-ktd) uses average separation at release. I ask two questions. Does progress add information beyond how fast and at what angle the receiver turned? Had that movement happened by the time separation was recorded?

The [NFL Big Data Bowl 2027 files](https://www.kaggle.com/competitions/nfl-big-data-bowl-2027/data) link {validation['combine_players']} wide receivers by player ID across 2023–2025. All {validation['combine_attempts']} measured Combine speed-outs went left. Each player contributes his median. Game, play and player IDs identify regular-season routes.

I smooth 10 Hz positions with a five-frame quadratic filter. The midpoint is the first sustained crossing of 45° away from the reference direction. At the Combine, the reference follows the receiver's initial straight path. In games, it points downfield. **Progress** is the sideways displacement in the detected turn direction over the next five frames. A rounded break qualifies. Tracking cannot pinpoint a foot plant.

I kept non-nullified OUT routes from wide or slot alignments. The detector requires a forward approach and lateral exit, 2–20 yards downfield from the receiver's snap position and 0.6–4.5 seconds after the snap. I stop the track at the first arrival, contact or terminal event. I flagged {review['interior_turn_flags']} initial turns toward the field interior and retained them.

{figure(2, 'Both outcomes start with the usable cuts. They overlap on ' + format(timing['movement_and_separation'], ',') + ' routes. A pass can occur before the full movement window is observable.')}

**NFL movement** uses the same half-second measure on {movement['routes']:,} routes, including {timing['movement_sacks']} sacks and {timing['movement_scrambles']} scrambles. **Separation** uses the supplied distance to the nearest defender at release on {separation['routes']:,} routes with a verified forward pass. I excluded {feature_qc['untimed_supplied_separations']} supplied gaps without verified timing. Each outcome covers {movement['players']} receivers. Individual contributions range from {movement['routes_per_player']['minimum']:.0f} to {movement['routes_per_player']['maximum']:.0f} movement routes and {separation['routes_per_player']['minimum']:.0f} to {separation['routes_per_player']['maximum']:.0f} timed routes.

**What the stopwatch misses**

Progress tracked entry speed ({assoc('combine_entry_speed')}) more closely than the 40 ({assoc('forty')}), ten-yard split ({assoc('ten_yd_split')}), three-cone ({assoc('three_cone')}) or shuttle ({assoc('short_shuttle')}). As a sensor check, higher peak speed during the dash accompanied faster official 40 times ({assoc('forty','dash_peak_speed')}).

{figure(3, 'Each point is one receiver. Spearman ρ compares ranks using available pairs. The tracking files lack the official laser start, so the dash check uses peak speed.')}

**Put the throw on the same clock**

Of the {targets['routes']} targets, {targets['before_midpoint']} releases preceded the midpoint and {targets['during_window']} came during the half-second. Another {targets['at_endpoint']} occurred exactly at its endpoint. The share strictly before the endpoint was {targets['share_before_endpoint']:.1%} (95% receiver-bootstrap interval {targets['ci_low']:.1%} to {targets['ci_high']:.1%}) versus {other['share_before_endpoint']:.1%} on {other['routes']:,} untargeted routes. Target status describes the play and never enters the predictors.

Giving all {targets['players']} targeted receivers equal weight yields {targets['equal_player_share']:.1%}. Requiring a complete movement window gives {full['before_endpoint']}/{full['routes']} ({full['share_before_endpoint']:.1%}). Moving the endpoint one frame earlier or later gives {thresholds['0.4']['share_before_endpoint']:.1%} and {thresholds['0.6']['share_before_endpoint']:.1%}. The exact fraction depends on where we stop the clock.

{figure(4, 'Count the first two rows to find releases before +0.5 seconds. The timing audit is exploratory. A play may contribute multiple routes. Coverage, route design and quarterback choices shape both timing and target selection.')}

**Which information helps on an unseen receiver?**

I compared four ridge regressions on identical routes and receiver splits for each outcome.

1. **Game context** includes team, opponent, coverage, alignment, motion, cushion, down, distance, season, draft class, experience, break depth, NFL entry speed and exit angle. Separation also uses time to throw and release timing relative to the turn.
2. **Traditional** adds official drill times, height, weight, draft position and undrafted status. Training folds supply missing-test medians and missingness indicators.
3. **Geometry** adds Combine entry speed and exit angle.
4. **Full** adds Combine progress. For separation it also lets progress interact with release timing. I centered progress on training receivers after finding the raw product nearly duplicated timing. The notebook preserves the original check.

Five folds hold out whole receivers across seasons. Three inner folds select the penalty. Each receiver gets equal total weight in training and scoring. I compare root mean squared error (RMSE) in yards. Positive reductions favor the full model. The 95% intervals use 2,000 paired receiver resamples of held-out errors, conditional on fitted models. They omit refitting and shared-game uncertainty.

**The full model barely changed error against traditional inputs.** Movement went from {rmse(move,'traditional'):.4f} to {rmse(move,'sensor'):.4f} yards and separation from {rmse(sep,'traditional'):.4f} to {rmse(sep,'sensor'):.4f}. Game context alone had the lowest separation error ({rmse(sep,'context'):.4f}). It beat the full model across all {int(context_check.repeats)} fold assignments on these same receivers.

Beyond geometry, the reduction was {interval(result(move,'geometry'))} for movement and {interval(result(sep,'geometry'))} for separation. Both intervals cross zero.

{figure(5, 'Each row compares a different baseline with the same full model. The bottom row tests progress beyond entry speed and angle. Read the yard scales separately.')}

Could progress help when the throw comes late enough? Among targets, the reduction beyond geometry was {interval(before,3)} before the endpoint and {interval(later,3)} on the remaining {int(later.routes)} routes. These exploratory slices reuse held-out predictions. The apparent sign change is too uncertain to support different grades.

**Stress tests**

Game geometry can occur after release and overlaps the movement outcome. This makes the comparison retrospective. Removing NFL entry speed, angle and depth left both traditional-to-full intervals crossing zero. So did training through 2024 and testing {int(result(move,frame=holdout).players)} rookies in 2025.

Neither NFL turn direction showed a clear gain from adding progress. On the {int(opposite.routes):,} routes turning opposite the Combine drill, the estimated reduction in separation error was {interval(opposite,3)}. This exploratory split cannot establish a difference between directions.

I also tried a separate post-draft forecast of rookie averages using only Combine and draft data. Requiring five routes left {int(rookie_move.players)} receivers per outcome. Movement improved by {interval(rookie_move)} over traditional inputs in cross-validation. Yet predicting the training mean did slightly better ({rookie_rmse.loc[(move,'intercept')]:.3f} versus {rookie_rmse.loc[(move,'sensor')]:.3f} yards). On {int(rookie_test.players)} held-out 2025 rookies the improvement was {interval(rookie_test)}. Separation showed no clear gain.

{figure(6, 'The top row refits the route models on ten splits of the same players. The bottom row tests the exploratory rookie forecast. Both compare traditional inputs with the full model for that task.')}

Moving the midpoint by one frame or measuring 0.3 or 0.7 seconds barely changed player rankings (ρ={min(sensitivity_rho):.3f}–{max(sensitivity_rho):.3f}). Repeating the drill was different. The {repeats['paired_players']} same-day pairs had ρ={repeats['spearman_rho']:.2f} and a mean absolute change of {repeats['absolute_difference_yd']['mean']:.3f} yards. For scale, the standard deviation of all player medians was {validation['primary_progress_yd']['sd']:.3f} yards. Execution, geometry and protocol could all contribute.

{figure(7, 'The diagonal marks identical attempts. Stable results from remeasuring a rep do not establish that a player will reproduce it on another day.')}

**Monday film review**

On play {illustrated['play_id']} against {illustrated['opponent']}, {illustrated['name']} {target_status}. The quarterback threw {abs(lag):.1f} seconds before his turn. The {illustrated['separation_at_pass_forward']:.2f}-yard gap already existed. His next {illustrated['game_exit_distance_05']:.2f} yards of lateral progress came too late to explain it.

{figure(8, 'The diamond marks release. Orange shows the measured window. Both panels share a scale and midpoint. The receiver is closest to median Combine progress among those with at least 20 routes with both outcomes. This is his first such route.')}

- **Before the turn**, rewind to alignment, cushion and leverage. Grade the approach separately.
- **During the turn**, freeze at release. Credit only the movement already visible when discussing that gap.
- **At or after the endpoint**, follow the same defender through the turn on film. Check for a coverage exchange before crediting the receiver.

For a prospect visit, request repeat speed-outs in both directions at similar depths and entry speeds. I would leave a close draft grade unchanged on one rep. {review['single_attempt_players']} prospects have only one attempt and {review['players_without_usable_nfl_cuts']} lack a usable NFL cut. Unequal opportunities, sparse agility tests, scheme and selective loss of short windows limit generalization. These comparisons cannot establish causation or rule out smaller effects.

The attached notebook regenerates the figures, measurements and checks from the official competition files.
"""
    limits = submission_limits(text, "writeup.md")
    (work / "writeup.md").write_text(text.strip() + "\n")
    return limits
