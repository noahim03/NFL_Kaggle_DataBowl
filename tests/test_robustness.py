"""Forecast eligibility and information-boundary tests; no study observations."""
import numpy as np
import pandas as pd
import pytest

from wrstudy.robustness import (forecast_features, forecast_holdout_masks,
                               rookie_player_means, run_rookie_forecast)


def fixture():
    rows = []
    for player in range(24):
        year = 2023 + player % 3
        for route in range(6):
            rows.append(dict(nfl_id=player, draft_year=year, season=year,
                             experience_year=0, game_id=year * 100 + route,
                             play_id=player, display_name=f"test-{player}",
                             combine_exit_distance_05=2.5 + player / 100,
                             combine_entry_speed=6 + player / 20, combine_turn_angle=65,
                             game_exit_distance_05=2 + player / 30 + route / 100,
                             separation_at_pass_forward=3 + player / 10 + route / 10,
                             throw_after_break=.3, forty=4.5, draft_overall_pick=player + 1))
    return pd.DataFrame(rows)


def test_forecast_has_no_future_context_identity_or_outcome():
    data = fixture()
    columns = forecast_features(data, "sensor").columns
    assert not set(columns) & {"nfl_id", "season", "game_id", "throw_after_break",
                               "game_exit_distance_05", "separation_at_pass_forward"}
    changed = data.copy()
    changed["throw_after_break"] = 99
    changed["game_exit_distance_05"] = -99
    changed["opponent"] = "fake"
    pd.testing.assert_frame_equal(forecast_features(data, "sensor"), forecast_features(changed, "sensor"))


def test_rookie_aggregation_filters_later_seasons_and_counts_eligible_routes():
    data = fixture()
    later = data.assign(season=lambda x: x.season + 1, experience_year=1,
                        game_id=lambda x: x.game_id + 10000, game_exit_distance_05=999)
    data.loc[data.nfl_id.eq(0) & data.play_id.eq(0), "throw_after_break"] = np.nan
    means, eligibility = rookie_player_means(pd.concat([data, later]), min_routes=5)
    movement = means[means.outcome.eq("game_exit_distance_05")]
    assert len(movement) == 24 and movement.routes.eq(6).all()
    assert movement.loc[movement.nfl_id.eq(0), "observed"].item() == pytest.approx(2.025)
    assert 0 not in means[means.outcome.eq("separation_at_pass_forward")].nfl_id.values
    assert len(eligibility) == 47


def test_class_holdout_and_cv_keep_each_player_once(tmp_path):
    means, _ = rookie_player_means(fixture())
    a, b = forecast_holdout_masks(means)
    assert set(means.loc[a, "draft_year"]) == {2023, 2024}
    assert set(means.loc[b, "draft_year"]) == {2025}
    assert set(means.loc[a, "nfl_id"]).isdisjoint(means.loc[b, "nfl_id"])
    result = run_rookie_forecast(fixture(), tmp_path, min_players=10, bootstrap_draws=20)
    assert result["status"] == "complete"
    pred = pd.read_csv(tmp_path / "rookie_cv_predictions.csv")
    assert not pred.duplicated(["outcome", "nfl_id"]).any()
    assert pred.filter(like="pred_").notna().all().all()
    held = pd.read_csv(tmp_path / "rookie_holdout_predictions.csv")
    assert held.draft_year.eq(2025).all()
    assert len(held) == 16


def test_small_rerun_clears_stale_predictions_and_rejects_duplicate_routes(tmp_path):
    (tmp_path / "rookie_cv_predictions.csv").write_text("stale\n1\n")
    result = run_rookie_forecast(fixture().query("nfl_id < 3"), tmp_path, bootstrap_draws=20)
    assert result["status"] == "insufficient_data"
    assert pd.read_csv(tmp_path / "rookie_cv_predictions.csv").empty
    with pytest.raises(ValueError, match="Duplicate"):
        rookie_player_means(pd.concat([fixture(), fixture().iloc[:1]]))
