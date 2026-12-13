"""Check the 2027-only notebook against a fresh Kaggle-style input mount."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

import nbformat
from nbclient import NotebookClient
import pandas as pd

if __package__:
    from .verify_defender_notebook import PRIMARY_COMPARISONS, compare_json, verify_inline_article
else:
    from verify_defender_notebook import PRIMARY_COMPARISONS, compare_json, verify_inline_article


ROOT = Path(__file__).resolve().parents[1]


def mount_official_inputs(folder: Path, source: Path, manifest: list[dict]) -> Path:
    """Keep large inputs in place while exercising nested competition discovery."""
    mount = folder / "input/competitions/nfl-big-data-bowl-2027"
    mount.mkdir(parents=True)
    names = [item["file"] for item in manifest]
    assert len(names) == len(set(names)) == 8
    for name in names:
        assert Path(name).name == name and name.endswith(".csv")
        original = source / name
        if not original.is_file():
            raise FileNotFoundError(f"Missing official 2027 input: {original}")
        (mount / name).symlink_to(original.resolve())
    return mount


def verify() -> dict:
    source = ROOT / "notebooks/wr_cut_translation.ipynb"
    notebook = nbformat.read(source, as_version=4)
    cleanup = [i for i, cell in enumerate(notebook.cells)
               if "publication-cleanup" in cell.metadata.get("tags", [])]
    assert cleanup == [len(notebook.cells) - 1], "The final cell must prepare public outputs."
    assert all("FileLink(" not in cell.source for cell in notebook.cells)
    official = Path(os.environ.get("WRSTUDY_DATA_DIR") or ROOT / "nfl-big-data-bowl-2027").resolve()
    input_manifest = json.loads((ROOT / "data/derived/input_manifest.json").read_text())
    comparisons = [Path("outputs") / group / name
                   for group, names in PRIMARY_COMPARISONS.items() for name in names]
    viewer = Path("outputs/review/movement_review.html")
    with tempfile.TemporaryDirectory(prefix="wrstudy notebook ") as temporary:
        folder = Path(temporary)
        execution = folder / "kaggle/working"
        execution.mkdir(parents=True)
        work = execution / "wr-study-output"
        checked = folder / "private verification snapshot"
        mount = mount_official_inputs(execution.parent, official, input_manifest)
        assert not any(execution.iterdir())
        # The kernel must discover inputs and use the default publication settings.
        env = os.environ.copy()
        for name in ["WRSTUDY_DATA_DIR", "WRSTUDY_WORK_DIR", "WRSTUDY_KEEP_PRIVATE_ARTIFACTS",
                     "KAGGLE_INPUT_DIR", "BDB2026_TRACKING_INPUT", "PYTHONPATH"]:
            env.pop(name, None)
        env["MPLCONFIGDIR"] = str(folder / "matplotlib cache")
        client = NotebookClient(notebook, timeout=900, kernel_name="python3",
                                resources={"metadata": {"path": str(execution)}})
        with client.setup_kernel(cwd=str(execution), env=env):
            for index, cell in enumerate(notebook.cells):
                if index == cleanup[0]:
                    # Copy privately before executing the unmodified final cleanup cell.
                    for relative in [*comparisons, viewer]:
                        target = checked / relative
                        target.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(work / relative, target)
                client.execute_cell(cell, index)
        errors = [out for cell in notebook.cells for out in cell.get("outputs", [])
                  if out.output_type == "error"]
        assert not errors
        for relative in comparisons:
            pd.testing.assert_frame_equal(pd.read_csv(ROOT / relative), pd.read_csv(checked / relative),
                                          check_exact=False, rtol=1e-10, atol=1e-10)
        assert (checked / viewer).read_bytes() == (ROOT / viewer).read_bytes()
        summary = json.loads((work / "outputs/run_summary.json").read_text())
        expected = json.loads((ROOT / "outputs/run_summary.json").read_text())
        for key in ["samples", "code_sha256", "algorithm", "seed", "report"]:
            compare_json(expected[key], summary[key], key)
        diagnostics = sorted((work / "outputs/diagnostics").glob("*.json"))
        assert {"turn_direction.json", "aggregate_evidence.json"} <= {p.name for p in diagnostics}
        assert json.loads((work / "outputs/input_check.json").read_text())["matched"]
        for path in diagnostics:
            compare_json(json.loads((ROOT / path.relative_to(work)).read_text()),
                         json.loads(path.read_text()), path.name)
        assert json.loads((work / "outputs/primary_input_manifest.json").read_text()) == input_manifest
        assert all((mount / row["file"]).is_symlink() and
                   (mount / row["file"]).stat().st_size == row["bytes"] for row in input_manifest)
        assert not (work / "data").exists() and not (work / viewer).exists()
        assert not any(p.suffix.lower() in {".csv", ".parquet", ".html"} for p in execution.rglob("*"))
        publication = json.loads((work / "outputs/publication_manifest.json").read_text())
        assert not publication["private_artifacts_retained"]
        article = (work / "writeup.md").read_text()
        assert article == (ROOT / "writeup.md").read_text()
        assert len(article.split()) <= 2000
        inline_count = verify_inline_article(notebook, work, ROOT, article)
        assert inline_count == summary["report"]["figures"] == 8

        saved = ROOT / "notebooks/wr_cut_translation.executed.ipynb"
        nbformat.write(notebook, saved)
        record = {
            "status": "passed", "fresh_output_directory": True, "execution_directory_was_empty": True,
            "input_discovery": "Local Kaggle-style sibling input/competitions mount, 8 individual CSV links",
            "input_manifest_matches": True, "raw_csv_cache_reused": False, "notebook_errors": len(errors),
            "rendered_figures": inline_count, "inline_text_matches_article": True,
            "inline_pngs_match_local_pixels": True, "review_matches_before_cleanup": True,
            "default_public_output_cleanup_verified": True, "publication": publication,
            "compared_files": [str(p.relative_to("outputs")) for p in comparisons],
            "compared_diagnostics": [str(p.relative_to(work)) for p in diagnostics],
            "numeric_tolerance": 1e-10, "report": summary["report"],
            "versions": summary["versions"], "python": summary["python"],
            "notebook_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "executed_notebook_sha256": hashlib.sha256(saved.read_bytes()).hexdigest(),
        }
    (ROOT / "outputs/notebook_verification.json").write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
    print(json.dumps(record, indent=2))
    return record


if __name__ == "__main__":
    verify()
