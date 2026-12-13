"""Fixed post-review checks: pre-NFL forecasts and partition sensitivity.

These exploratory extensions retain the original Combine metric. They are not
independent confirmations of the primary analysis. Synthetic inputs belong only
in tests; this module consumes the same audited competition-derived table.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

from .modeling import (ALPHAS, GEOMETRY, OUTCOMES, SENSOR, TRADITIONAL,
                       _bootstrap_difference, make_preprocessor, player_folds,
                       run_models)

FORECAST_VARIANTS = ("intercept", "traditional", "geometry", "sensor")
RAW_FORECAST_FIELDS = tuple(dict.fromkeys(
    [c for c in TRADITIONAL if c != "draft_pick_log"]
    + ["draft_overall_pick", *GEOMETRY, SENSOR]))
FORECAST_PREDICTION_COLUMNS = [
    "outcome", "nfl_id", "display_name", "draft_year", "routes", "games",
    "observed", "fold", *[f"pred_{v}" for v in FORECAST_VARIANTS],
]
FORECAST_COMPARISON_COLUMNS = [
    "outcome", "baseline", "augmented", "players", "routes", "baseline_rmse",
    "augmented_rmse", "rmse_improvement", "ci_low", "ci_high", "bootstrap_draws",
]
FORECAST_METRIC_COLUMNS = ["outcome", "model", "players", "routes", "rmse", "mae"]
PARTITION_COLUMNS = [
    "seed", "outcome", "baseline", "augmented", "players", "routes", "rmse_improvement",
]


def forecast_features(frame: pd.DataFrame, variant: str) -> pd.DataFrame:
    """Allow only information known by the end of the draft, before NFL play."""
    if variant not in FORECAST_VARIANTS:
        raise ValueError("Unknown pre-NFL model variant.")
    if variant == "intercept":
        return pd.DataFrame(index=frame.index)
    source = frame.copy()
    pick = pd.to_numeric(source.get("draft_overall_pick", pd.Series(
        np.nan, index=source.index)), errors="coerce")
    source["draft_pick_log"] = np.log1p(pick.fillna(300).clip(lower=0))
    if "undrafted" not in source:
        source["undrafted"] = pick.isna().astype(float)
    columns = list(TRADITIONAL)
    if variant in ("geometry", "sensor"):
        columns.extend(GEOMETRY)
    if variant == "sensor":
        columns.append(SENSOR)
    return source.reindex(columns=columns).apply(pd.to_numeric, errors="coerce").replace(
        [np.inf, -np.inf], np.nan)


def rookie_player_means(plays: pd.DataFrame, min_routes: int = 5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One observed rookie-season mean per player/outcome, with a count gate.

    The same outcome eligibility as the main study applies, including observed
    throw lag for the separation sample. That lag is never a forecast feature.
    Requiring five observed routes selects NFL opportunity; it does not make
    means noise-free or establish applicability to all Combine prospects.
    """
    if not isinstance(min_routes, (int, np.integer)) or min_routes < 1:
        raise ValueError("min_routes must be a positive integer.")
    required = {"nfl_id", "draft_year", "season", "experience_year", "game_id", "play_id",
                SENSOR, *GEOMETRY, *OUTCOMES, "throw_after_break"}
    missing = sorted(required - set(plays))
    if missing:
        raise ValueError(f"Missing rookie aggregation fields: {missing}")
    if plays.duplicated(["game_id", "play_id", "nfl_id"]).any():
        raise ValueError("Duplicate game/play/player keys in rookie aggregation.")
    rookie = plays.loc[plays.experience_year.eq(0) & plays.season.eq(plays.draft_year)].copy()
    rows, eligibility = [], []
    for outcome in OUTCOMES:
        columns = [outcome, SENSOR, *GEOMETRY]
        if outcome == "separation_at_pass_forward":
            columns.append("throw_after_break")
        finite = np.isfinite(rookie[columns].apply(pd.to_numeric, errors="coerce")).all(axis=1)
        sample = rookie.loc[finite & rookie.nfl_id.notna()]
        for player, group in sample.groupby("nfl_id", sort=True):
            if group.draft_year.nunique() != 1:
                raise ValueError("A player has multiple draft years.")
            for column in RAW_FORECAST_FIELDS:
                if column in group and group[column].nunique(dropna=False) > 1:
                    raise ValueError(f"Player-level Combine field varies across routes: {column}")
            row = {"outcome": outcome, "nfl_id": player,
                   "display_name": group.display_name.iloc[0] if "display_name" in group else str(player),
                   "draft_year": int(group.draft_year.iloc[0]), "routes": len(group),
                   "games": int(group.game_id.nunique()), "observed": float(group[outcome].mean())}
            eligibility.append({k: v for k, v in row.items() if k not in {"observed", "display_name"}}
                               | {"eligible": len(group) >= min_routes})
            if len(group) >= min_routes:
                row.update({c: group[c].iloc[0] if c in group else np.nan for c in RAW_FORECAST_FIELDS})
                rows.append(row)
    data_columns = ["outcome", "nfl_id", "display_name", "draft_year", "routes", "games", "observed", *RAW_FORECAST_FIELDS]
    return (pd.DataFrame(rows, columns=data_columns),
            pd.DataFrame(eligibility, columns=["outcome", "nfl_id", "draft_year", "routes", "games", "eligible"]))


def forecast_holdout_masks(data: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Rookie-only aggregation makes 2023/24-to-2025 chronology explicit."""
    return data.draft_year.isin([2023, 2024]), data.draft_year.eq(2025)


def _forecast_fit(train, test, variant, seed, inner_splits=3):
    if variant == "intercept":
        return np.repeat(train.observed.mean(), len(test)), None, {}
    x, test_x = forecast_features(train, variant), forecast_features(test, variant)
    losses = {alpha: [] for alpha in ALPHAS}
    for fit, valid in player_folds(train.nfl_id, inner_splits, seed):
        prep = make_preprocessor(list(x.columns), [])
        fit_x = prep.fit_transform(x.iloc[fit])
        valid_x = prep.transform(x.iloc[valid])
        for alpha in ALPHAS:
            model = Ridge(alpha=alpha, solver="lsqr", tol=1e-7)
            model.fit(fit_x, train.observed.iloc[fit])
            losses[alpha].extend((train.observed.iloc[valid].to_numpy() - model.predict(valid_x)) ** 2)
    scores = {alpha: float(np.sqrt(np.mean(values))) for alpha, values in losses.items()}
    chosen = min(ALPHAS, key=lambda alpha: (scores[alpha], -alpha))
    prep = make_preprocessor(list(x.columns), [])
    model = Ridge(alpha=chosen, solver="lsqr", tol=1e-7)
    model.fit(prep.fit_transform(x), train.observed)
    return model.predict(prep.transform(test_x)), chosen, scores


def _forecast_summary(predictions: pd.DataFrame, seed: int, draws: int):
    metrics, comparisons = [], []
    rng = np.random.default_rng(seed)
    for outcome, group in predictions.groupby("outcome", sort=True):
        if group.nfl_id.duplicated().any():
            raise ValueError("Forecast evaluation requires one outcome row per player.")
        errors = {}
        for variant in FORECAST_VARIANTS:
            error = group.observed.to_numpy() - group[f"pred_{variant}"].to_numpy()
            errors[variant] = error ** 2
            metrics.append({"outcome": outcome, "model": variant, "players": len(group),
                            "routes": int(group.routes.sum()), "rmse": float(np.sqrt(np.mean(error ** 2))),
                            "mae": float(np.mean(np.abs(error)))})
        for baseline, augmented in [("intercept", "traditional"), ("traditional", "sensor"), ("geometry", "sensor")]:
            base, aug = errors[baseline], errors[augmented]
            low, high = _bootstrap_difference(base, aug, rng, draws)
            base_rmse, aug_rmse = float(np.sqrt(base.mean())), float(np.sqrt(aug.mean()))
            comparisons.append({"outcome": outcome, "baseline": baseline, "augmented": augmented,
                                "players": len(group), "routes": int(group.routes.sum()),
                                "baseline_rmse": base_rmse, "augmented_rmse": aug_rmse,
                                "rmse_improvement": base_rmse - aug_rmse,
                                "ci_low": low, "ci_high": high, "bootstrap_draws": draws})
    return (pd.DataFrame(metrics, columns=FORECAST_METRIC_COLUMNS),
            pd.DataFrame(comparisons, columns=FORECAST_COMPARISON_COLUMNS))


def run_rookie_forecast(plays, output_dir: Path, seed=2027, *, min_routes=5,
                        min_players=15, bootstrap_draws=2000, outer_splits=5, inner_splits=3):
    """Evaluate fixed pre-NFL models without changing primary route models."""
    for name, value, minimum in [("min_players", min_players, 5), ("bootstrap_draws", bootstrap_draws, 1),
                                ("outer_splits", outer_splits, 2), ("inner_splits", inner_splits, 2)]:
        if not isinstance(value, (int, np.integer)) or value < minimum:
            raise ValueError(f"{name} must be an integer of at least {minimum}.")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    data, eligibility = rookie_player_means(plays, min_routes)
    data.to_csv(out / "rookie_player_means.csv", index=False)
    eligibility.to_csv(out / "rookie_eligibility.csv", index=False)
    by_class = eligibility.groupby(["outcome", "draft_year"], observed=True).agg(
        players_with_any_route=("nfl_id", "size"), players_eligible=("eligible", "sum"),
        observed_route_observations=("routes", "sum")).reset_index()
    # Route totals for eligible players are separate from all observed routes.
    eligible_routes = eligibility[eligibility.eligible].groupby(["outcome", "draft_year"]).routes.sum()
    by_class["routes_among_included_players"] = [int(eligible_routes.get((r.outcome, r.draft_year), 0)) for r in by_class.itertuples()]
    by_class.to_csv(out / "rookie_sample_counts.csv", index=False)
    cv_rows, holdout_rows, folds, tuning, sample_summaries = [], [], [], [], []
    with threadpool_limits(limits=1):
        for outcome in OUTCOMES:
            sample = data.loc[data.outcome.eq(outcome)].reset_index(drop=True)
            train_mask, test_mask = forecast_holdout_masks(sample)
            status = {"outcome": outcome, "players": len(sample), "routes": int(sample.routes.sum()),
                      "status": "insufficient_data", "holdout_status": "insufficient_data",
                      "holdout_train_players": int(train_mask.sum()), "holdout_test_players": int(test_mask.sum())}
            if len(sample) < min_players:
                sample_summaries.append(status)
                continue
            prediction = sample.reindex(columns=FORECAST_PREDICTION_COLUMNS).copy()
            for fold, (train_index, test_index) in enumerate(player_folds(sample.nfl_id, outer_splits, seed)):
                train, test = sample.iloc[train_index], sample.iloc[test_index]
                prediction.loc[test_index, "fold"] = fold
                folds.extend({"outcome": outcome, "nfl_id": player, "fold": fold} for player in test.nfl_id)
                for variant in FORECAST_VARIANTS:
                    pred, selected, scores = _forecast_fit(train, test, variant, seed + 100 + fold, inner_splits)
                    prediction.loc[test_index, f"pred_{variant}"] = pred
                    tuning.extend({"outcome": outcome, "evaluation": "cv", "fold": fold, "model": variant,
                                   "alpha": alpha, "rmse": score, "selected": alpha == selected}
                                  for alpha, score in scores.items())
            cv_rows.append(prediction)
            status["status"] = "complete"
            if train_mask.sum() >= min_players and test_mask.sum() >= 5:
                train, test = sample.loc[train_mask], sample.loc[test_mask]
                if not set(train.nfl_id).isdisjoint(test.nfl_id):
                    raise ValueError("A player appears on both sides of the rookie class holdout.")
                holdout = test.reindex(columns=FORECAST_PREDICTION_COLUMNS).copy()
                holdout["fold"] = -1
                for variant in FORECAST_VARIANTS:
                    pred, selected, scores = _forecast_fit(train, test, variant, seed + 500, inner_splits)
                    holdout[f"pred_{variant}"] = pred
                    tuning.extend({"outcome": outcome, "evaluation": "2025_holdout", "fold": -1, "model": variant,
                                   "alpha": alpha, "rmse": score, "selected": alpha == selected}
                                  for alpha, score in scores.items())
                holdout_rows.append(holdout)
                status["holdout_status"] = "complete"
            sample_summaries.append(status)
    cv = pd.concat(cv_rows, ignore_index=True) if cv_rows else pd.DataFrame(columns=FORECAST_PREDICTION_COLUMNS)
    holdout = pd.concat(holdout_rows, ignore_index=True) if holdout_rows else pd.DataFrame(columns=FORECAST_PREDICTION_COLUMNS)
    cv.to_csv(out / "rookie_cv_predictions.csv", index=False)
    holdout.to_csv(out / "rookie_holdout_predictions.csv", index=False)
    pd.DataFrame(folds, columns=["outcome", "nfl_id", "fold"]).to_csv(out / "rookie_folds.csv", index=False)
    pd.DataFrame(tuning, columns=["outcome", "evaluation", "fold", "model", "alpha", "rmse", "selected"]).to_csv(out / "rookie_tuning.csv", index=False)
    metrics, comparisons = _forecast_summary(cv, seed, bootstrap_draws)
    metrics.to_csv(out / "rookie_cv_metrics.csv", index=False)
    comparisons.to_csv(out / "rookie_cv_comparisons.csv", index=False)
    holdout_metrics, holdout_comparisons = _forecast_summary(holdout, seed + 1, bootstrap_draws)
    holdout_metrics.to_csv(out / "rookie_holdout_metrics.csv", index=False)
    holdout_comparisons.to_csv(out / "rookie_holdout_comparisons.csv", index=False)
    complete = [s["status"] == "complete" for s in sample_summaries]
    return {"status": "complete" if all(complete) else "partial" if any(complete) else "insufficient_data",
            "min_rookie_routes": min_routes, "samples": sample_summaries,
            "rookie_comparisons": comparisons.to_dict("records"),
            "holdout_comparisons": holdout_comparisons.to_dict("records")}


def run_robustness(work_dir: Path, seed=2027, repeats=10) -> dict:
    """Run the two fixed exploratory checks and write one auditable summary."""
    if not isinstance(repeats, (int, np.integer)) or repeats < 1:
        raise ValueError("repeats must be a positive integer.")
    work = Path(work_dir)
    out = work / "outputs/robustness"
    out.mkdir(parents=True, exist_ok=True)
    plays = pd.read_parquet(work / "data/derived/analysis_plays.parquet")
    forecast = run_rookie_forecast(plays, out, seed=seed)
    all_partitions, fold_rows = [], []
    for partition_seed in range(seed, seed + repeats):
        print(f"Partition sensitivity: seed {partition_seed}", flush=True)
        directory = out / "partition_runs" / f"seed_{partition_seed}"
        run_models(plays, directory, seed=partition_seed, include_class_holdout=False)
        gains = pd.read_csv(directory / "model_improvements.csv")
        selected = gains.loc[gains.subset.eq("all")].copy()
        selected.insert(0, "seed", partition_seed)
        all_partitions.append(selected.reindex(columns=PARTITION_COLUMNS))
        fold = pd.read_csv(directory / "cv_folds.csv")
        fold.insert(0, "seed", partition_seed)
        fold_rows.append(fold)
    partitions = pd.concat(all_partitions, ignore_index=True)
    partitions.to_csv(out / "partition_gains.csv", index=False)
    pd.concat(fold_rows, ignore_index=True).to_csv(out / "partition_folds.csv", index=False)
    summary = partitions.groupby(["outcome", "baseline", "augmented"], observed=True).agg(
        repeats=("seed", "size"), median_improvement=("rmse_improvement", "median"),
        minimum_improvement=("rmse_improvement", "min"), maximum_improvement=("rmse_improvement", "max"),
        positive_seeds=("rmse_improvement", lambda s: int(s.gt(0).sum()))).reset_index()
    summary.to_csv(out / "partition_summary.csv", index=False)
    result = {"status": forecast["status"], "seed": int(seed), "partition_seeds": list(range(seed, seed + repeats)),
              "plan": "Post-review exploratory extensions fixed before fitting: rookie means with >=5 routes; ten consecutive player-fold seeds. The original half-second metric remains fixed.",
              "forecast_method": {"predictors_available": "End of draft, before any NFL plays; draft position is not a pre-draft measurement.",
                                  "target": "Observed rookie OUT-route outcome mean among opportunity-selected receivers with at least five eligible routes.",
                                  "features": {v: list(forecast_features(plays.iloc[:0], v).columns) for v in FORECAST_VARIANTS},
                                  "outer_folds": 5, "inner_folds": 3, "alpha_grid": list(ALPHAS),
                                  "weighting": "One observation and equal weight per receiver, not by route count.",
                                  "holdout": "Train on 2023/2024 rookies only; test 2025 rookies, no holdout tuning.",
                                  "uncertainty": "2000 paired player-bootstrap draws of held-out squared errors, conditional on fitted models; excludes refitting/shared-game uncertainty."},
              "partition_interpretation": "Median/minimum/maximum and positive-seed counts describe sensitivity to fold assignments and refitting on the same players. They are not a confidence interval, independent replications, or a p-value.",
              "forecast_samples": forecast["samples"], "rookie_comparisons": forecast["rookie_comparisons"],
              "holdout_comparisons": forecast["holdout_comparisons"], "partition_summary": summary.to_dict("records")}
    (out / "robustness_summary.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result
