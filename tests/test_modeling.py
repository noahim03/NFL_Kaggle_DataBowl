"""Tests for consequential leakage and evaluation behavior."""

import numpy as np
import pandas as pd
import pytest

from wrstudy.modeling import (
    OUTCOMES, VARIANTS, _bootstrap_difference, _fold_features, build_features,
    make_preprocessor, player_folds, player_weights, run_models,
)


def sample_data(players=20, routes=4):
    rng = np.random.default_rng(11)
    ids = np.repeat(np.arange(players), routes)
    sensor = np.repeat(rng.normal(2, 0.3, players), routes)
    return pd.DataFrame({
        "nfl_id": ids, "game_id": 2023091000 + ids,
        "play_id": np.tile(np.arange(routes), players),
        "combine_exit_distance_05": sensor,
        "combine_entry_speed": 5.0 + rng.normal(0, .2, len(ids)),
        "combine_turn_angle": 90 + rng.normal(0, 2, len(ids)),
        "game_exit_distance_05": sensor + rng.normal(0, .1, len(ids)),
        "separation_at_pass_forward": 1 + sensor + rng.normal(0, .3, len(ids)),
        "throw_after_break": np.tile([-.2, .1, .5, .9], players),
        "forty": np.repeat(rng.normal(4.5, .1, players), routes),
        "draft_year": 2023, "season": 2023, "experience_year": 0,
        "lined_up_position": "WR", "team_abbr": "AAA", "opponent": "BBB",
        "team_coverage_man_zone": "MAN_COVERAGE",
    })


def test_every_route_of_every_player_stays_in_one_test_fold():
    groups = np.repeat(np.arange(23), np.arange(1, 24))
    assigned = []
    for train, test in player_folds(groups, 5, seed=1):
        assert set(groups[train]).isdisjoint(groups[test])
        assigned.extend(test.tolist())
    assert sorted(assigned) == list(range(len(groups)))
    # Adding routes to an existing player must not change player fold membership.
    old = [set(groups[test]) for _, test in player_folds(groups, 5, 1)]
    expanded = np.r_[groups, [0, 0, 1]]
    new = [set(expanded[test]) for _, test in player_folds(expanded, 5, 1)]
    assert old == new


def test_players_have_equal_total_weight_despite_route_imbalance():
    ids = np.array([1] * 2 + [2] * 100)
    weights = player_weights(ids)
    assert weights[ids == 1].sum() == pytest.approx(weights[ids == 2].sum())
    assert weights.mean() == pytest.approx(1)


def test_no_outcome_or_identity_is_a_predictor_and_interaction_has_main_effects():
    data = sample_data()
    data["display_name"] = "test"
    data["target"] = True
    for outcome in OUTCOMES:
        for variant in VARIANTS:
            features, _, _ = build_features(data, outcome, variant)
            assert set(features).isdisjoint({*OUTCOMES, "nfl_id", "display_name", "game_id", "play_id", "target"})
    features, _, _ = build_features(data, "separation_at_pass_forward", "sensor")
    assert {"combine_exit_x_throw_lag", "combine_exit_distance_05", "throw_lag_clipped"} <= set(features)
    features, _, _ = build_features(data, "game_exit_distance_05", "sensor")
    assert "throw_lag_clipped" not in features


def test_interaction_learns_center_on_training_players_only():
    sample = sample_data(3)
    sample["combine_exit_distance_05"] = np.repeat([2., 3., 7.], 4)
    fit, test = sample.iloc[:5], sample.iloc[8:]
    train_x, held_x, *_ = _fold_features(fit, test, OUTCOMES[1], "sensor")
    # Four routes from player 0, one from player 1. Both get the same weight.
    np.testing.assert_allclose(held_x.combine_exit_x_throw_lag, (7 - 2.5) * test.throw_after_break)
    changed, *_ = _fold_features(fit, test.assign(combine_exit_distance_05=-999), OUTCOMES[1], "sensor")
    pd.testing.assert_frame_equal(train_x, changed)


def test_imputation_and_scaling_only_learn_training_values():
    train = sample_data(players=3)
    train["forty"] = np.tile([4.0, 4.2, np.nan, 4.4], 3)
    test = train.copy()
    test["forty"] = 999.0
    train_x, numeric, categorical = build_features(train, "game_exit_distance_05", "traditional")
    test_x, _, _ = build_features(test, "game_exit_distance_05", "traditional")
    prep = make_preprocessor(numeric, categorical)
    prep.fit(train_x)
    imputer = prep.named_transformers_["numeric"].named_steps["imputer"]
    index = numeric.index("forty")
    assert imputer.statistics_[index] == pytest.approx(4.2)
    before = imputer.statistics_.copy()
    prep.transform(test_x)
    np.testing.assert_array_equal(before, imputer.statistics_)


def test_fair_outcome_specific_samples_and_folds(tmp_path):
    data = sample_data()
    data.loc[0, "game_exit_distance_05"] = np.nan
    data.loc[data.nfl_id.eq(0), "combine_exit_distance_05"] = np.nan
    result = run_models(data, tmp_path, outer_splits=3, inner_splits=2,
                        bootstrap_draws=50, include_class_holdout=False)
    assert result["status"] == "complete"
    predictions = pd.read_csv(tmp_path / "cv_predictions.csv")
    assert not predictions.nfl_id.eq(0).any()
    assert predictions.groupby(["outcome", "nfl_id"]).fold.nunique().max() == 1
    assert predictions[[f"pred_{v}" for v in VARIANTS]].notna().all().all()
    assert "anticipatory" in set(predictions.timing_group)
    metrics = pd.read_csv(tmp_path / "model_metrics.csv")
    assert metrics.groupby(["outcome", "subset"]).players.nunique().max() == 1
    assert metrics.groupby(["outcome", "subset"]).routes.nunique().max() == 1
    gains = pd.read_csv(tmp_path / "model_improvements.csv")
    pairs = gains.query("subset == 'all' and baseline == 'context' and augmented == 'sensor'")
    assert set(pairs.outcome) == set(OUTCOMES)
    for row in pairs.itertuples():
        metric = metrics.query("outcome == @row.outcome and subset == 'all'").set_index("model")
        assert row.rmse_improvement == pytest.approx(
            metric.player_weighted_rmse["context"] - metric.player_weighted_rmse["sensor"])


def test_bootstrap_is_paired_and_zero_for_identical_predictions():
    values = np.array([0.1, 2.0, 5.0, .7])
    interval = _bootstrap_difference(values, values, np.random.default_rng(1), 100)
    np.testing.assert_array_equal(interval, [0, 0])


def test_targets_are_scored_after_fitting_and_half_second_ties_belong_to_later_group(tmp_path):
    data = sample_data(players=12)
    data["target"] = data.play_id.ne(3)
    result = run_models(data, tmp_path, min_players=8, outer_splits=3, inner_splits=2,
                        bootstrap_draws=100, include_class_holdout=False, check_uncentered=True)
    metrics = pd.read_csv(tmp_path / "model_metrics.csv")
    rates = metrics.query("outcome == 'separation_at_pass_forward' and model == 'sensor'").set_index("subset")
    assert rates.loc["targeted", "routes"] == 36
    assert rates.loc["targeted_before_endpoint", "routes"] == 24
    assert rates.loc["targeted_at_or_after_endpoint", "routes"] == 12
    original = result["uncentered_separation_check"]
    preds = pd.read_csv(tmp_path / "cv_predictions.csv").query("outcome == 'separation_at_pass_forward'")
    observed = np.sqrt(((preds.observed - preds.pred_uncentered) ** 2).groupby(preds.nfl_id).mean().mean())
    expected = next(row["player_weighted_rmse"] for row in original["metrics"] if row["model"] == "sensor")
    assert observed == pytest.approx(expected)


def test_insufficient_players_and_duplicate_keys_are_explicit(tmp_path):
    data = sample_data(players=3)
    result = run_models(data, tmp_path)
    assert result["status"] == "insufficient_data"
    assert all(v["status"] == "insufficient_data" for v in result["outcomes"].values())
    with pytest.raises(ValueError, match="duplicate"):
        run_models(pd.concat([data, data.iloc[[0]]]), tmp_path)


def test_class_holdout_keeps_chronology_and_can_summarize_separation(tmp_path):
    data = sample_data()
    data.loc[data.nfl_id.ge(15), ["draft_year", "season"]] = 2025
    # Later-season observations from older prospects must not enter training.
    data.loc[data.nfl_id.lt(15) & data.play_id.eq(0), "season"] = 2025
    result = run_models(data, tmp_path, outer_splits=3, inner_splits=2,
                        bootstrap_draws=25)
    for info in result["outcomes"].values():
        assert info["class_holdout"]["status"] == "complete"
        assert info["class_holdout"]["train_players"] == 15
        assert info["class_holdout"]["train_routes"] == 45
        assert info["class_holdout"]["test_players"] == 5
    predictions = pd.read_csv(tmp_path / "class_holdout_predictions.csv")
    assert set(predictions.nfl_id) == set(range(15, 20))
    assert predictions.season.eq(2025).all()
    assert predictions.draft_year.eq(2025).all()
    assert predictions.timing_group.notna().all()
    metrics = pd.read_csv(tmp_path / "class_holdout_metrics.csv")
    assert set(metrics.outcome) == set(OUTCOMES)


def test_empty_rerun_replaces_old_outputs_with_readable_empty_tables(tmp_path):
    run_models(sample_data(), tmp_path, outer_splits=2, inner_splits=2,
               bootstrap_draws=25, include_class_holdout=False)
    result = run_models(pd.DataFrame(), tmp_path)
    assert result["status"] == "insufficient_data"
    for name in ["model_sample", "cv_folds", "cv_tuning", "cv_predictions",
                 "model_metrics", "model_improvements", "player_errors",
                 "class_holdout_predictions", "class_holdout_metrics",
                 "class_holdout_improvements"]:
        assert pd.read_csv(tmp_path / f"{name}.csv").empty


@pytest.mark.parametrize("options", [
    {"min_players": 2}, {"outer_splits": 1}, {"inner_splits": 1},
    {"bootstrap_draws": 0},
])
def test_invalid_evaluation_configuration_is_rejected(tmp_path, options):
    with pytest.raises(ValueError):
        run_models(sample_data(), tmp_path, **options)
