"""Analytic fixtures verify geometry and event censoring, never study results.

All trajectories in this module are synthetic unit-test inputs. No fixture is
written to the analysis data directories or used to fit/evaluate a model.
"""

import numpy as np
import pandas as pd
import pytest

from wrstudy.tracking import measure_cut, prepare_track


def route(shape="sharp", *, game=False):
    """A 5 yd/s stem with an analytic 90-degree turn centered at 2 seconds."""
    t = np.arange(51, dtype=float) / 10
    if shape == "sharp":
        x = 5 * np.minimum(t, 2)
        y = 5 * np.maximum(t - 2, 0)
    elif shape == "rounded":
        # A quarter circle from t=1.5 to 2.5; its 45-degree midpoint is t=2.
        theta = np.clip(t - 1.5, 0, 1) * np.pi / 2
        radius = 5 / (np.pi / 2)
        x = 5 * np.minimum(t, 1.5) + radius * np.sin(theta)
        y = radius * (1 - np.cos(theta)) + 5 * np.maximum(t - 2.5, 0)
    elif shape == "straight":
        x, y = 5 * t, np.zeros_like(t)
    else:
        raise ValueError(shape)
    frame = pd.DataFrame({
        "time": pd.date_range("2025-01-01", periods=len(t), freq="100ms", tz="UTC"),
        "x": x, "y": y, "s": 5.0,
        "dir": np.zeros_like(t),
    })
    if game:
        frame["event"] = ""
        frame.loc[0, "event"] = "ball_snap"
        frame.loc[32, "event"] = "pass_forward"
    return frame


def transform(frame, *, degrees=0, reflect=False, translation=(0, 0)):
    result = frame.copy()
    radians = np.deg2rad(degrees)
    matrix = np.array([[np.cos(radians), -np.sin(radians)],
                       [np.sin(radians), np.cos(radians)]])
    xy = frame[["x", "y"]].to_numpy().copy()
    if reflect:
        xy[:, 1] *= -1
    result[["x", "y"]] = xy @ matrix.T + np.asarray(translation)
    return result


def add_terminal(frame, index, event):
    """Keep the synthetic event ordering physically consistent: throw first."""
    frame.loc[frame.event.eq("pass_forward"), "event"] = ""
    frame.loc[min(18, index - 3), "event"] = "pass_forward"
    frame.loc[index, "event"] = event
    return frame


def test_exact_half_second_throw_lag_survives_float_subtraction():
    frame = route(game=True)
    frame.loc[frame.event.eq("pass_forward"), "event"] = ""
    frame.loc[25, "event"] = "pass_forward"
    prefix = pd.concat([frame.iloc[[0]].copy()] * 19, ignore_index=True)
    prefix["event"] = ""
    frame = pd.concat([prefix, frame], ignore_index=True)
    frame["time"] = pd.date_range("2025-01-01", periods=len(frame), freq="100ms", tz="UTC")
    result = measure_cut(frame, kind="game", play_direction="right", pass_result="C")
    assert result["qc_status"] == "ok"
    assert result["break_t"] == 3.9
    # 4.4 - 3.9 is 0.5000000000000004 in binary floating point.
    assert result["throw_after_break"] == 0.5


@pytest.mark.parametrize("outcome", ["C", "I", "IN"])
def test_forward_pass_requires_consistent_play_result_and_clock(outcome):
    frame = add_terminal(route(game=True), 27, "pass_arrived")
    result = measure_cut(frame, kind="game", play_direction="right", pass_result=outcome)
    assert result["release_status"] == "verified"
    assert result["raw_pass_forward_count"] == 1
    assert result["throw_after_break"] == -.2
    assert result["time_to_throw"] == result["raw_pass_forward_after_snap"] == 1.8


@pytest.mark.parametrize("outcome,frames,status", [
    ("S", [18], "unverified_pass_result"),
    ("R", [18], "unverified_pass_result"),
    (None, [18], "unverified_pass_result"),
    ("C", [0], "outside_snap_terminal"),
    ("C", [28], "outside_snap_terminal"),
    ("C", [18, 28], "missing_or_multiple_snap_throw"),
    ("C", [], "missing_or_multiple_snap_throw"),
])
def test_unverified_release_keeps_movement_and_raw_evidence(outcome, frames, status):
    frame = route(game=True)
    frame["event"] = ""
    frame.loc[1, "event"] = "ball_snap"
    frame.loc[27, "event"] = "first_contact"
    frame.loc[frames, "event"] = "pass_forward"
    result = measure_cut(frame, kind="game", play_direction="right", pass_result=outcome)
    assert result["release_status"] == status
    assert result["raw_pass_forward_count"] == len(frames)
    if len(frames) == 1:
        assert result["raw_pass_forward_after_snap"] == pytest.approx((frames[0] - 1) / 10)
    assert np.isnan(result["throw_after_break"]) and np.isnan(result["time_to_throw"])
    assert result["qc_status"] == "ok"
    assert np.isfinite(result["exit_distance_05"])


@pytest.mark.parametrize("shape", ["sharp", "rounded"])
@pytest.mark.parametrize("kind", ["combine", "game"])
def test_analytic_turn_midpoint_and_projected_distance(shape, kind):
    frame = route(shape, game=kind == "game")
    result = measure_cut(frame, kind=kind, play_direction="right", pass_result="I")
    assert result["qc_status"] == "ok"
    assert result["cut_index"] == 20
    assert result["break_t"] == pytest.approx(2)
    expected_distance = 2.5 if shape == "sharp" else (5 / (np.pi / 2)) / np.sqrt(2)
    # The declared five-frame smoother rounds an abrupt corner by <0.1 yard.
    assert result["exit_distance_05"] == pytest.approx(expected_distance, abs=0.1)
    assert result["entry_speed"] == pytest.approx(5)
    assert result["outgoing_x"] == pytest.approx(0, abs=1e-10)
    assert result["outgoing_y"] == pytest.approx(1)
    assert result["exit_distance_03"] < result["exit_distance_05"] < result["exit_distance_07"]
    if kind == "game":
        assert result["throw_after_break"] == pytest.approx(1.2)
        assert result["time_to_throw"] == pytest.approx(3.2)


@pytest.mark.parametrize("shape", ["sharp", "rounded"])
@pytest.mark.parametrize("degrees", [0, 37, 90, 180, 287])
@pytest.mark.parametrize("reflect", [False, True])
def test_combine_is_invariant_to_rotation_translation_and_reflection(shape, degrees, reflect):
    frame = route(shape)
    reference = measure_cut(frame)
    moved = transform(frame, degrees=degrees, reflect=reflect, translation=(100, -100))
    result = measure_cut(moved)
    assert result["qc_status"] == reference["qc_status"] == "ok"
    assert result["cut_index"] == reference["cut_index"]
    for name in ["entry_speed", "turn_angle", "exit_distance_03", "exit_distance_05",
                 "exit_distance_07", "exit_distance_05_early", "exit_distance_05_late"]:
        assert result[name] == pytest.approx(reference[name], abs=1e-8), name


@pytest.mark.parametrize("shape", ["sharp", "rounded"])
@pytest.mark.parametrize("x_sign", [-1, 1])
@pytest.mark.parametrize("y_sign", [-1, 1])
def test_game_is_invariant_to_field_end_and_sideline(shape, x_sign, y_sign):
    frame = route(shape, game=True)
    reference = measure_cut(frame, kind="game", play_direction="right", pass_result="IN")
    moved = frame.copy()
    moved["x"] = x_sign * moved.x + 70
    moved["y"] = y_sign * moved.y + 25
    result = measure_cut(moved, kind="game", play_direction="right" if x_sign == 1 else "left", pass_result="IN")
    assert result["qc_status"] == reference["qc_status"] == "ok"
    assert result["cut_index"] == reference["cut_index"]
    for name in ["break_depth", "turn_angle", "exit_distance_03", "exit_distance_05",
                 "exit_distance_07", "throw_after_break"]:
        assert result[name] == pytest.approx(reference[name], abs=1e-8), name


@pytest.mark.parametrize("kind", ["combine", "game"])
def test_straight_line_and_one_frame_position_spike_are_not_sustained_cuts(kind):
    frame = route("straight", game=kind == "game")
    assert measure_cut(frame, kind=kind, play_direction="right")["qc_status"] != "ok"
    frame.loc[20, "y"] = 3.0
    assert measure_cut(frame, kind=kind, play_direction="right")["qc_status"] != "ok"


@pytest.mark.parametrize("shape", ["sharp", "rounded", "straight"])
def test_reported_direction_wraps_and_spikes_do_not_change_xy_geometry(shape):
    frame = route(shape)
    reference = measure_cut(frame)
    frame["dir"] = np.resize([359.0, 0.0, 1.0, 270.0, 180.0, 90.0], len(frame))
    result = measure_cut(frame)
    assert result["qc_status"] == reference["qc_status"]
    if reference["qc_status"] == "ok":
        assert result["cut_index"] == reference["cut_index"]
        assert result["exit_distance_05"] == pytest.approx(reference["exit_distance_05"])


@pytest.mark.parametrize("terminal", ["pass_arrived", "pass_outcome_caught", "first_contact",
                                     "tackle", "out_of_bounds", "touchdown", "fumble",
                                     "pass_outcome_touchdown", "pass_outcome_incomplete",
                                     "pass_outcome_interception", "qb_sack", "qb_strip_sack",
                                     "qb_slide", "dropped_pass", "touchback"])
def test_terminal_at_four_tenths_preserves_short_window_and_censors_long_windows(terminal):
    frame = add_terminal(route(game=True), 24, terminal)
    result = measure_cut(frame, kind="game", play_direction="right")
    assert result["qc_status"] == "ok"
    assert result["cut_index"] == 20
    assert np.isfinite(result["exit_distance_03"])
    assert np.isnan(result["exit_distance_05"])
    assert np.isnan(result["exit_distance_07"])
    assert np.isnan(result["exit_distance_05_late"])
    assert np.isnan(result["recovery_ratio"])


def test_first_terminal_censors_even_when_later_catch_is_available():
    frame = add_terminal(route(game=True), 24, "pass_arrived")
    frame.loc[28, "event"] = "pass_outcome_caught"
    result = measure_cut(frame, kind="game", play_direction="right")
    assert result["qc_status"] == "ok"
    assert result["terminal_after_break"] == pytest.approx(0.4)
    assert np.isnan(result["exit_distance_05"])


def test_terminal_exactly_on_window_end_is_included():
    frame = add_terminal(route(game=True), 25, "pass_arrived")
    result = measure_cut(frame, kind="game", play_direction="right")
    assert result["qc_status"] == "ok"
    assert result["cut_index"] == 20
    assert np.isfinite(result["exit_distance_05"])
    assert np.isnan(result["exit_distance_07"])


def test_post_terminal_positions_cannot_change_pre_terminal_measurements():
    frame = add_terminal(route("rounded", game=True), 26, "pass_arrived")
    reference = measure_cut(frame, kind="game", play_direction="right")
    changed = frame.copy()
    changed.loc[27:, ["x", "y"]] += np.array([1000, -500])
    result = measure_cut(changed, kind="game", play_direction="right")
    assert result["qc_status"] == reference["qc_status"] == "ok"
    assert result["cut_index"] == reference["cut_index"]
    for name in ["break_depth", "entry_speed", "turn_angle", "exit_distance_03", "exit_distance_05"]:
        assert result[name] == pytest.approx(reference[name], abs=1e-10), name


def test_turn_after_catch_is_not_an_nfl_route_break():
    frame = add_terminal(route(game=True), 15, "pass_outcome_caught")
    result = measure_cut(frame, kind="game", play_direction="right")
    assert result["qc_status"] == "no_sustained_out_cut"
    assert "cut_index" not in result


def test_first_sustained_turn_is_chosen_before_a_later_turn():
    frame = route()
    # At t=4 turn again from +y to -x; the first break remains the target.
    late = np.maximum(np.arange(len(frame)) / 10 - 4, 0)
    frame["x"] -= 5 * late
    frame["y"] -= 5 * late
    result = measure_cut(frame)
    assert result["qc_status"] == "ok"
    assert result["cut_index"] == 20


def test_frames_are_sorted_without_mutating_input():
    original = route().sample(frac=1, random_state=17)
    unchanged = original.copy(deep=True)
    prepared, status = prepare_track(original)
    assert status == "ok"
    assert prepared.timestamp.is_monotonic_increasing
    np.testing.assert_allclose(np.diff(prepared.t), 0.1)
    pd.testing.assert_frame_equal(original, unchanged)


@pytest.mark.parametrize("defect,expected", [
    ("gap", "irregular_sampling"),
    ("duplicate", "duplicate_timestamp"),
    ("invalid_time", "invalid_timestamp"),
    ("missing_position", "missing_kinematics"),
    ("missing_speed", "missing_kinematics"),
    ("negative_speed", "implausible_speed"),
    ("excessive_speed", "implausible_speed"),
    ("short", "short_track"),
])
def test_invalid_or_discontinuous_tracking_is_explicitly_rejected(defect, expected):
    frame = route()
    if defect == "gap":
        frame = frame.drop(index=10)
    elif defect == "duplicate":
        frame = pd.concat([frame, frame.iloc[[10]]], ignore_index=True)
    elif defect == "invalid_time":
        frame["time"] = frame.time.astype(object)
        frame.loc[10, "time"] = "not a timestamp"
    elif defect == "missing_position":
        frame.loc[10, "x"] = np.nan
    elif defect == "missing_speed":
        frame.loc[10, "s"] = np.nan
    elif defect == "negative_speed":
        frame.loc[10, "s"] = -1
    elif defect == "excessive_speed":
        frame.loc[10, "s"] = 16
    elif defect == "short":
        frame = frame.iloc[:12]
    assert prepare_track(frame)[1] == expected
    result = measure_cut(frame)
    assert result["qc_status"] == expected
    assert "cut_index" not in result


@pytest.mark.parametrize("defect,expected", [
    ("direction", "unknown_play_direction"),
    ("events", "missing_events"),
    ("snap", "missing_or_multiple_snaps"),
    ("duplicate_snap", "missing_or_multiple_snaps"),
])
def test_game_requires_unambiguous_context(defect, expected):
    frame = route(game=True)
    direction = "right"
    if defect == "direction":
        direction = None
    elif defect == "events":
        frame = frame.drop(columns="event")
    elif defect == "snap":
        frame.loc[0, "event"] = ""
    elif defect == "duplicate_snap":
        frame.loc[1, "event"] = "ball_snap"
    assert measure_cut(frame, kind="game", play_direction=direction)["qc_status"] == expected
