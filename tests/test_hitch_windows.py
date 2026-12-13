"""Synthetic football-motion checks; no real outcomes inform these fixtures."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest


spec = importlib.util.spec_from_file_location(
    "hitch_windows", Path(__file__).resolve().parents[1] / "scripts/audit_hitch_windows.py"
)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def analytic_return(throw_index=42):
    """Run at 4 yd/s, brake at 4 yd/s², then reverse at the known t=2.5 apex."""
    t = np.arange(51) / 10
    u = t - 1.5
    x = np.where(t <= 1.5, 4 * t, 6 + 4 * u - 2 * u ** 2)
    speed = np.where(t <= 1.5, 4., np.abs(4 - 4 * u))
    events = np.full(len(t), None, dtype=object)
    events[0], events[throw_index] = "ball_snap", "pass_forward"
    return pd.DataFrame({
        "time": pd.date_range("2023-09-10T12:00:00.700Z", periods=len(t), freq="100ms").astype(str),
        "x": 30 + x, "y": np.full(len(t), 20.), "s": speed, "event": events,
    })


def window_fixture():
    anchor = pd.Timestamp("2023-09-10T12:00:03.200Z")
    times = anchor + pd.to_timedelta(np.arange(-6, 7) * 100, unit="ms")
    receiver = pd.DataFrame({"timestamp": times, "x": 10., "y": 20.})
    # Defender 100 starts nearest then moves away; 200 moves closer and passes it.
    fraction = np.arange(len(times)) / (len(times) - 1)
    defenders = pd.concat([
        pd.DataFrame({"timestamp": times, "nfl_id": 100, "x": 10 + 1 + 4 * fraction,
                      "y": 20., "player_role": "Defensive Coverage", "player_side": "Defense"}),
        pd.DataFrame({"timestamp": times, "nfl_id": 200, "x": 10 + 5 - 4 * fraction,
                      "y": 20., "player_role": "Defensive Coverage", "player_side": "Defense"}),
    ], ignore_index=True)
    return receiver, defenders, anchor


def test_analytic_braking_recovers_known_geometric_apex():
    result, f = audit.detect_apex(analytic_return(), "right")
    assert result["anchor_status"] == "detected"
    assert result["apex_after_snap_s"] == pytest.approx(2.5, abs=.1)
    assert result["apex_depth_yd"] == pytest.approx(8., abs=.03)
    assert result["retreat_08_yd"] == pytest.approx(1.28, abs=.03)
    assert not result["multiple_turns"]
    assert f.timestamp.max() < pd.Timestamp(result["throw_timestamp"])


def test_field_translation_and_direction_mirroring_preserve_motion_measurement():
    source = analytic_return()
    right, _ = audit.detect_apex(source, "right")
    shifted = source.copy(); shifted["x"] += 17.; shifted["y"] -= 8.
    translated, _ = audit.detect_apex(shifted, "right")
    mirrored = source.copy(); mirrored["x"] = 120 - source.x; mirrored["y"] = 53.333 - source.y
    left, _ = audit.detect_apex(mirrored, "left")
    for result in [translated, left]:
        assert result["anchor_status"] == "detected"
        for name in ["apex_after_snap_s", "apex_depth_yd", "retreat_08_yd", "approach_speed_yd_s"]:
            assert result[name] == pytest.approx(right[name], abs=1e-9)


def test_stationary_stop_without_return_is_not_a_detected_curl():
    frames = analytic_return()
    frames.loc[25:, "x"] = 38.
    frames.loc[25:, "s"] = 0.
    result, _ = audit.detect_apex(frames, "right")
    assert result["anchor_status"] == "no_prethrow_stop_return"


def test_multiple_qualifying_turns_keep_first_receiver_apex():
    t = np.arange(66) / 10
    x = np.select([t <= 2., t <= 2.6, t <= 4.],
                  [4 * t, 8 - 2 * (t - 2), 6.8 + 4 * (t - 2.6)],
                  default=12.4 - 2 * (t - 4))
    events = np.full(len(t), None, dtype=object)
    events[0], events[56] = "ball_snap", "pass_forward"
    frames = pd.DataFrame({
        "time": pd.date_range("2023-09-10T12:00:00Z", periods=len(t), freq="100ms").astype(str),
        "x": 30 + x, "y": 20., "s": np.where((t <= 2) | ((t >= 2.6) & (t <= 4)), 4., 2.),
        "event": events,
    })
    result, _ = audit.detect_apex(frames, "right")
    assert result["anchor_status"] == "detected"
    assert result["apex_after_snap_s"] == pytest.approx(2., abs=.1)
    assert result["multiple_turns"]
    assert result["apex_candidates"] == 2


def test_postthrow_coordinates_cannot_change_a_prethrow_anchor():
    frames = analytic_return()
    original, original_f = audit.detect_apex(frames, "right")
    frames.loc[42:, "x"] = np.linspace(500., -500., len(frames) - 42)
    frames.loc[42:, "y"] = -900.
    frames.loc[42:, "s"] = 0.
    modified, modified_f = audit.detect_apex(frames, "right")
    assert modified == original
    pd.testing.assert_frame_equal(modified_f, original_f)


def test_terminal_cutoff_prevents_later_positions_from_creating_a_return():
    frames = analytic_return()
    # Terminal before the apex's required +1.0 s support must exclude the turn.
    frames.loc[30, "event"] = "first_contact"
    original, original_f = audit.detect_apex(frames, "right")
    frames.loc[30:, "x"] = -500.
    frames.loc[30:, "y"] = 900.
    frames.loc[30:, "s"] = 0.
    modified, modified_f = audit.detect_apex(frames, "right")
    assert original["anchor_status"] != "detected"
    assert modified == original
    pd.testing.assert_frame_equal(modified_f, original_f)


@pytest.mark.parametrize("cutoff_index", [36, 42])
def test_missing_positions_after_cutoff_cannot_exclude_valid_prethrow_motion(cutoff_index):
    frames = analytic_return()
    if cutoff_index == 36:
        frames.loc[cutoff_index, "event"] = "first_contact"
    original, original_f = audit.detect_apex(frames, "right")
    assert original["anchor_status"] == "detected"
    frames.loc[cutoff_index:, ["x", "y", "s"]] = np.nan
    modified, modified_f = audit.detect_apex(frames, "right")
    assert modified == original
    pd.testing.assert_frame_equal(modified_f, original_f)


@pytest.mark.parametrize("throw_index", [19, 35])
def test_early_throw_or_missing_smoothing_support_cannot_use_future_return(throw_index):
    frames = analytic_return(throw_index)
    result, f = audit.detect_apex(frames, "right")
    assert result["anchor_status"] != "detected"
    assert f.timestamp.max() < pd.Timestamp(result["throw_timestamp"])


def test_defender_crossing_does_not_splice_nearest_defender_distances():
    receiver, defenders, anchor = window_fixture()
    result = audit.measure_window(receiver, defenders, anchor)
    assert result["window_status"] == "complete"
    assert result["selected_defender_id"] == 100
    # Fixed defender changes from 4/3 yd to 14/3 yd. Dynamic-nearest splicing
    # would instead make the endpoints equal and falsely report zero change.
    assert result["distance_start_yd"] == pytest.approx(4 / 3)
    assert result["distance_end_yd"] == pytest.approx(14 / 3)
    assert result["distance_change_yd"] == pytest.approx(10 / 3)
    assert result["nearest_id_switches"] == 1
    assert result["selected_not_nearest_frames"] > 0


def test_missing_selected_defender_frame_is_not_filled_from_another_defender():
    receiver, defenders, anchor = window_fixture()
    defenders = defenders[~(defenders.nfl_id.eq(100) & defenders.timestamp.eq(anchor))]
    result = audit.measure_window(receiver, defenders, anchor)
    assert result["window_status"] == "missing_fixed_defender_window"
    assert result["selected_defender_id"] == 100


def test_missing_receiver_frame_is_not_interpolated():
    receiver, defenders, anchor = window_fixture()
    receiver = receiver[~receiver.timestamp.eq(anchor)]
    assert audit.measure_window(receiver, defenders, anchor)["window_status"] == "missing_receiver_window"


def test_fixed_defender_override_survives_timing_perturbation_and_reselection():
    receiver, defenders, anchor = window_fixture()
    result = audit.measure_window(receiver, defenders, anchor, fixed_defender=200)
    assert result["window_status"] == "complete"
    assert result["selected_defender_id"] == 200
    assert result["nearest_at_start_id"] == 100
    assert result["fixed_differs_from_nearest_at_start"]
    assert result["distance_change_yd"] == pytest.approx(-10 / 3)
    for offset in [-1, 1]:
        shifted = audit.measure_window(receiver, defenders, anchor + pd.Timedelta(offset * 100, unit="ms"), fixed_defender=200)
        assert shifted["window_status"] == "complete"
        assert shifted["selected_defender_id"] == 200
        assert shifted["distance_change_yd"] == pytest.approx(-10 / 3)


def test_exact_distance_tie_uses_numeric_id_and_filters_nondefenders():
    receiver, defenders, anchor = window_fixture()
    defenders["x"] = 12.
    # A closer offensive route runner is irrelevant to the coverage-defender set.
    offensive = defenders[defenders.nfl_id.eq(100)].copy()
    offensive["nfl_id"] = 1
    offensive["player_side"] = "Offense"
    offensive["player_role"] = "Other Route Runner"
    offensive["x"] = 10.1
    mixed = pd.concat([defenders.iloc[::-1], offensive], ignore_index=True)
    result = audit.measure_window(receiver, mixed, anchor)
    assert result["window_status"] == "complete"
    assert result["selected_defender_id"] == 100
    assert result["observed_defenders_at_start"] == 2
    assert result["first_second_distance_margin_yd"] == 0
