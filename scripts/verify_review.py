"""Compare every local RouteLab trace and release marker with pipeline outputs."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]


def verify_track(trace, pid, measurement):
    assert trace["nfl_id"] == pid
    samples = np.asarray(trace["points"])
    assert samples.ndim == 2 and samples.shape[1] == 6 and np.isfinite(samples).all()
    t = samples[:, 0]
    assert (np.diff(t) > 0).all() and t.min() >= -1 and t.max() <= 1
    np.testing.assert_allclose(samples[t == 0, 1:3], [[0, 0]], atol=1e-6)
    endpoints = samples[t == .5, 1]
    if pd.isna(measurement):
        assert not len(endpoints) and trace["progress"] is None
    else:
        assert trace["progress"] is not None
        np.testing.assert_allclose([endpoints.item(), trace["progress"]], measurement, atol=1e-6, rtol=0)


def verify(root=ROOT):
    html = root / "outputs/review/movement_review.html"
    raw = html.read_text().split('<script id="study-data" type="application/json">', 1)[1]
    players = json.loads(raw.split("</script>", 1)[0])["players"]
    derived = root / "data/derived"
    trials = pd.read_csv(derived / "combine_attempts.csv").query("qc_status == 'ok'")
    plays = pd.read_parquet(derived / "analysis_plays.parquet")
    combine = trials.set_index(["nfl_id", "event_id"], verify_integrity=True).to_dict("index")
    game = plays.set_index(["nfl_id", "game_id", "play_id"], verify_integrity=True).to_dict("index")
    assert len({p["nfl_id"] for p in players}) == len(players)
    verified = before = targeted = 0
    for player in players:
        pid = player["nfl_id"]
        for trace in player["trials"]:
            row = combine.pop((pid, trace["event_id"]))
            verify_track(trace, pid, row["exit_distance_05"])
        for trace in player["routes"]:
            row = game.pop((pid, trace["game_id"], trace["play_id"]))
            verify_track(trace, pid, row["game_exit_distance_05"])
            assert trace["pass_result"] == row["pass_result"]
            assert trace["targeted"] == row["target"]
            gap = row["separation_at_pass_forward"]
            assert trace["separation"] == (float(gap) if pd.notna(gap) else None)
            marked = [v["t"] for v in trace["events"] if v["label"] == "pass_forward"]
            lag = row["throw_after_break"]
            if pd.isna(lag):
                assert trace["throw_lag"] is None and marked == []
                continue
            assert trace["throw_lag"] == lag and marked == [lag]
            assert row["pass_result"] in {"I", "C", "IN"}
            assert row["time_to_throw"] > 0 and lag <= row["terminal_after_break"] + 1e-6
            if pd.notna(gap):
                verified += 1
                if trace["targeted"]:
                    targeted += 1
                    before += int(lag < .5)
    assert not combine and not game
    timing = json.loads((root / "outputs/validation/validation_summary.json").read_text())["release_timing"]
    assert targeted == timing["targeted"]["routes"] and before == timing["targeted"]["before_endpoint"]
    assert verified == targeted + timing["untargeted"]["routes"]
    record = {"status": "passed", "scope": "Saved viewer data, excluding browser interactions",
              "viewer_sha256": hashlib.sha256(html.read_bytes()).hexdigest(), "players": len(players),
              "combine_traces": len(trials), "nfl_traces": len(plays),
              "censored_nfl_windows": int(plays.game_exit_distance_05.isna().sum()),
              "timed_separations": verified, "targeted": targeted, "targeted_before_endpoint": before,
              "checks": ["Unique trace keys", "Chronology and alignment", "Five-frame progress and censoring",
                         "Pass status and release marker", "Target status and separation", "Article timing totals"]}
    (root / "outputs/review_verification.json").write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    verify()
