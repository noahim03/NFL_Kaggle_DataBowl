"""Consequential checks of descriptive sample independence and missingness."""

import json

import numpy as np
import pandas as pd
import pytest

from wrstudy.validation import pair_association, release_timing_audit, repeat_pairs


def test_complete_pairs_exclude_nonfinite_values_instead_of_zero_filling():
    frame = pd.DataFrame({"x": [1, 2, 3, np.nan, np.inf, 6],
                          "y": [6, 5, 4, 99, 99, np.nan]})
    result = pair_association(frame, "x", "y")
    assert result["n_players"] == 3
    assert result["spearman_rho"] == pytest.approx(-1)
    assert result["status"] == "ok"


@pytest.mark.parametrize("frame,status", [
    (pd.DataFrame({"x": [1, 2], "y": [1, 2]}), "insufficient_pairs"),
    (pd.DataFrame({"x": [1, 1, 1], "y": [1, 2, 3]}), "constant_values"),
])
def test_undefined_correlations_are_null(frame, status):
    result = pair_association(frame, "x", "y")
    assert result["spearman_rho"] is None
    assert result["status"] == status


def test_repeats_pair_chronologically_within_player_and_skip_failed_attempts():
    data = pd.DataFrame({
        "nfl_id": [10, 10, 11, 12, 12, 10],
        "event_id": ["a", "z", "other", "p", "q", "failed"],
        "qc_status": ["ok", "ok", "ok", "ok", "ok", "bad"],
        "break_timestamp": ["2023-01-02T10:00:00.100000+00:00", "2023-01-01T10:00:00+00:00", "2023-01-01",
                            "2023-01-01", "2023-01-02", "2023-01-01"],
        "exit_distance_05": [3., 2., 9., 5., np.nan, 100.],
    })
    pairs = repeat_pairs(data)
    assert len(pairs) == 1
    assert pairs.iloc[0].nfl_id == 10
    assert pairs.iloc[0].first_event_id == "z"
    assert pairs.iloc[0].second_event_id == "a"
    assert pairs.iloc[0].difference_yd == 1
    with pytest.raises(ValueError, match="Duplicate"):
        repeat_pairs(pd.concat([data, data.iloc[[0]]]))


@pytest.fixture
def release_samples():
    # The last three rows include two untargeted receivers on a shared play
    # and a teammate on a targeted play. One target has no movement window.
    separation = pd.DataFrame({
        "game_id": [10, 10, 10, 10, 11, 11, 10, 10, 10],
        "play_id": [1, 2, 3, 4, 1, 2, 1, 5, 5],
        "nfl_id": [1, 1, 1, 2, 3, 3, 2, 1, 2],
        "season": [2023] * 4 + [2024] * 2 + [2023] * 3,
        "throw_after_break": [-0.2, 0., 0.4, 0.5, 0.6, 0.7, 0.1, 0.5, 1.],
        "target": [True] * 6 + [False] * 3,
    })
    movement = separation.drop(index=0)[["game_id", "play_id", "nfl_id"]].assign(pass_result="C")
    extra = pd.DataFrame({"game_id": [10, 10, 10], "play_id": [6, 7, 8],
                          "nfl_id": [2, 1, 1], "pass_result": ["S", "R", "R"]})
    return separation, pd.concat([movement, extra], ignore_index=True)


def test_release_clock_boundaries_are_strict_and_use_receiver_route_keys(release_samples):
    out = release_timing_audit(*release_samples)
    targeted, other = out["targeted"], out["untargeted"]
    assert (out["movement_sacks"], out["movement_scrambles"]) == (1, 2)
    assert out["movement_and_separation"] == 8
    assert (targeted["routes"], targeted["unique_plays"], targeted["players"]) == (6, 6, 3)
    assert (other["routes"], other["unique_plays"], other["players"]) == (3, 2, 2)
    assert [targeted[k] for k in ("before_midpoint", "during_window",
                                   "at_endpoint", "after_endpoint")] == [1, 2, 1, 2]
    assert targeted["before_endpoint"] == 3
    assert targeted["share_before_endpoint"] == 0.5
    assert targeted["equal_player_share"] == pytest.approx(1 / 3)
    assert targeted["thresholds"]["0.4"]["before_endpoint"] == 2
    assert targeted["thresholds"]["0.6"]["before_endpoint"] == 4
    assert targeted["by_season"]["2023"]["share_before_endpoint"] == 0.75
    assert targeted["by_season"]["2024"]["share_before_endpoint"] == 0.
    assert targeted["complete_movement"] == {"routes": 5, "before_endpoint": 2,
                                             "share_before_endpoint": 0.4}
    assert other["complete_movement"]["routes"] == 3
    assert other["before_endpoint"] == 1


def test_release_cluster_intervals_use_route_counts_and_are_order_independent(release_samples):
    timed, movement = release_samples
    seed, draws = 13, 17
    out = release_timing_audit(timed, movement, seed=seed, bootstrap_draws=draws)
    assert out == release_timing_audit(timed.iloc[::-1], movement.iloc[::-1],
                                      seed=seed, bootstrap_draws=draws)
    rng = np.random.default_rng(seed)
    for label, totals, successes in [("targeted", [3, 1, 2], [3, 0, 0]),
                                      ("untargeted", [1, 2], [0, 1])]:
        shares = []
        for _ in range(draws):
            players = rng.choice(len(totals), size=len(totals), replace=True)
            shares.append(sum(successes[i] for i in players) / sum(totals[i] for i in players))
        assert [out[label]["ci_low"], out[label]["ci_high"]] == pytest.approx(
            np.percentile(shares, [2.5, 97.5]))


@pytest.mark.parametrize("bad", [None, pd.NA, np.nan, "False", "unknown", 1])
def test_release_audit_rejects_missing_or_ambiguous_target_labels(release_samples, bad):
    timed, movement = release_samples
    timed["target"] = timed.target.astype(object)
    timed.loc[0, "target"] = bad
    with pytest.raises(ValueError, match="boolean target"):
        release_timing_audit(timed, movement)


def test_release_audit_does_not_invent_rates_for_empty_groups(release_samples):
    timed, movement = release_samples
    out = release_timing_audit(timed.iloc[:1], movement)
    assert out["targeted"]["ci_low"] is None
    assert out["targeted"]["complete_movement"]["share_before_endpoint"] is None
    assert out["untargeted"]["share_before_endpoint"] is None
    assert out["untargeted"]["equal_player_share"] is None
    assert json.loads(json.dumps(out, allow_nan=False)) == out
