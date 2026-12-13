"""Turn-direction checks on artificial geometry and frozen predictions."""

import numpy as np
import pandas as pd
import pytest

from test_tracking import route, transform
from wrstudy.data import KEYS
from wrstudy.direction import _combine_reference, _direction_groups
from wrstudy.modeling import GEOMETRY, OUTCOMES, SENSOR
from wrstudy.tracking import measure_cut


def left_trial(event="a", reflect=False):
    frames = transform(route(), degrees=123, reflect=reflect, translation=(10, 14))
    record = {"draft_year": 2024, "nfl_id": 2, "event_id": event, "drill_name": "SPEED_OUT_LEFT"}
    attempts = pd.DataFrame([{**record, **measure_cut(frames, kind="combine")}])
    return attempts, frames.assign(**record)


@pytest.mark.parametrize("reflect,expected", [(False, 1), (True, -1)])
def test_reference_reconstructs_signed_turn_with_rotated_and_reflected_coordinates(reflect, expected):
    attempts, frames = left_trial(reflect=reflect)
    result = _combine_reference(attempts, frames.iloc[::-1])
    assert result["reference_sign"] == expected
    assert result["by_class_and_label"] == [
        {"draft_year": 2024, "drill_name": "SPEED_OUT_LEFT", "sign": expected, "attempts": 1, "players": 1}]


def test_ambiguous_left_label_and_missing_attempt_frames_fail():
    left, original = left_trial()
    right, mirrored = left_trial("b", reflect=True)
    attempts = pd.concat([left, right], ignore_index=True)
    with pytest.raises(ValueError, match="mixed signed"):
        _combine_reference(attempts, pd.concat([original, mirrored], ignore_index=True))
    with pytest.raises(ValueError, match="different keys"):
        _combine_reference(attempts, original)
    with pytest.raises(ValueError, match="left speed-out drill labels"):
        _combine_reference(left.assign(drill_name="RIGHT"), original)


def nfl_fixture():
    # Receiver 10 has extra same-direction routes. Equal player weights are consequential.
    games = pd.DataFrame({
        "game_id": 1, "play_id": range(7), "nfl_id": [10, 10, 10, 10, 20, 20, 20],
        "play_direction": ["right", "left", "right", "right", "right", "left", "left"],
        "outgoing_x": 0., "outgoing_y": [1., -1., 1., -1., 1., 1., 1.],
        SENSOR: 2., GEOMETRY[0]: 6., GEOMETRY[1]: 70., "throw_after_break": .2,
        OUTCOMES[0]: 2., OUTCOMES[1]: 4.,
    })
    predictions = []
    for outcome in OUTCOMES:
        error = np.where(games.nfl_id.eq(10), 1., 3.)
        predictions.append(games[KEYS].assign(outcome=outcome, observed=games[outcome],
                            pred_geometry=games[outcome] + error, pred_sensor=games[outcome]))
    return games, pd.concat(predictions, ignore_index=True)


def test_equal_player_weighted_errors_and_both_directions_of_offense():
    games, predictions = nfl_fixture()
    groups = _direction_groups(games, predictions, 1, 42, 2000)
    assert len(groups) == 4
    for g in groups:
        assert g["routes"] == (4 if g["direction"] == "same" else 3)
        assert g["players"] == 2
        assert g["rmse_improvement"] == pytest.approx(np.sqrt(5.))
        assert (g["ci_low"], g["ci_high"]) == pytest.approx((1., 3.))
    assert groups == _direction_groups(games.iloc[::-1], predictions.iloc[::-1], 1, 42, 2000)


def test_invalid_football_direction_or_prediction_linkage_fails_before_summarizing():
    games, predictions = nfl_fixture()
    with pytest.raises(ValueError, match="Unknown NFL play direction"):
        _direction_groups(games.assign(play_direction="unknown"), predictions, 1, 42, 2000)
    with pytest.raises(ValueError, match="unambiguous lateral"):
        _direction_groups(games.assign(outgoing_y=0.), predictions, 1, 42, 2000)
    with pytest.raises(ValueError, match="different keys"):
        _direction_groups(games, predictions.iloc[1:], 1, 42, 2000)
    with pytest.raises(pd.errors.MergeError, match="not unique"):
        _direction_groups(games, pd.concat([predictions, predictions.head(1)]), 1, 42, 2000)
    with pytest.raises(ValueError, match="mismatched prediction"):
        _direction_groups(games, predictions.assign(observed=0.), 1, 42, 2000)
