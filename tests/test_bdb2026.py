"""Clock alignment must not create false receiver/defender synchronization."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location("bdb2026", Path(__file__).resolve().parents[1] / "scripts/audit_bdb2026.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def trajectory():
    t = np.arange(70) / 10
    return pd.DataFrame({"time": pd.date_range("2023-09-10T12:00:00Z", periods=70, freq="100ms").astype(str),
                         "x": 10 + 3 * t + .1 * t ** 2, "y": 12 + np.sin(t),
                         "event": ["pass_forward" if i == 45 else "ball_snap" if i == 10 else None for i in range(70)]})


def test_recovers_offset_without_assuming_frame_one_is_snap():
    local = trajectory()
    external = local.iloc[15:46][["x", "y"]].copy()
    external["frame_id"] = np.arange(1, len(external) + 1)
    result = audit.align_receiver(external, local)
    assert result["alignment_status"] == "aligned"
    assert result["offset_frames"] == 15
    assert result["last_input_after_throw_s"] == 0
    assert result["matched_frames"] == 31


def test_static_track_cannot_establish_unique_clock():
    local = trajectory(); local[["x", "y"]] = 5.
    external = local.iloc[15:46][["x", "y"]].copy()
    external["frame_id"] = np.arange(1, len(external) + 1)
    assert audit.align_receiver(external, local)["alignment_status"] == "ambiguous_offset"


def test_wrong_coordinates_are_not_silently_translated_into_alignment():
    local = trajectory()
    external = local.iloc[15:46][["x", "y"]].copy()
    external["x"] += 25
    external["frame_id"] = np.arange(1, len(external) + 1)
    assert audit.align_receiver(external, local)["alignment_status"] == "coordinate_mismatch"


def test_restarted_output_clock_is_established_independently():
    local = trajectory()
    ext_input = local.iloc[15:46][["x", "y"]].copy()
    ext_output = local.iloc[46:65][["x", "y"]].copy()
    for f in [ext_input, ext_output]:
        f["frame_id"] = np.arange(1, len(f) + 1)
    a, b = audit.align_receiver(ext_input, local), audit.align_receiver(ext_output, local)
    assert a["alignment_status"] == b["alignment_status"] == "aligned"
    delta = pd.Timestamp(b["external_frame_one_timestamp"]) - pd.Timestamp(a["last_input_timestamp"])
    assert delta.total_seconds() == .1


def test_fractional_second_timestamps_keep_integer_tick_precision():
    local = trajectory()
    local["time"] = (pd.to_datetime(local.time, format="ISO8601") + pd.Timedelta(700, unit="ms")).astype(str)
    external = local.iloc[12:43][["x", "y"]].copy()
    external["frame_id"] = np.arange(1, len(external) + 1)
    result = audit.align_receiver(external, local)
    assert result["alignment_status"] == "aligned"
    assert pd.Timestamp(result["external_frame_one_timestamp"]) == pd.Timestamp(local.time.iloc[12])
    assert pd.Timestamp(result["last_input_timestamp"]) == pd.Timestamp(local.time.iloc[42])


def test_short_output_continuation_uses_verified_input_clock_and_all_frames():
    local = trajectory()
    output = local.iloc[45:52][["x", "y"]].copy()
    output["frame_id"] = np.arange(1, len(output) + 1)
    assert audit.align_receiver(output, local)["alignment_status"] == "short_track"
    result = audit.verify_output_continuation(output, local, local.time.iloc[44])
    assert result["output_continuation_status"] == "verified"
    assert result["output_continuation_frames"] == 7
    assert result["output_first_local_event"] == "pass_forward"
    assert audit.verify_output_continuation(output, local, local.time.iloc[45])["output_continuation_status"] == "coordinate_mismatch"
    assert audit.verify_output_continuation(output, local.drop(50), local.time.iloc[44])["output_continuation_status"] == "missing_local_frames"


def test_gapped_and_duplicate_clocks_are_rejected():
    local = trajectory()
    external = local.iloc[15:46][["x", "y"]].copy()
    external["frame_id"] = np.arange(1, len(external) + 1)
    assert audit.align_receiver(external.drop(external.index[4]), local)["alignment_status"] == "invalid_track"
    assert audit.align_receiver(pd.concat([external, external.iloc[:1]]), local)["alignment_status"] == "invalid_track"
    assert audit.align_receiver(external, local.drop(4))["alignment_status"] == "invalid_track"


def test_small_per_step_clock_drift_cannot_accumulate_into_false_alignment():
    local = trajectory()
    external = local.iloc[:30][["x", "y"]].copy()
    external["frame_id"] = np.arange(1, len(external) + 1)
    local["time"] = pd.date_range("2023-09-10T12:00:00Z", periods=len(local), freq="105ms").astype(str)
    assert audit.align_receiver(external, local)["alignment_status"] == "invalid_track"


def test_track_quality_reports_duplicate_and_missing_frames_separately():
    frame = pd.DataFrame({"game_id": [1]*3, "play_id": [2]*3, "nfl_id": [3]*3,
                          "frame_id": [1, 1, 3], "x": [1., 1., 2.], "y": [2., 2., 3.]})
    result = audit.summarize_tracks(frame, "output").iloc[0]
    assert result.duplicate_frames == 1
    assert not result.continuous_frames
    assert not result.valid_track
