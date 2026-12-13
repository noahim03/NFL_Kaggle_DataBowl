"""Analytic trajectories test the preliminary audit, not NFL relationships."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location("braking_audit", Path(__file__).resolve().parents[1] / "scripts/audit_combine_braking.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def braking_return():
    t = np.arange(61) / 10
    # Analytic forward sprint, linear deceleration, then a gentle return.
    x = np.where(t <= 2, 10 * t,
                 np.where(t <= 3, 20 + 10 * (t - 2) - 5 * (t - 2)**2,
                          25 - (t - 3)**2))
    v = np.where(t <= 2, 10, np.where(t <= 3, 10 * (3 - t), 2 * (t - 3)))
    return pd.DataFrame({"time": pd.Timestamp("2026-01-01") + pd.to_timedelta(t, unit="s"),
                         "x": x, "y": np.zeros(len(t)), "s": v})


def test_known_braking_distance_and_frame_uncertainty():
    result, _ = audit.audit_attempt(braking_return())
    assert result["status"] == "measurable"
    assert result["reference_speed"] == pytest.approx(10)
    assert result["braking_distance_yd"] == pytest.approx(2.4, abs=.05)
    assert result["duration_s"] == pytest.approx(.4)
    assert result["endpoint_distance_min"] < result["braking_distance_yd"] < result["endpoint_distance_max"]


def test_rotation_reflection_translation_and_row_order():
    frame = braking_return()
    expected, _ = audit.audit_attempt(frame)
    theta = .83
    transform = np.array([[np.cos(theta), -np.sin(theta)], [np.sin(theta), np.cos(theta)]])
    frame[["x", "y"]] = frame[["x", "y"]].to_numpy() @ transform * [-1, 1] + [100, -20]
    result, _ = audit.audit_attempt(frame.iloc[::-1])
    assert result["status"] == expected["status"]
    assert result["braking_distance_yd"] == pytest.approx(expected["braking_distance_yd"], abs=1e-7)


def test_end_of_drill_slowdown_is_not_assumed_a_route_return():
    frame = braking_return()
    frame.loc[30:, "x"] = 25
    frame.loc[30:, "s"] = 0
    result, _ = audit.audit_attempt(frame)
    assert result["status"] == "no_verified_stop_return"


def test_unobserved_speed_halving_is_missing_not_zero():
    frame = braking_return()
    frame["s"] = 10
    result, _ = audit.audit_attempt(frame)
    assert result["status"] == "no_sustained_40pct_crossing"
    assert "braking_distance_yd" not in result


def test_frame_gaps_are_rejected():
    result, _ = audit.audit_attempt(braking_return().drop(index=10))
    assert result["status"] == "irregular_sampling"


def test_gradual_braking_does_not_fail_because_final_half_second_is_slow():
    t = np.arange(71) / 10
    x = np.where(t <= 2, 10 * t,
                 np.where(t <= 4, 20 + 10 * (t - 2) - 2.5 * (t - 2)**2,
                          30 - (t - 4)**2))
    speed = np.where(t <= 2, 10, np.where(t <= 4, 5 * (4 - t), 2 * (t - 4)))
    frame = pd.DataFrame({"time": pd.Timestamp("2026-01-01") + pd.to_timedelta(t, unit="s"),
                          "x": x, "y": np.zeros(len(t)), "s": speed})
    assert x[40] - x[35] < 1  # A legitimate stop excluded by the old local gate.
    result, _ = audit.audit_attempt(frame)
    assert result["status"] == "measurable"
    assert result["apex_time_s"] == pytest.approx(4, abs=.1)
