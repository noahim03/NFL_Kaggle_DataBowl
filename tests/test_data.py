"""Football identity checks for opponent context, using small synthetic rows."""

import pandas as pd
import pytest

from wrstudy.data import RAW_FILES, canonicalize_team_context, find_data_dir


def test_nested_competition_inputs_require_one_complete_data_root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    mount = tmp_path / "input" / "competitions"
    monkeypatch.setenv("KAGGLE_INPUT_DIR", str(mount))
    for label in ["first", "second"]:
        folder = mount / label
        folder.mkdir(parents=True)
        for name in RAW_FILES:
            (folder / name).touch()
        if label == "first":
            assert find_data_dir() == folder.resolve()
    with pytest.raises(ValueError, match="Multiple 2027"):
        find_data_dir()
    assert find_data_dir(folder) == folder.resolve()


def row(team="LAR", home="LA", away="SEA", possession="LA"):
    return {"game_id": 1, "play_id": 2, "nfl_id": 3, "team_abbr": team,
            "home_team_abbr": home, "visitor_team_abbr": away,
            "possession_team": possession}


def test_aliased_home_receiver_is_assigned_away_opponent():
    original = pd.DataFrame([row()])
    result = canonicalize_team_context(original)
    assert result.opponent.tolist() == ["SEA"]
    assert result.home_team_abbr.tolist() == ["LAR"]
    assert result.possession_team.tolist() == ["LAR"]
    assert result.home_team_abbr_raw.tolist() == ["LA"]
    assert original.home_team_abbr.tolist() == ["LA"]


def test_aliased_away_receiver_and_opponent_are_consistent_across_spellings():
    original = pd.DataFrame([
        row(team="LA", home="SEA", away="LAR"),
        row(team="SEA", home="SEA", away="LA", possession="SEA"),
        row(team="SEA", home="SEA", away="LAR", possession="SEA"),
    ])
    result = canonicalize_team_context(original)
    assert result.opponent.tolist() == ["SEA", "LAR", "LAR"]
    assert result.team_abbr.tolist() == ["LAR", "SEA", "SEA"]
    assert result.team_abbr_raw.tolist() == ["LA", "SEA", "SEA"]
    pd.testing.assert_frame_equal(canonicalize_team_context(result), result)


@pytest.mark.parametrize("invalid", [
    row(team="NYJ"), row(team=None), row(home=None), row(away=""),
    row(home="LA", away="LAR"),
])
def test_invalid_participant_link_fails_with_route_identity(invalid):
    with pytest.raises(ValueError, match="Invalid team/game linkage in 1 route rows") as error:
        canonicalize_team_context(pd.DataFrame([row(), invalid]))
    assert "game_id" in str(error.value)
    assert "nfl_id" in str(error.value)
