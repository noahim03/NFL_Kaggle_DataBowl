"""Geometry-only cut detection. NFL outcomes are never used to choose a cut.

A break is the first sustained 45-degree crossing away from the route stem,
an operational turn midpoint rather than a foot plant. Positions are smoothed
with a five-frame quadratic filter. Detection is retrospective.
"""

from __future__ import annotations

from typing import NamedTuple

import numpy as np
import pandas as pd
from scipy.signal import savgol_filter

ALGORITHM_VERSION = "out-cut-v2.2-midpoint"
TERMINAL_EVENTS = {
    "pass_arrived", "pass_outcome_caught", "first_contact", "tackle",
    "out_of_bounds", "touchdown", "pass_outcome_touchdown", "fumble",
    "pass_outcome_incomplete", "pass_outcome_interception",
    "qb_sack", "qb_strip_sack", "qb_slide", "dropped_pass", "touchback",
}
PASS_RESULTS = frozenset({"C", "I", "IN"})


class GameClock(NamedTuple):
    """Frame positions on the full time-sorted trajectory, before censoring."""
    snap: int | None
    terminal: int | None
    raw_pass_count: int
    raw_pass: int | None
    release: int | None
    release_status: str


def game_clock(events: pd.Series, pass_result: str | None) -> GameClock:
    """Require agreement between the official play result and forward-pass clock.

    A raw pass_forward tag can occur on a sack, even after a fumble. Count
    events before truncation so a second tag after the cutoff cannot disappear.
    Missing or conflicting release evidence never disqualifies movement alone.
    """
    snaps = np.flatnonzero(events.eq("ball_snap").fillna(False))
    throws = np.flatnonzero(events.eq("pass_forward").fillna(False))
    snap = int(snaps[0]) if len(snaps) == 1 else None
    raw = int(throws[0]) if len(throws) == 1 else None
    terminals = np.flatnonzero(events.isin(TERMINAL_EVENTS))
    terminal = next((int(i) for i in terminals if snap is not None and i > snap), None)
    if snap is None or raw is None:
        status = "missing_or_multiple_snap_throw"
    elif raw <= snap or (terminal is not None and raw > terminal):
        status = "outside_snap_terminal"
    elif pass_result not in PASS_RESULTS:
        status = "unverified_pass_result"
    else:
        status = "verified"
    return GameClock(snap, terminal, len(throws), raw, raw if status == "verified" else None, status)


def _unit(vector: np.ndarray) -> np.ndarray:
    return vector / max(float(np.linalg.norm(vector)), 1e-12)


def _angle(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.degrees(np.arccos(np.clip(np.dot(_unit(a), _unit(b)), -1, 1))))


def prepare_track(frames: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    """Sort timestamps and reject ambiguous, missing, or discontinuous tracks."""
    f = frames.copy()
    f["timestamp"] = pd.to_datetime(f["time"], format="ISO8601", utc=True, errors="coerce")
    if f.timestamp.isna().any():
        return f, "invalid_timestamp"
    f = f.sort_values("timestamp").reset_index(drop=True)
    if f.timestamp.duplicated().any():
        return f, "duplicate_timestamp"
    if len(f) < 13:
        return f, "short_track"
    if not np.isfinite(f[["x", "y", "s"]].to_numpy(dtype=float)).all():
        return f, "missing_kinematics"
    f["t"] = (f.timestamp - f.timestamp.iloc[0]).dt.total_seconds()
    dt = np.diff(f.t)
    if not np.allclose(dt, 0.1, atol=0.006):
        return f, "irregular_sampling"
    if (f.s < 0).any() or (f.s > 15).any():
        return f, "implausible_speed"
    return f, "ok"


def measure_cut(
    frames: pd.DataFrame,
    *,
    kind: str = "combine",
    play_direction: str | None = None,
    pass_result: str | None = None,
) -> dict:
    """Return one cut and window metrics, or an explicit rejection reason.

    NFL candidate cuts are 0.6–4.5 s after snap, 2–20 yd downfield from the
    receiver's snap location, with forward entry and a lateral exit. They must
    precede the first catch/contact/terminal event by enough time to establish
    exit direction. Windows ending after that event are missing, never YAC.
    """
    f, reason = prepare_track(frames)
    result = {"qc_status": reason, "n_frames": len(f), "algorithm": ALGORITHM_VERSION}
    if reason != "ok":
        return result
    t = f.t.to_numpy()
    snap_t, throw_t, terminal_t = 0.0, np.nan, np.inf
    snap_index = 0
    forward = None
    if kind == "game":
        if play_direction not in {"left", "right"}:
            return {**result, "qc_status": "unknown_play_direction"}
        if "event" not in f:
            return {**result, "qc_status": "missing_events"}
        clock = game_clock(f.event, pass_result)
        result.update(raw_pass_forward_count=clock.raw_pass_count, release_status=clock.release_status)
        if clock.snap is None:
            return {**result, "qc_status": "missing_or_multiple_snaps"}
        snap_index = clock.snap
        snap_t = t[snap_index]
        if clock.raw_pass is not None:
            result["raw_pass_forward_after_snap"] = float(np.round(t[clock.raw_pass] - snap_t, 6))
        if clock.release is not None:
            throw_t = t[clock.release]
        if clock.terminal is not None:
            terminal_t = float(t[clock.terminal])
        forward = np.array([1.0 if play_direction == "right" else -1.0, 0.0])
        # Do not let a centered smoothing filter borrow post-catch locations.
        f = f[f.t <= terminal_t + 1e-8].reset_index(drop=True)
        t = f.t.to_numpy()
        if len(f) < 13 or snap_index >= len(f):
            return {**result, "qc_status": "short_pre_terminal_track"}
    xy = savgol_filter(f[["x", "y"]].to_numpy(), 5, 2, axis=0, mode="interp")
    velocity = np.gradient(xy, 0.1, axis=0)
    snap_xy = xy[snap_index]
    if kind == "combine":
        moving = np.flatnonzero(f.s.to_numpy() >= 3.0)
        if not len(moving) or moving[0] + 3 >= len(f):
            return {**result, "qc_status": "no_stem"}
        j = int(moving[0])
        forward = _unit(xy[j + 3] - xy[j])
    lateral = np.array([-forward[1], forward[0]])
    along = velocity @ forward
    across = velocity @ lateral
    heading = np.degrees(np.arctan2(across, along))
    candidates = []
    for i in range(5, len(f) - 4):
        entry = xy[i - 1] - xy[i - 4]
        outgoing = xy[i + 4] - xy[i + 1]
        angle = _angle(forward, outgoing)
        entry_speed = float(f.s.iloc[i - 4:i - 1].mean())
        # A fixed threshold admits both rounded and sharp turns without
        # choosing the timestamp that maximizes speed loss or exit distance.
        # Numerical ties at exactly 45 degrees must not depend on translation
        # or rotation of the coordinates (far below sensor precision).
        threshold = 45.0 - 1e-7
        if not (abs(heading[i - 1]) < threshold <= abs(heading[i]) <= 135 + 1e-7):
            continue
        side = np.sign(heading[i])
        sustained = heading[i:i + 4] * side
        if np.any(sustained < 40) or np.any(sustained > 135):
            continue
        if not (45 <= angle <= 135 and entry_speed >= 2.0):
            continue
        if np.linalg.norm(outgoing) / 0.3 < 1.5:
            continue
        if t[i + 4] > terminal_t + 1e-8:
            continue
        depth = np.nan
        if kind == "game":
            depth = float(np.dot(xy[i] - snap_xy, forward))
            if not (0.6 <= t[i] - snap_t <= 4.5 and 2 <= depth <= 20):
                continue
            if np.dot(_unit(entry), forward) < 0.65:
                continue
            if abs(_unit(outgoing)[1]) < 0.70:
                continue
        candidates.append((i, angle, entry_speed, lateral * side, depth))
    if not candidates:
        return {**result, "qc_status": "no_sustained_out_cut"}
    i, angle, entry_speed, outgoing, depth = candidates[0]
    # Distance is measured perpendicular to the incoming stem, not along a
    # direction selected using the subsequent outcome window.
    result.update({
        "qc_status": "ok", "cut_index": int(i), "break_t": float(t[i]),
        "break_timestamp": f.timestamp.iloc[i].isoformat(),
        "entry_speed": entry_speed, "turn_angle": angle,
        "cut_speed": float(f.s.iloc[i]), "break_depth": depth,
        "outgoing_x": float(outgoing[0]), "outgoing_y": float(outgoing[1]),
        # Remove subtraction roundoff below timestamp precision so an exact
        # five-frame lag belongs to the inclusive 0–0.5 s timing group.
        "throw_after_break": float(np.round(throw_t - t[i], 6)),
        "time_to_throw": float(np.round(throw_t - snap_t, 6)),
        "break_after_snap": float(np.round(t[i] - snap_t, 6)),
        "terminal_after_break": float(terminal_t - t[i]),
    })
    for steps in [3, 5, 7]:
        suffix = f"0{steps}"
        end = i + steps
        valid = end < len(f) and t[end] <= terminal_t + 1e-8
        result[f"exit_distance_{suffix}"] = (
            float(np.dot(xy[end] - xy[i], outgoing)) if valid else np.nan
        )
    # +/- one-frame timing uncertainty, with the same exit direction.
    for offset, label in [(-1, "early"), (1, "late")]:
        start, end = i + offset, i + offset + 5
        valid = start >= 0 and end < len(f) and t[end] <= terminal_t + 1e-8
        result[f"exit_distance_05_{label}"] = (
            float(np.dot(xy[end] - xy[start], outgoing)) if valid else np.nan
        )
    result["recovery_ratio"] = result["exit_distance_05"] / (0.5 * entry_speed)
    return result


def dash_summary(frames: pd.DataFrame) -> dict:
    """Sensor speed summary; no claim to reconstruct a missing laser start."""
    f, reason = prepare_track(frames)
    if reason != "ok":
        return {"qc_status": reason}
    return {
        "qc_status": "ok", "dash_peak_speed": float(f.s.max()),
        "dash_initial_speed": float(f.s.iloc[0]),
        "dash_observed_duration": float(f.t.iloc[-1]),
        "dash_observed_distance": float(np.linalg.norm(np.diff(f[["x", "y"]], axis=0), axis=1).sum()),
    }
