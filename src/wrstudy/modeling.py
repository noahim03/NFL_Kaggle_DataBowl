"""Player-held-out, regularized comparisons for the WR cut study.

All model comparisons use identical rows, folds and player weights. Features are
explicitly allow-listed; NFL outcomes never enter Combine predictors. Reported
bootstrap intervals condition on the out-of-fold fitted models and resample
players, not routes. They do not include full refitting or shared-game uncertainty.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from threadpoolctl import threadpool_limits


OUTCOMES = ("game_exit_distance_05", "separation_at_pass_forward")
VARIANTS = ("context", "traditional", "geometry", "sensor")
ALPHAS = (1.0, 10.0, 100.0, 1000.0)
CONTEXT_NUMERIC = (
    "game_entry_speed", "game_turn_angle", "break_depth", "cushion", "yards_to_go",
)
CONTEXT_CATEGORICAL = (
    "team_abbr", "opponent", "team_coverage_man_zone", "lined_up_position",
    "season", "draft_year", "experience_year", "in_motion_at_ball_snap", "down",
)
TRADITIONAL = (
    "forty", "ten_yd_split", "three_cone", "short_shuttle", "combine_height",
    "combine_weight", "draft_pick_log", "undrafted",
)
GEOMETRY = ("combine_entry_speed", "combine_turn_angle")
SENSOR = "combine_exit_distance_05"
PREDICTION_COLUMNS = [
    "game_id", "play_id", "nfl_id", "season", "draft_year", "experience_year",
    "throw_after_break", "team_coverage_man_zone", "target", "display_name", "outcome",
    "observed", "fold", "timing_group", *[f"pred_{v}" for v in VARIANTS],
]
METRIC_COLUMNS = [
    "outcome", "subset", "model", "players", "routes", "player_weighted_rmse",
    "player_weighted_mae", "route_weighted_rmse",
]
IMPROVEMENT_COLUMNS = [
    "outcome", "subset", "baseline", "augmented", "players", "routes",
    "rmse_improvement", "ci_low", "ci_high", "bootstrap_draws",
]
ERROR_COLUMNS = ["nfl_id", "mse", "mae", "outcome", "model"]


def player_folds(groups, n_splits=5, seed=2027):
    """Split unique players, keeping every route/season of a player together."""
    if not isinstance(n_splits, (int, np.integer)) or n_splits < 2:
        raise ValueError("At least two player folds are required.")
    groups = np.asarray(groups)
    players = np.sort(np.unique(groups))
    if len(players) < 2:
        raise ValueError("At least two players are required for a held-out split.")
    shuffled = np.random.default_rng(seed).permutation(players)
    partitions = np.array_split(shuffled, min(n_splits, len(players)))
    return [(np.flatnonzero(~np.isin(groups, part)),
             np.flatnonzero(np.isin(groups, part))) for part in partitions]


def player_weights(groups):
    """Weights sum equally within each player, with overall mean one."""
    groups = pd.Series(np.asarray(groups))
    weights = 1.0 / groups.map(groups.value_counts()).to_numpy(dtype=float)
    return weights / weights.mean()


def build_features(frame, outcome, variant, *, progress_center=0.0):
    """Deterministic feature construction; learned transforms happen later."""
    if outcome not in OUTCOMES or variant not in VARIANTS:
        raise ValueError("Unknown outcome or model variant.")
    numeric = list(CONTEXT_NUMERIC)
    categorical = list(CONTEXT_CATEGORICAL)
    source = frame.copy()
    if outcome == "separation_at_pass_forward":
        # Keep all throws; bound this predictor to limit a few scramble outliers.
        source["throw_lag_clipped"] = pd.to_numeric(
            source.get("throw_after_break", pd.Series(np.nan, index=source.index)),
            errors="coerce").clip(-1.0, 2.0)
        source["throw_lag_squared"] = source["throw_lag_clipped"] ** 2
        numeric += ["throw_lag_clipped", "throw_lag_squared", "time_to_throw"]
    if variant != "context":
        pick = pd.to_numeric(source.get("draft_overall_pick", pd.Series(
            np.nan, index=source.index)), errors="coerce")
        # 300 is a fixed beyond-draft reference; undrafted has its own indicator.
        source["draft_pick_log"] = np.log1p(pick.fillna(300).clip(lower=0))
        if "undrafted" not in source:
            source["undrafted"] = pick.isna().astype(float)
        numeric += list(TRADITIONAL)
    if variant in ("geometry", "sensor"):
        numeric += list(GEOMETRY)
    if variant == "sensor":
        numeric += [SENSOR]
        if outcome == "separation_at_pass_forward":
            progress = pd.to_numeric(
                source.get(SENSOR, pd.Series(np.nan, index=source.index)),
                errors="coerce")
            source["combine_exit_x_throw_lag"] = (progress - progress_center) * source["throw_lag_clipped"]
            numeric += ["combine_exit_x_throw_lag"]
    result = source.reindex(columns=numeric + categorical).copy()
    for column in numeric:
        result[column] = pd.to_numeric(result[column], errors="coerce")
        result[column] = result[column].replace([np.inf, -np.inf], np.nan)
    for column in categorical:
        result[column] = result[column].map(lambda x: str(x) if pd.notna(x) else np.nan)
    assert not set(result.columns) & set(OUTCOMES)
    assert "nfl_id" not in result and "display_name" not in result
    return result, numeric, categorical


def make_preprocessor(numeric, categorical):
    return ColumnTransformer([
        ("numeric", Pipeline([
            ("imputer", SimpleImputer(strategy="median", add_indicator=True,
                                      keep_empty_features=True)),
            ("scale", StandardScaler()),
        ]), numeric),
        ("categorical", Pipeline([
            ("imputer", SimpleImputer(strategy="constant", fill_value="unknown",
                                      keep_empty_features=True)),
            ("encode", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]), categorical),
    ], sparse_threshold=0)


def _player_errors(y, prediction, groups):
    return pd.DataFrame({"nfl_id": np.asarray(groups),
                         "mse": (np.asarray(y) - prediction) ** 2,
                         "mae": np.abs(np.asarray(y) - prediction)}).groupby("nfl_id").mean()


def _fold_features(train, test, outcome, variant, *, center_interaction=True):
    """Center the timing interaction using only this fold's training receivers.

    Without centering, progress times lag nearly duplicates the lag main effect
    and changes its effective ridge penalty. Keep lag zero at the turn midpoint.
    """
    reference = 0.0
    if center_interaction and outcome == OUTCOMES[1] and variant == "sensor":
        reference = train.groupby("nfl_id")[SENSOR].mean().mean()
    fit, numeric, categorical = build_features(train, outcome, variant, progress_center=reference)
    held, _, _ = build_features(test, outcome, variant, progress_center=reference)
    return fit, held, numeric, categorical


def _choose_alpha(train, outcome, variant, seed, inner_splits, *, center_interaction=True):
    losses = {alpha: [] for alpha in ALPHAS}
    y = train[outcome].to_numpy(float)
    groups = train.nfl_id.to_numpy()
    for fit_idx, valid_idx in player_folds(groups, inner_splits, seed):
        x_fit, x_valid, numeric, categorical = _fold_features(
            train.iloc[fit_idx], train.iloc[valid_idx], outcome, variant,
            center_interaction=center_interaction)
        prep = make_preprocessor(numeric, categorical)
        fit_x = prep.fit_transform(x_fit)
        valid_x = prep.transform(x_valid)
        weights = player_weights(groups[fit_idx])
        for alpha in ALPHAS:
            model = Ridge(alpha=alpha, solver="lsqr", tol=1e-7)
            model.fit(fit_x, y[fit_idx], sample_weight=weights)
            errors = _player_errors(y[valid_idx], model.predict(valid_x), groups[valid_idx])
            losses[alpha].extend(errors.mse.tolist())
    scores = {alpha: float(np.sqrt(np.mean(values))) for alpha, values in losses.items()}
    chosen = min(ALPHAS, key=lambda alpha: (scores[alpha], -alpha))
    return chosen, scores


def _fit_predict(train, test, outcome, variant, seed, inner_splits, *, center_interaction=True):
    alpha, scores = _choose_alpha(train, outcome, variant, seed, inner_splits,
                                  center_interaction=center_interaction)
    train_x, test_x, numeric, categorical = _fold_features(
        train, test, outcome, variant, center_interaction=center_interaction)
    prep = make_preprocessor(numeric, categorical)
    train_matrix = prep.fit_transform(train_x)
    model = Ridge(alpha=alpha, solver="lsqr", tol=1e-7)
    model.fit(train_matrix, train[outcome].to_numpy(float),
              sample_weight=player_weights(train.nfl_id))
    prediction = model.predict(prep.transform(test_x))
    return prediction, alpha, scores


def _timing_group(values):
    values = pd.to_numeric(values, errors="coerce")
    return np.select([values.lt(0), values.between(0, 0.5), values.gt(0.5)],
                     ["anticipatory", "0_to_0.5s", "over_0.5s"], default="unknown")


def _prediction_frame(data, outcome):
    """Use one auditable schema for both grouped CV and chronological holdout."""
    predictions = data.reindex(columns=PREDICTION_COLUMNS).copy()
    predictions["outcome"] = outcome
    predictions["observed"] = data[outcome].to_numpy(float)
    predictions["fold"] = -1
    predictions["timing_group"] = _timing_group(predictions.throw_after_break)
    return predictions


def _bootstrap_difference(base_mse, sensor_mse, rng, draws):
    base_mse, sensor_mse = np.asarray(base_mse), np.asarray(sensor_mse)
    samples = rng.integers(0, len(base_mse), size=(draws, len(base_mse)))
    differences = (np.sqrt(base_mse[samples].mean(axis=1))
                   - np.sqrt(sensor_mse[samples].mean(axis=1)))
    return np.quantile(differences, [0.025, 0.975]).tolist()


def _summarize_predictions(predictions, seed, draws):
    metric_rows, comparisons, player_rows = [], [], []
    rng = np.random.default_rng(seed)
    # Keep additional post-review comparisons independent of the original draw stream.
    audit_rng = np.random.default_rng([seed, 12])
    for outcome, group in predictions.groupby("outcome", sort=True):
        counts = group.groupby("nfl_id").size()
        subsets = {"all": np.ones(len(group), dtype=bool),
                   "players_ge10_routes": group.nfl_id.isin(counts[counts >= 10].index),
                   "players_ge20_routes": group.nfl_id.isin(counts[counts >= 20].index)}
        for label in ["rookie", "later"]:
            if "experience_year" in group:
                subsets[label] = (group.experience_year.eq(0) if label == "rookie"
                                  else group.experience_year.gt(0))
        if outcome == "separation_at_pass_forward":
            for label in ["anticipatory", "0_to_0.5s", "over_0.5s"]:
                subsets[f"timing_{label}"] = group.timing_group.eq(label)
            for label in ["MAN_COVERAGE", "ZONE_COVERAGE"]:
                if "team_coverage_man_zone" in group:
                    subsets[label.lower()] = group.team_coverage_man_zone.eq(label)
            if "target" in group:
                targeted = group.target.eq(True)
                subsets["targeted"] = targeted
                subsets["targeted_before_endpoint"] = targeted & group.throw_after_break.lt(.5)
                subsets["targeted_at_or_after_endpoint"] = targeted & group.throw_after_break.ge(.5)
        for subset, mask in subsets.items():
            data = group.loc[mask]
            if data.nfl_id.nunique() < 5:
                continue
            error_tables = {}
            for variant in VARIANTS:
                errors = _player_errors(data.observed, data[f"pred_{variant}"].to_numpy(), data.nfl_id)
                error_tables[variant] = errors
                metric_rows.append({"outcome": outcome, "subset": subset, "model": variant,
                                    "players": len(errors), "routes": len(data),
                                    "player_weighted_rmse": float(np.sqrt(errors.mse.mean())),
                                    "player_weighted_mae": float(errors.mae.mean()),
                                    "route_weighted_rmse": float(np.sqrt(np.mean(
                                        (data.observed - data[f'pred_{variant}']) ** 2)))})
                if subset == "all":
                    rows = errors.reset_index().assign(outcome=outcome, model=variant)
                    player_rows.extend(rows.to_dict("records"))
            for baseline, augmented in [("context", "traditional"),
                                        ("traditional", "sensor"), ("geometry", "sensor"),
                                        ("context", "sensor")]:
                base = error_tables[baseline].mse
                aug = error_tables[augmented].reindex(base.index).mse
                extra = (baseline, augmented) == ("context", "sensor") or subset.startswith("targeted")
                low, high = _bootstrap_difference(base, aug, audit_rng if extra else rng, draws)
                comparisons.append({"outcome": outcome, "subset": subset,
                                    "baseline": baseline, "augmented": augmented,
                                    "players": len(base), "routes": len(data),
                                    "rmse_improvement": float(np.sqrt(base.mean()) - np.sqrt(aug.mean())),
                                    "ci_low": low, "ci_high": high,
                                    "bootstrap_draws": draws})
    return (pd.DataFrame(metric_rows, columns=METRIC_COLUMNS),
            pd.DataFrame(comparisons, columns=IMPROVEMENT_COLUMNS),
            pd.DataFrame(player_rows, columns=ERROR_COLUMNS))


def _associations(plays):
    """Player-level descriptive checks; no hypothesis-selected feature choice."""
    wanted = ["nfl_id", SENSOR, "forty", "ten_yd_split", "three_cone", "short_shuttle"]
    player = plays.reindex(columns=wanted).groupby("nfl_id").first()
    rows = []
    for traditional in wanted[2:]:
        pair = player[[SENSOR, traditional]].apply(pd.to_numeric, errors="coerce").dropna()
        rho = np.nan
        if len(pair) >= 3 and pair.nunique().min() > 1:
            rho = float(spearmanr(pair[SENSOR], pair[traditional]).statistic)
        rows.append({"sensor_feature": SENSOR, "traditional_metric": traditional,
                     "players": len(pair), "spearman_rho": rho,
                     "scope": "NFL-eligible sensor cohort; descriptive, not independent validation"})
    return pd.DataFrame(rows)


def run_models(plays: pd.DataFrame, output_dir: Path, seed=2027, *,
               min_players=15, outer_splits=5, inner_splits=3,
               bootstrap_draws=2000, include_class_holdout=True, check_uncentered=False) -> dict:
    """Run prespecified comparisons and write auditable CSV/JSON artifacts.

    The extractor decides geometric eligibility. Modeling additionally requires
    the outcome, NFL player ID, three Combine sensor values and (for separation)
    a finite throw lag. Traditional drill missingness is imputed inside each fold.
    """
    for name, value, minimum in [
        ("min_players", min_players, 5), ("outer_splits", outer_splits, 2),
        ("inner_splits", inner_splits, 2), ("bootstrap_draws", bootstrap_draws, 1),
    ]:
        if not isinstance(value, (int, np.integer)) or value < minimum:
            raise ValueError(f"{name} must be an integer of at least {minimum}.")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    if {"game_id", "play_id", "nfl_id"}.issubset(plays):
        if plays.duplicated(["game_id", "play_id", "nfl_id"]).any():
            raise ValueError("Model input has duplicate game/play/player keys.")
    summary = {"seed": seed, "status": "insufficient_data", "outcomes": {},
               "method": {"estimator": "Ridge with nested player-grouped cross-validation",
                          "alpha_grid": list(ALPHAS), "outer_splits": outer_splits,
                          "inner_splits": inner_splits, "weighting": "equal total weight per player",
                          "timing_predictor_clip_seconds": [-1, 2],
                          "interaction": "Progress minus training-player mean, times clipped throw lag. Centering added after review.",
                          "interval": "95% paired player-bootstrap of OOF errors, conditional on fitted fold models; excludes full-refitting and shared-game uncertainty",
                          "interpretation": "Observed-context association; not causal or a pre-draft career forecast",
                          "minimum_players": min_players}}
    all_predictions, fold_rows, tuning_rows, holdout_rows, sample_rows = [], [], [], [], []
    with threadpool_limits(limits=1):
        for outcome in OUTCOMES:
            required = ["nfl_id", outcome, SENSOR, *GEOMETRY]
            if outcome == "separation_at_pass_forward":
                required += ["throw_after_break"]
            missing_columns = sorted(set(required) - set(plays))
            if missing_columns:
                summary["outcomes"][outcome] = {"status": "missing_columns", "missing": missing_columns}
                continue
            mask = plays.nfl_id.notna()
            for column in required[1:]:
                mask &= np.isfinite(pd.to_numeric(plays[column], errors="coerce"))
            data = plays.loc[mask].copy().reset_index(drop=True)
            info = {"input_rows": len(plays), "included_rows": len(data),
                    "excluded_rows": int((~mask).sum()), "players": data.nfl_id.nunique(),
                    "requirements": required}
            sample_rows.append({"outcome": outcome, **{k: v for k, v in info.items() if k != "requirements"}})
            summary["outcomes"][outcome] = info
            if data.nfl_id.nunique() < min_players or len(data) < 2 * min_players:
                info["status"] = "insufficient_data"
                continue
            info["status"] = "complete"
            summary["status"] = "complete"
            predictions = _prediction_frame(data, outcome)
            for fold, (train_idx, test_idx) in enumerate(player_folds(data.nfl_id, outer_splits, seed)):
                train, test = data.iloc[train_idx], data.iloc[test_idx]
                assert set(train.nfl_id).isdisjoint(test.nfl_id)
                predictions.loc[test_idx, "fold"] = fold
                for player_id, count in test.groupby("nfl_id").size().items():
                    fold_rows.append({"outcome": outcome, "nfl_id": player_id,
                                      "fold": fold, "routes": count})
                for variant in VARIANTS:
                    pred, alpha, scores = _fit_predict(train, test, outcome, variant,
                                                      seed + fold + 100, inner_splits)
                    predictions.loc[test_idx, f"pred_{variant}"] = pred
                    for candidate, score in scores.items():
                        tuning_rows.append({"outcome": outcome, "fold": fold,
                                            "model": variant, "alpha": candidate,
                                            "inner_player_rmse": score,
                                            "selected": candidate == alpha})
                if check_uncentered and outcome == OUTCOMES[1]:
                    old, _, _ = _fit_predict(train, test, outcome, "sensor", seed + fold + 100,
                                             inner_splits, center_interaction=False)
                    predictions.loc[test_idx, "pred_uncentered"] = old
            if check_uncentered and outcome == OUTCOMES[1]:
                original = predictions.assign(pred_sensor=predictions.pred_uncentered)
                old_metrics, old_gains, _ = _summarize_predictions(original, seed, bootstrap_draws)
                lag = data.throw_after_break.clip(-1., 2.)
                summary["uncentered_separation_check"] = {
                    "description": "Original progress times lag, same samples, player folds and tuning grid.",
                    "raw_product_lag_correlation": float(lag.corr(data[SENSOR] * lag)) if lag.nunique() > 1 and (data[SENSOR] * lag).nunique() > 1 else None,
                    "metrics": old_metrics[old_metrics.subset.eq("all")].to_dict("records"),
                    "gains": old_gains[old_gains.subset.eq("all")].to_dict("records")}
            all_predictions.append(predictions)
            if include_class_holdout and {"draft_year", "season"}.issubset(data):
                # Strict chronology: no 2025 observations in training.
                train = data[(data.draft_year < 2025) & (data.season <= 2024)]
                test = data[(data.draft_year == 2025) & (data.season == 2025)]
                info["class_holdout"] = {"train_players": train.nfl_id.nunique(),
                                         "test_players": test.nfl_id.nunique(),
                                         "train_routes": len(train), "test_routes": len(test),
                                         "status": "insufficient_data"}
                if train.nfl_id.nunique() >= min_players and test.nfl_id.nunique() >= 5:
                    assert set(train.nfl_id).isdisjoint(test.nfl_id)
                    holdout = _prediction_frame(test, outcome)
                    for variant in VARIANTS:
                        pred, _, _ = _fit_predict(train, test, outcome, variant, seed + 500, inner_splits)
                        holdout[f"pred_{variant}"] = pred
                    holdout_rows.append(holdout)
                    info["class_holdout"]["status"] = "complete"
    pd.DataFrame(sample_rows, columns=[
        "outcome", "input_rows", "included_rows", "excluded_rows", "players",
    ]).to_csv(output_dir / "model_sample.csv", index=False)
    _associations(plays).to_csv(output_dir / "traditional_associations.csv", index=False)
    pd.DataFrame(fold_rows, columns=["outcome", "nfl_id", "fold", "routes"]).to_csv(
        output_dir / "cv_folds.csv", index=False)
    pd.DataFrame(tuning_rows, columns=[
        "outcome", "fold", "model", "alpha", "inner_player_rmse", "selected",
    ]).to_csv(output_dir / "cv_tuning.csv", index=False)
    predictions = (pd.concat(all_predictions, ignore_index=True) if all_predictions
                   else pd.DataFrame(columns=PREDICTION_COLUMNS))
    predictions.to_csv(output_dir / "cv_predictions.csv", index=False)
    metrics, improvements, errors = _summarize_predictions(predictions, seed, bootstrap_draws)
    metrics.to_csv(output_dir / "model_metrics.csv", index=False)
    improvements.to_csv(output_dir / "model_improvements.csv", index=False)
    errors.to_csv(output_dir / "player_errors.csv", index=False)
    if all_predictions:
        summary["primary_comparisons"] = improvements[
            improvements.subset.eq("all") & improvements.augmented.eq("sensor")].to_dict("records")
        # Honest availability report: one model might finish while another cannot.
        statuses = [v.get("status") for v in summary["outcomes"].values()]
        if any(status != "complete" for status in statuses):
            summary["status"] = "partial"
    holdout = (pd.concat(holdout_rows, ignore_index=True) if holdout_rows
               else pd.DataFrame(columns=PREDICTION_COLUMNS))
    holdout.to_csv(output_dir / "class_holdout_predictions.csv", index=False)
    metrics, improvements, _ = _summarize_predictions(holdout, seed + 1, bootstrap_draws)
    metrics.to_csv(output_dir / "class_holdout_metrics.csv", index=False)
    improvements.to_csv(output_dir / "class_holdout_improvements.csv", index=False)
    def converter(value):
        return value.item() if isinstance(value, np.generic) else str(value)
    (output_dir / "model_summary.json").write_text(
        json.dumps(summary, indent=2, default=converter, allow_nan=False) + "\n")
    return summary
