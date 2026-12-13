"""Join integrity and receiver-specific scope of external charting."""
import importlib.util
import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location("external_audit", Path(__file__).resolve().parents[1] / "scripts/audit_external_overlap.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def test_ambiguous_and_missing_keys_cannot_multiply_route_rows():
    for frame in [pd.DataFrame({"game": [1, 1], "play": [2, 2]}),
                  pd.DataFrame({"game": [1, None], "play": [2, 3]})]:
        with pytest.raises(ValueError):
            audit.require_unique(frame, ["game", "play"], "fixture")


def test_player_id_mapping_flags_disagreement_and_does_not_guess_by_name():
    cohort = pd.DataFrame({"nfl_id": [1, 2], "display_name": ["Receiver A", "Receiver B"],
                           "birth_date": ["2000-01-01", "2000-02-01"], "draft_year": [2023, 2024]})
    external = pd.DataFrame({"nfl_id": ["1", "3"], "gsis_id": ["a", "b"],
                             "display_name": ["Receiver A", "Receiver B"],
                             "birth_date": ["2000-01-02", "2000-02-01"], "draft_year": [2023, 2024]})
    mapped = audit.map_players(cohort, external)
    assert mapped.id_match.tolist() == [True, False]
    assert mapped.birth_date_disagreement.tolist() == [True, False]
    assert pd.isna(mapped.iloc[1].gsis_id)


def test_target_charting_never_applies_to_untargeted_or_mismatched_receivers():
    frame = pd.DataFrame({"target": [True, False, True, True], "gsis_id": ["a", "b", "c", None],
                          "pbp_receiver_player_id": ["a"] * 4, "charting_matched": [True] * 4,
                          "participation_route": ["HITCH/CURL"] * 4,
                          **{"charting_" + field: [False] * 4 for field in audit.TARGET_CHARTING_FIELDS}})
    masked = audit.mask_receiver_fields(frame)
    assert masked.target_only_charting_eligible.tolist() == [True, False, False, False]
    assert masked.participation_route.notna().tolist() == [True, False, False, False]
    for field in audit.TARGET_CHARTING_FIELDS:
        assert masked["charting_" + field].notna().tolist() == [True, False, False, False]
        assert masked.iloc[0]["charting_" + field] == False  # False is observed, not missing.


def test_defender_acquisition_status_requires_current_archive_hash(tmp_path):
    assert not audit.defender_tracking_status(tmp_path)["external_defender_tracks_acquired"]
    archive = tmp_path / "data/external/bdb2026/nfl-big-data-bowl-2026-analytics.zip"
    result = tmp_path / "outputs/external_audit/bdb2026/summary.json"
    archive.parent.mkdir(parents=True); result.parent.mkdir(parents=True)
    archive.write_bytes(b"synthetic provenance test only")
    result.write_text(json.dumps({"archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
                                 "paired_receiver_defender_windows": None, "next_gate": "validate windows"}))
    status = audit.defender_tracking_status(tmp_path)
    assert status["external_defender_tracks_acquired"]
    assert status["paired_receiver_defender_windows"] is None
    assert status["tracking_blocker"] is None
    archive.write_bytes(b"different bytes")
    assert not audit.defender_tracking_status(tmp_path)["external_defender_tracks_acquired"]
