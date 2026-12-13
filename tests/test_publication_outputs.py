"""Generated notebook cleanup must preserve inputs and unrelated projects."""
import importlib.util
import json
from pathlib import Path

import pytest

from wrstudy.reporting import submission_limits

spec = importlib.util.spec_from_file_location("defender_builder", Path(__file__).resolve().parents[1] / "scripts/build_defender_notebook.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


def owned(folder):
    folder.mkdir()
    (folder / ".wr_defender_notebook_output.json").write_text(json.dumps({"owner": "wr-defender-notebook-v1"}))
    return folder


def test_unrelated_directory_is_not_cleaned(tmp_path):
    project = tmp_path / "unrelated"; project.mkdir()
    (project / "data").mkdir(); (project / "data/input.csv").write_text("keep")
    with pytest.raises(ValueError, match="ownership marker"):
        builder.prepare_public_outputs(project)
    assert (project / "data/input.csv").read_text() == "keep"


def test_default_cleanup_removes_private_outputs_and_keeps_public_evidence(tmp_path):
    work = owned(tmp_path / "generated")
    fixtures = {"data/cache/frames.parquet": b"synthetic private fixture",
        "data/derived/input_manifest.json": b'{"source_hash": "fixture"}',
        "outputs/review/movement_review.html": b"synthetic coordinate fixture",
        "outputs/models/player_predictions.csv": b"synthetic row fixture",
        "outputs/external_audit/out_defender_windows/route_window_audit.csv": b"synthetic row fixture",
        "outputs/external_audit/out_defender_windows/summary.json": b'{"count": 3}',
        "outputs/figures/figure.png": b"synthetic figure fixture",
        "_source/implementation.py": b"# source", "writeup_defender_extension.md": b"# research"}
    for name, content in fixtures.items():
        path = work / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(content)
    official = tmp_path / "official_input.csv"; official.write_text("unchanged")
    result = builder.prepare_public_outputs(work)
    assert not result["private_artifacts_retained"]
    assert not (work / "data").exists()
    assert not list(work.rglob("*.csv"))
    assert not list(work.rglob("*.parquet"))
    assert not (work / "outputs/review").exists()
    assert (work / "outputs/figures/figure.png").read_bytes() == fixtures["outputs/figures/figure.png"]
    assert (work / "outputs/primary_input_manifest.json").read_bytes() == fixtures["data/derived/input_manifest.json"]
    assert (work / "outputs/external_audit/out_defender_windows/summary.json").exists()
    assert (work / "_source/implementation.py").exists()
    assert official.read_text() == "unchanged"


def test_cleanup_cannot_follow_symlink_to_official_inputs(tmp_path):
    work = owned(tmp_path / "generated")
    official = tmp_path / "official"; official.mkdir()
    (official / "tracking.csv").write_text("unchanged")
    (work / "data").symlink_to(official, target_is_directory=True)
    with pytest.raises(ValueError, match="outside"):
        builder.prepare_public_outputs(work)
    assert (official / "tracking.csv").read_text() == "unchanged"


def test_public_cleanup_flags_stray_exports_without_deleting_unrecognized_files(tmp_path):
    work = owned(tmp_path / "generated")
    misplaced = work / "unexpected.csv"
    misplaced.write_text("unrecognized")
    with pytest.raises(ValueError, match="Unrecognized export"):
        builder.prepare_public_outputs(work)
    assert misplaced.read_text() == "unrecognized"


def _article():
    return "\n\n".join(f"Paragraph {i}\n\n![Figure {i}. Title](outputs/figures/plot{i}.png)\n\n"
                       f"*Figure {i}. Caption*" for i in range(1, 9)) + "\n\nFinal note"


def test_eight_inline_figures_have_matching_manifest_order_captions_and_alt_text():
    manifest = [{"number": i, "title": "Title", "alt": f"Description {i}",
                 "file": f"outputs/figures/plot{i}.png"} for i in range(1, 9)]
    article = _article()
    limits = submission_limits(article, "study.md")
    assert limits["figures"] == 8 and limits["strict_word_count"] < 2000
    sections, last = builder.article_sections(article, manifest)
    assert len(sections) == 8 and last == "Final note"
    assert sections[0] == ("Paragraph 1", "outputs/figures/plot1.png",
                           "Description 1", "*Figure 1. Caption*")
    manifest[2]["alt"] = ""
    with pytest.raises(ValueError, match="Figure 3|figure 3"):
        builder.article_sections(article, manifest)


@pytest.mark.parametrize("extra", ["\n\n| A | B |\n|---|---|\n|1|2|",
                                   "\n\n![Extra](plot.png)", "\n<img src='plot.png'>",
                                   "\n\n<table></table>"])
def test_visual_budget_excludes_extra_tables_and_images(extra):
    with pytest.raises(ValueError, match="eight numbered"):
        submission_limits(_article() + extra, "study.md")


def test_markdown_token_count_also_limits_hyphenated_and_numeric_words():
    text = _article() + " half-second" * 1000
    assert len(text.split()) < 2000
    with pytest.raises(ValueError, match="Trim"):
        submission_limits(text, "study.md")
