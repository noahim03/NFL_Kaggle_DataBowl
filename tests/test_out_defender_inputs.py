"""The companion notebook must accept both official Kaggle input layouts."""
import importlib.util
from pathlib import Path
import sys
import zipfile

import numpy as np
import pandas as pd
import pytest

scripts = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(scripts))
spec = importlib.util.spec_from_file_location("out_defender_inputs", scripts / "audit_out_defender_windows.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def test_zip_and_extracted_input_members_are_identical(tmp_path):
    raw = b"game_id,play_id,nfl_id,frame_id,x,y\n1,2,3,1,4,5\n"
    folder = tmp_path / "extracted" / "train"; folder.mkdir(parents=True)
    (folder / "input_2023_w01.csv").write_bytes(raw)
    (folder / "output_2023_w01.csv").write_bytes(b"not an input")
    archive = tmp_path / "official.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("arbitrary_official_prefix/train/input_2023_w01.csv", raw)
        z.writestr("arbitrary_official_prefix/train/output_2023_w01.csv", b"not an input")
    assert list(audit.input_members(archive)) == list(audit.input_members(folder)) == [("input_2023_w01.csv", 2023, 1, raw)]


def test_ambiguous_duplicate_input_files_cannot_double_count(tmp_path):
    archive = tmp_path / "ambiguous.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("a/input_2023_w01.csv", "first")
        z.writestr("b/input_2023_w01.csv", "second")
    with pytest.raises(ValueError, match="Duplicate input"):
        list(audit.input_members(archive))


def test_empty_tracking_source_cannot_masquerade_as_a_zero_sample(tmp_path):
    with pytest.raises(ValueError, match="No official input"):
        list(audit.input_members(tmp_path))


@pytest.mark.parametrize("layout", ["archive", "extracted"])
@pytest.mark.parametrize("defect", [None, "partial", "wrong_season", "extra_season", "extra_week"])
def test_out_study_requires_all_and_only_the_eighteen_2023_weeks(tmp_path, layout, defect):
    names = [f"input_2023_w{i:02}.csv" for i in range(1, 19)]
    if defect == "partial":
        names.pop()
    elif defect == "wrong_season":
        names[-1] = "input_2024_w18.csv"
    elif defect == "extra_season":
        names.append("input_2024_w01.csv")
    elif defect == "extra_week":
        names.append("input_2023_w19.csv")
    names.append("output_2023_w01.csv")
    if layout == "archive":
        source = tmp_path / "official.zip"
        with zipfile.ZipFile(source, "w") as z:
            for name in names:
                z.writestr(f"train/{name}", "fixture")
    else:
        source = tmp_path / "train"
        source.mkdir()
        for name in names:
            (source / name).write_text("fixture")
    stream = audit.input_members(source, require_complete_2023=True)
    if defect:
        with pytest.raises(ValueError, match="exactly 18 weekly 2023 inputs"):
            next(stream)
    else:
        assert [week for _, _, week, _ in stream] == list(range(1, 19))


def test_endpoint_changes_are_distinct_from_midwindow_switches_and_opposite_gap_changes():
    # Synthetic distances test method semantics. All three windows switch at least
    # once, two finish with a changed nearest ID, and just one reverses direction.
    times = pd.date_range("2023-01-01", periods=11, freq="100ms", tz="UTC")
    receiver = pd.DataFrame({"timestamp": times, "x": 0., "y": 0.})
    first = receiver.assign(nfl_id=10, player_role="Defensive Coverage", player_side="Defense",
                            x=np.linspace(2., 4., 11))
    rows = []
    for end_distance in [1., 3., 5.]:
        second = first.assign(nfl_id=20, x=np.interp(np.arange(11), [0, 5, 10], [6., 1., end_distance]))
        result = audit.measure_window(receiver, pd.concat([first, second]), times[5])
        assert result["window_status"] == "complete"
        assert result["nearest_id_switches"] >= 1
        rows.append(result)
    result = audit.endpoint_summary(pd.DataFrame(rows))
    assert result["nearest_defender_changed_at_end_routes"] == 2
    assert result["fixed_gap_grew_nearest_gap_shrank_routes"] == 1
    assert result["median_fixed_minus_nearest_at_end_yd_changed"] == pytest.approx(2.)
    assert result["minimum_observed_coverage_defenders"] == result["maximum_observed_coverage_defenders"] == 2
