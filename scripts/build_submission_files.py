"""Stage only clean manual-import materials that match both verified executions."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil

import nbformat

if __package__:
    from .verify_defender_notebook import verify_inline_article
else:
    from verify_defender_notebook import verify_inline_article


ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "dist/university_track"
EDITIONS = [
    ("writeup.md", "wr_cut_translation", "outputs/notebook_verification.json"),
    ("writeup_defender_extension.md", "wr_defender_validation",
     "outputs/external_audit/defender_notebook_verification.json"),
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    files = {"submission_checklist.md": ROOT / "docs/submission_checklist.md"}
    for article, name, evidence in EDITIONS:
        record = json.loads((ROOT / evidence).read_text())
        clean = ROOT / "notebooks" / f"{name}.ipynb"
        executed = ROOT / "notebooks" / f"{name}.executed.ipynb"
        if (record["status"] != "passed" or record["notebook_errors"]
                or not record["default_public_output_cleanup_verified"]
                or digest(clean) != record["notebook_sha256"]
                or digest(executed) != record["executed_notebook_sha256"]):
            raise ValueError(f"Re-run the verifier for {name} before staging.")
        source = nbformat.read(clean, as_version=4)
        if any(c.get("outputs") or c.get("execution_count") is not None for c in source.cells):
            raise ValueError(f"Use a clean notebook for {name}.")
        check = nbformat.read(executed, as_version=4)
        text = (ROOT / article).read_text()
        if verify_inline_article(check, ROOT, ROOT, text) != 8:
            raise ValueError(f"Article and executed figures disagree for {name}.")
        files[article] = ROOT / article
        files[clean.name] = clean
        print(f"{article} · {len(text.split())} words · 8 figures · {clean.name}")
    manifest = json.loads((ROOT / "outputs/figures/figure_manifest.json").read_text())
    for number, item in enumerate(manifest, 1):
        path = Path(item["file"])
        if path.parent != Path("outputs/figures") or not path.name.startswith(f"fig{number:02d}_") or path.suffix != ".png":
            raise ValueError(f"Unexpected artwork path for figure {number}")
        files[str(path)] = ROOT / path
    if DESTINATION.is_symlink() or any(p.is_symlink() for p in DESTINATION.rglob("*")):
        raise ValueError("Manual staging requires a dedicated local folder without symlinks.")
    unexpected = [f for f in DESTINATION.rglob("*") if f.is_file() and f.name != ".DS_Store"
                  and str(f.relative_to(DESTINATION)) not in files]
    if unexpected:
        raise ValueError(f"Unexpected files in manual staging directory. Review {unexpected}")
    for name, path in files.items():
        target = DESTINATION / name
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(path, target)
        if digest(path) != digest(target):
            raise ValueError(f"Copy mismatch for {name}")
    print(f"Verified {len(files)} files in {DESTINATION.relative_to(ROOT)}. No upload performed.")


if __name__ == "__main__":
    build()
