"""Execute the two-source companion in a clean directory and compare results."""
from __future__ import annotations

from contextlib import contextmanager
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import zipfile

import nbformat
from nbclient import NotebookClient
import pandas as pd
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
PRIMARY_COMPARISONS = {
    "models": ["cv_predictions.csv", "model_metrics.csv", "model_improvements.csv", "class_holdout_predictions.csv", "class_holdout_improvements.csv"],
    "sensitivity_no_game_geometry": ["cv_predictions.csv", "model_metrics.csv", "model_improvements.csv", "class_holdout_predictions.csv", "class_holdout_improvements.csv"],
    "robustness": ["rookie_cv_predictions.csv", "rookie_holdout_predictions.csv", "partition_gains.csv", "partition_summary.csv"],
}
SUPPLEMENT_COMPARISONS = ["receiver_alignment.csv", "route_window_audit.csv", "per_player_coverage.csv", "sample_funnel.csv"]


@contextmanager
def environment(values):
    before = {key: os.environ.get(key) for key in values}
    os.environ.update({key: str(value) for key, value in values.items()})
    try:
        yield
    finally:
        for key, value in before.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def compare_json(expected, actual, trail=""):
    """Compare numerical summaries without timestamp/path-dependent metadata."""
    if isinstance(expected, dict):
        assert set(expected) == set(actual), trail
        for key in expected:
            compare_json(expected[key], actual[key], f"{trail}/{key}")
    elif isinstance(expected, (int, float)) and not isinstance(expected, bool):
        assert abs(expected - actual) <= 1e-10 * max(1., abs(expected)), (trail, expected, actual)
    else:
        assert expected == actual, (trail, expected, actual)


def verify_inline_article(notebook, work, reference_root, candidate):
    """Compare the saved article with what readers see in the executed notebook."""
    manifest = json.loads((work / "outputs/figures/figure_manifest.json").read_text())
    assert manifest == json.loads((reference_root / "outputs/figures/figure_manifest.json").read_text())
    assert [item["number"] for item in manifest] == list(range(1, 9))
    assert len({item["file"] for item in manifest}) == len(manifest)
    article_cells = [cell for cell in notebook.cells if "study-article" in cell.metadata.get("tags", [])]
    assert len(article_cells) == 9
    figures = [out for cell in notebook.cells for out in cell.get("outputs", [])
               if "image/png" in out.get("data", {})]
    assert len(figures) == len(manifest)
    passages = []
    for item, cell, image_output in zip(manifest, article_cells, figures):
        number = item["number"]
        opening, embedded, caption = cell.outputs
        assert embedded is image_output, f"Figure {number} displays out of order"
        assert embedded.metadata["image/png"]["alt"] == item["alt"] and item["alt"].strip()
        saved = work / item["file"]
        assert base64.b64decode(embedded.data["image/png"], validate=True) == saved.read_bytes(), item["file"]
        with Image.open(saved) as rebuilt, Image.open(reference_root / item["file"]) as local:
            assert rebuilt.size == local.size
            assert rebuilt.convert("RGBA").tobytes() == local.convert("RGBA").tobytes(), item["file"]
        label = f"Figure {number}. {item['title']}"
        caption_text = caption.data["text/markdown"]
        assert caption_text.startswith(f"*Figure {number}. ") and caption_text.endswith("*")
        passages.extend([opening.data["text/markdown"], f"![{label}]({item['file']})", caption_text])
    closing, = article_cells[-1].outputs
    passages.append(closing.data["text/markdown"])
    assert "\n\n".join(passages).strip() == candidate.strip()
    return len(figures)


def verify() -> dict:
    source = ROOT / "notebooks/wr_defender_validation.ipynb"
    notebook = nbformat.read(source, as_version=4)
    original_primary = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in
                        [ROOT / "writeup.md", ROOT / "notebooks/wr_cut_translation.ipynb", ROOT / "notebooks/wr_cut_translation.executed.ipynb"]}
    comparisons = []
    with tempfile.TemporaryDirectory(prefix="wr defender notebook ") as temporary:
        folder = Path(temporary)
        execution = folder / "kaggle/working"
        work = execution / "wr-defender-validation-output"
        checked = folder / "private verification snapshot"
        execution.mkdir(parents=True)
        assert not work.exists()
        source_2027 = Path(os.environ.get("WRSTUDY_DATA_DIR", ROOT / "nfl-big-data-bowl-2027")).resolve()
        source_2026 = Path(os.environ.get("BDB2026_TRACKING_INPUT", ROOT / "data/external/bdb2026/nfl-big-data-bowl-2026-analytics.zip")).resolve()
        # Force the same discovery path as a fresh Kaggle CPU run. Check the
        # extracted form against a local reference built from the official ZIP.
        mount = execution.parent / "input/competitions"
        primary_input = mount / "nfl-big-data-bowl-2027"
        weekly = mount / "nfl-big-data-bowl-2026-analytics/train"
        primary_input.mkdir(parents=True)
        weekly.mkdir(parents=True)
        for item in json.loads((ROOT / "data/derived/input_manifest.json").read_text()):
            filename = item["file"]
            assert Path(filename).name == filename
            (primary_input / filename).symlink_to(source_2027 / filename)
        if source_2026.is_file():
            with zipfile.ZipFile(source_2026) as archive:
                for info in archive.infolist():
                    name = Path(info.filename).name
                    if re.fullmatch(r"input_\d{4}_w\d{2}\.csv", name):
                        with archive.open(info) as src, (weekly / name).open("xb") as dst:
                            shutil.copyfileobj(src, dst)
        else:
            for path in source_2026.rglob("input_*_w*.csv"):
                (weekly / path.name).symlink_to(path)
        assert len(list(weekly.glob("*.csv"))) == 18 and not any(execution.iterdir())
        overrides = {k: "" for k in ["WRSTUDY_DATA_DIR", "BDB2026_TRACKING_INPUT",
                     "WRSTUDY_WORK_DIR", "KAGGLE_INPUT_DIR", "WRSTUDY_KEEP_PRIVATE_ARTIFACTS", "PYTHONPATH"]}
        overrides["MPLCONFIGDIR"] = folder / "matplotlib cache"
        with environment(overrides):
            client = NotebookClient(notebook, timeout=900, kernel_name="python3",
                                    resources={"metadata": {"path": str(execution)}})
            # Snapshot verification evidence immediately before the real final cleanup
            # cell, then execute that cell in the same kernel under default public mode.
            with client.setup_kernel(cwd=str(execution)):
                for index, cell in enumerate(notebook.cells):
                    if "publication-cleanup" in cell.get("metadata", {}).get("tags", []):
                        selected = [Path("outputs") / group / name for group, names in PRIMARY_COMPARISONS.items() for name in names]
                        selected += [Path("outputs/external_audit/out_defender_windows") / name for name in SUPPLEMENT_COMPARISONS]
                        selected += [Path(p) for p in ["outputs/run_summary.json", "outputs/external_audit/out_defender_windows/summary.json",
                            "data/derived/input_manifest.json", "outputs/review/movement_review.html", "writeup_defender_extension.md"]]
                        for relative in selected:
                            target = checked / relative; target.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copyfile(work / relative, target)
                    client.execute_cell(cell, index, execution_count=client.code_cells_executed + 1)
            client.set_widgets_metadata()
        errors = [output for cell in notebook.cells if cell.cell_type == "code"
                  for output in cell.get("outputs", []) if output.output_type == "error"]
        assert not errors
        for subfolder, filenames in PRIMARY_COMPARISONS.items():
            for name in filenames:
                relative = Path("outputs") / subfolder / name
                pd.testing.assert_frame_equal(pd.read_csv(ROOT / relative), pd.read_csv(checked / relative),
                                              check_exact=False, rtol=1e-10, atol=1e-10)
                comparisons.append(str(relative))
        for name in SUPPLEMENT_COMPARISONS:
            relative = Path("outputs/external_audit/out_defender_windows") / name
            pd.testing.assert_frame_equal(pd.read_csv(ROOT / relative), pd.read_csv(checked / relative),
                                          check_exact=False, rtol=1e-10, atol=1e-10)
            comparisons.append(str(relative))
        primary = json.loads((work / "outputs/run_summary.json").read_text())
        local_primary = json.loads((ROOT / "outputs/run_summary.json").read_text())
        for key in ["samples", "code_sha256", "algorithm", "seed", "report"]:
            compare_json(local_primary[key], primary[key], key)
        direction_check = Path("outputs/diagnostics/turn_direction.json")
        compare_json(json.loads((ROOT / direction_check).read_text()),
                     json.loads((work / direction_check).read_text()), "turn_direction")
        evidence = Path("outputs/diagnostics/aggregate_evidence.json")
        compare_json(json.loads((ROOT / evidence).read_text()),
                     json.loads((work / evidence).read_text()), "aggregate_evidence")
        assert json.loads((work / "outputs/input_check.json").read_text())["matched"]
        expected_supplement = json.loads((ROOT / "outputs/external_audit/out_defender_windows/summary.json").read_text())
        supplement = json.loads((work / "outputs/external_audit/out_defender_windows/summary.json").read_text())
        # Source hashes/path labels may describe an equivalent ZIP versus extracted input;
        # comparisons below retain every substantive outcome and code hash.
        ignored = {"input_hashes", "source_manifest", "tracking_input", "tracking_source", "upstream_archive_sha256"}
        expected_values = {k: v for k, v in expected_supplement.items() if k not in ignored}
        actual_values = {k: v for k, v in supplement.items() if k not in ignored}
        compare_json(expected_values, actual_values, "supplement")
        input_manifest = json.loads((checked / "data/derived/input_manifest.json").read_text())
        local_manifest = json.loads((ROOT / "data/derived/input_manifest.json").read_text())
        compare_json(local_manifest, input_manifest, "primary_input_manifest")
        assert (checked / "outputs/review/movement_review.html").read_bytes() == (ROOT / "outputs/review/movement_review.html").read_bytes()
        assert not (work / "data").exists()
        assert not (work / "outputs/review/movement_review.html").exists()
        assert not list(work.rglob("*.parquet"))
        assert not list(work.rglob("*.csv"))
        publication = json.loads((work / "outputs/publication_manifest.json").read_text())
        assert not publication["private_artifacts_retained"]
        candidate = (work / "writeup_defender_extension.md").read_text()
        assert candidate == (ROOT / "writeup_defender_extension.md").read_text()
        candidate_words = len(re.findall(r"\S+", candidate))
        candidate_figures = len(re.findall(r"!\[[^\]]*\]\(", candidate))
        strict_count = len(re.findall(r"[^\W_]+", candidate))
        assert max(candidate_words, strict_count) < 2000 and candidate_figures == 8
        inline_count = verify_inline_article(notebook, work, ROOT, candidate)
        saved = ROOT / "notebooks/wr_defender_validation.executed.ipynb"
        nbformat.write(notebook, saved)
        record = {"status": "passed", "fresh_output_directory": True, "execution_directory_was_empty": True,
                  "input_discovery": "Nested sibling input/competitions mount with 8 CSVs and 18 extracted tracking weeks",
                  "input_hashes_match": True, "compared_aggregate_diagnostics": True,
                  "raw_csv_cache_reused": False, "network_downloads": False, "notebook_errors": len(errors),
                  "inline_article_figures": inline_count, "additional_rendered_figures": 0,
                  "compared_files": comparisons, "compared_direction_diagnostic": str(direction_check),
                  "default_public_output_cleanup_verified": True, "publication": publication,
                  "numeric_tolerance": 1e-10, "primary_report": primary["report"],
                  "extended_report": {"file": "writeup_defender_extension.md", "words": candidate_words,
                                      "strict_word_count": strict_count,
                                      "figures": candidate_figures, "byte_identical_to_local": True,
                                      "inline_text_matches_article": True, "inline_pngs_match_local_pixels": True},
                  "primary_samples": primary["samples"], "supplement_summary": supplement,
                  "versions": primary["versions"], "python": primary["python"],
                  "notebook_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                  "executed_notebook_sha256": hashlib.sha256(saved.read_bytes()).hexdigest(),
                  "preserved_primary_files": original_primary}
    for relative, expected_hash in original_primary.items():
        assert hashlib.sha256((ROOT / relative).read_bytes()).hexdigest() == expected_hash
    destination = ROOT / "outputs/external_audit/defender_notebook_verification.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"status": record["status"], "compared_files": len(comparisons),
                      "notebook_errors": record["notebook_errors"],
                      "fresh_output_directory": record["fresh_output_directory"]}, indent=2))
    return record


if __name__ == "__main__":
    verify()
