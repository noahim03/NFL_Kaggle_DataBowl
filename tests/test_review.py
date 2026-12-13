"""Recorded-frame inspection must match extraction and respect censoring."""
import numpy as np
import pytest

from test_tracking import route, add_terminal
from wrstudy.tracking import measure_cut
from wrstudy.review import trace_record


def test_trace_midpoint_window_and_identity_match_metric():
    frame = route("rounded", game=True).assign(nfl_id=123)
    metric = measure_cut(frame, kind="game", play_direction="right") | {"play_direction": "right"}
    trace = trace_record(frame, metric, "game")
    points = np.array(trace["points"])
    assert trace["nfl_id"] == 123
    np.testing.assert_allclose(points[points[:, 0] == 0, 1:3], [[0, 0]], atol=1e-6)
    assert points[points[:, 0] == .5, 1].item() == pytest.approx(metric["exit_distance_05"], abs=1e-6)
    assert trace["events"][0] == {"label": "ball_snap", "t": -2.0}


def test_viewer_never_draws_or_smooths_post_terminal_data():
    frame = add_terminal(route("rounded", game=True), 24, "qb_sack").assign(nfl_id=123)
    metric = measure_cut(frame, kind="game", play_direction="right") | {"play_direction": "right"}
    trace = trace_record(frame, metric, "game")
    assert max(p[0] for p in trace["points"]) <= .4
    changed = frame.copy()
    changed.loc[25:, ["x", "y"]] += 1000
    assert trace_record(changed, metric, "game") == trace


@pytest.mark.parametrize("outcome,indices,expected", [
    ("C", [18], -.2), ("I", [18], -.2), ("IN", [18], -.2),
    ("S", [18], None), ("R", [18], None), ("C", [28], None),
    ("C", [18, 28], None), ("C", [], None),
])
def test_viewer_throw_marker_and_observation_share_the_verified_release(outcome, indices, expected):
    frame = route(game=True).assign(nfl_id=123)
    frame.loc[32, "event"] = ""
    frame.loc[27, "event"] = "first_contact"
    frame.loc[indices, "event"] = "pass_forward"
    context = {"play_direction": "right", "pass_result": outcome}
    metric = measure_cut(frame, kind="game", **context) | context
    # Even an obsolete cached lag cannot turn an invalid raw tag into a throw.
    metric["throw_after_break"] = .8
    trace = trace_record(frame, metric, "game")
    assert trace["throw_lag"] == expected
    throws = [evt["t"] for evt in trace["events"] if evt["label"] == "pass_forward"]
    assert throws == ([] if expected is None else [expected])


def test_viewer_rejects_mixed_players():
    frame = route().assign(nfl_id=123)
    metric = measure_cut(frame)
    frame.loc[3, "nfl_id"] = 456
    with pytest.raises(ValueError, match="one player"):
        trace_record(frame, metric, "combine")
