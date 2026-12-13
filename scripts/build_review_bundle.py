"""Package local review deliverables without raw inputs or caches."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parents[1]
patterns = [
    "README.md", "nfl-big-data-bowl-2027.md", "writeup.md", "writeup_defender_extension.md", "pyproject.toml", "requirements-lock.txt",
    "src/wrstudy/*.py", "tests/*.py", "scripts/*.py", "docs/*.md", "docs/*.json",
    "rules/*.md", "rules/*as-provided.txt",
    "notebooks/*.ipynb", "outputs/figures/*.png", "outputs/figures/*.svg",
    "outputs/figures/figure_manifest.json", "outputs/run_summary.json", "outputs/diagnostics/turn_direction.json",
    "outputs/notebook_verification.json", "outputs/review_verification.json", "outputs/diagnostics/aggregate_evidence.json",
    "outputs/review/movement_review.html", "outputs/review/review_summary.json",
    "outputs/robustness/robustness_summary.json", "data/derived/input_manifest.json",
    "outputs/external_audit/defender_notebook_verification.json",
    "outputs/external_audit/out_defender_windows/summary.json",
    "outputs/external_audit/out_defender_windows/source_manifest.json",
    "outputs/external_audit/hitch_windows/summary.json",
]
files = sorted({p for pattern in patterns for p in ROOT.glob(pattern) if p.is_file()})
manifest = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in files}
destination = ROOT / "dist/wr_cut_study_review_bundle.zip"
destination.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
    for p in files:
        archive.write(p, p.relative_to(ROOT))
    archive.writestr("BUNDLE_MANIFEST.json", json.dumps(manifest, indent=2) + "\n")
    archive.writestr("BUNDLE_README.txt", """LOCAL REVIEW BUNDLE

Do not upload this archive. See docs/submission_checklist.md for the clean files.
Start with writeup_defender_extension.md and notebooks/wr_defender_validation.ipynb
for the primary study plus exploratory defender validation. The companion reads
both official 2027 and 2026 inputs; no raw external data are included here.
The 2027-only materials are writeup.md and notebooks/wr_cut_translation.executed.ipynb.
The clean notebook is notebooks/wr_cut_translation.ipynb.
Open outputs/review/movement_review.html directly in a browser.

This local bundle includes a data-bearing movement review appendix and
executed analysis figures. Keep it within the authorized competition workflow.
It is not a separately published tracking dataset. Raw inputs, caches and
player-level CSV/Parquet outputs are excluded. Rebuild those using the official
competition inputs and the notebook. Publication is manual; see README.md.
The earlier dated review archive exists only in the original workspace.

BUNDLE_MANIFEST.json records SHA-256 hashes of every included project file.
""")
with zipfile.ZipFile(destination) as archive:
    assert archive.testzip() is None
    for name, expected in manifest.items():
        assert hashlib.sha256(archive.read(name)).hexdigest() == expected
print(f"Verified {len(files)} project files in {destination.relative_to(ROOT)}")
