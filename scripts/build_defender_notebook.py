"""Build the standalone, two-source defender-validation companion notebook."""
from __future__ import annotations

from pathlib import Path
import inspect
import json
import sys

import nbformat as nbf


ROOT = Path(__file__).resolve().parents[1]
EXTERNAL_SCRIPTS = ["audit_bdb2026.py", "audit_hitch_windows.py", "audit_out_defender_windows.py"]


def prepare_public_outputs(work, keep_private=False):
    """Remove only this notebook's generated private artifacts, after analysis."""
    import json
    from pathlib import Path
    import shutil

    work = Path(work).resolve()
    marker = work / ".wr_defender_notebook_output.json"
    if marker.is_symlink() or not marker.is_file() or json.loads(marker.read_text()).get("owner") != "wr-defender-notebook-v1":
        raise ValueError("Output ownership marker missing; refusing cleanup")
    if any(p.is_symlink() for p in work.rglob("*")):
        raise ValueError("Refusing cleanup through symlinks to files outside the notebook output")
    if keep_private:
        print("PRIVATE LOCAL MODE: row-level outputs and coordinate caches retained. Do not publish these files.")
        return {"private_artifacts_retained": True}
    retained = {}
    whitelist = ["outputs/external_audit/out_defender_windows/summary.json",
                 "outputs/external_audit/out_defender_windows/source_manifest.json",
                 "outputs/external_audit/out_defender_windows/specification.md"]
    for name in whitelist:
        path = work / name
        if path.is_file():
            retained[name] = path.read_bytes()
    manifest = work / "data/derived/input_manifest.json"
    if manifest.is_file():
        retained["outputs/primary_input_manifest.json"] = manifest.read_bytes()
    removed = []
    for name in ["data", "outputs/models", "outputs/sensitivity_no_game_geometry", "outputs/robustness",
                 "outputs/review", "outputs/validation", "outputs/external_audit"]:
        path = work / name
        if path.is_symlink() or not path.resolve().is_relative_to(work):
            raise ValueError("Refusing cleanup outside the owned output directory")
        if path.is_dir():
            shutil.rmtree(path); removed.append(name)
    for name, content in retained.items():
        path = work / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(content)
    for path in (work / "_source").rglob("__pycache__"):
        shutil.rmtree(path)
    if any(p.suffix.lower() in {".csv", ".parquet", ".html", ".zip", ".feather", ".pkl"}
           for p in work.rglob("*")):
        raise ValueError("Unrecognized export remains. Review the output directory before publishing.")
    record = {"private_artifacts_retained": False, "removed_generated_directories": removed,
              "retained": "Source code, writeups, eight figures, aggregate summaries and source hashes"}
    (work / "outputs/publication_manifest.json").write_text(json.dumps(record, indent=2) + "\n")
    print("Publication outputs prepared: raw caches, row-level exports and data-bearing HTML removed from this generated folder.")
    return record


def input_check_source(*, supplement=False):
    """Report a changed competition release without embedding rows in the notebook."""
    primary = json.loads((ROOT / "data/derived/input_manifest.json").read_text())
    expected = {row["file"]: row["sha256"] for row in primary}
    if supplement:
        audit = ROOT / "outputs/external_audit/out_defender_windows/summary.json"
        expected.update(json.loads(audit.read_text())["tracking_member_hashes"])
    code = """import warnings
inputs = json.loads((WORK / "data/derived/input_manifest.json").read_text())
observed = {row["file"]: row["sha256"] for row in inputs}
"""
    if supplement:
        code += 'observed.update(defender_summary["tracking_member_hashes"])\n'
    return code + f"reference_hashes = {expected!r}\n" + """
changed = sorted(k for k in set(observed) | set(reference_hashes) if observed.get(k) != reference_hashes.get(k))
(WORK / "outputs/input_check.json").write_text(json.dumps({"matched": not changed, "changed_files": changed}, indent=2))
if changed:
    warnings.warn("Source files differ from the reviewed release. Review the regenerated results before submission. " + ", ".join(changed))
else:
    print(f"Verified all {len(observed)} input CSVs against the reviewed data release.")
"""


def render_extension(primary_text: str, summary: dict) -> tuple[str, dict]:
    """Insert the prethrow identity check just before the film application."""
    from wrstudy.reporting import submission_limits

    marker = "**Monday film review**"
    if primary_text.count(marker) != 1:
        raise ValueError("The primary report changed. Review the insertion point.")
    n = summary["complete_windows"]
    switches = summary["nearest_defender_changed_at_end_routes"]
    opposing = summary["fixed_gap_grew_nearest_gap_shrank_routes"]
    sensitivity = summary["median_maximum_timing_change_yd_both_shifts"]
    if not (0 <= opposing <= switches <= n and sensitivity is not None):
        raise ValueError("Defender counts or two-sided timing sensitivity unavailable.")
    addition = f"""**Who was closest?**

I matched {summary['matched_input_routes']} of {summary['original_2023_out_cuts']} eligible 2023 cuts to [NFL Big Data Bowl 2026 Analytics tracking, CC BY-NC 4.0](https://www.kaggle.com/competitions/nfl-big-data-bowl-2026-analytics/data) by IDs and receiver coordinates. Reproducing the turn before release and requiring half a second on each side left {n} windows across {summary['complete_window_players']} receivers. This exploratory check favors later throws. Only {summary['targeted_complete_windows']} routes were targeted.

Only {summary['minimum_observed_coverage_defenders']}–{summary['maximum_observed_coverage_defenders']} coverage defenders were visible per window. On {switches} routes, different observed defenders were closest at the two endpoints. On **{opposing} routes**, the receiver gained distance from the initial defender while his gap to the nearest observed defender shrank. Assignment is unknown.

With the initial defender fixed, shifting the midpoint one frame each way left {summary['both_timing_shifts_complete']} windows measurable both ways. The median of the larger absolute changes in estimated separation gain was {sensitivity:.2f} yards.

"""
    text = primary_text.replace(marker, addition + marker)
    return text, submission_limits(text, "writeup_defender_extension.md")


def article_sections(article, figure_manifest):
    """Pair each article passage with its numbered figure, accessible text and caption."""
    import re

    figures = list(re.finditer(
        r"^!\[Figure (\d+)\. ([^\]\n]+)\]\(([^)\n]+)\)\n\n(\*Figure \1\. [^\n]+\*)$",
        article, flags=re.MULTILINE))
    if len(figures) != 8 or len(figure_manifest) != 8:
        raise ValueError("The article needs eight numbered figures with captions.")
    sections = []
    start = 0
    for number, (match, item) in enumerate(zip(figures, figure_manifest), start=1):
        label, title, filename, caption = match.groups()
        if (int(label) != number or item["number"] != number or filename != item["file"]
                or title != item["title"] or not item["alt"].strip()):
            raise ValueError(f"Article figure {number} disagrees with the generated figure manifest.")
        sections.append((article[start:match.start()].strip(), filename, item["alt"], caption))
        start = match.end()
    return sections, article[start:].strip()

BOOTSTRAP = r'''from pathlib import Path
import json
import os
import re
import sys
import zipfile

WORK = Path(os.environ.get("WRSTUDY_WORK_DIR") or "wr-defender-validation-output").resolve()
MARKER = WORK / ".wr_defender_notebook_output.json"
OWNER = {"owner": "wr-defender-notebook-v1", "workflow": "2027-and-2026"}
if WORK.exists() and any(WORK.iterdir()) and not MARKER.is_file():
    raise ValueError("Use an empty WRSTUDY_WORK_DIR; this notebook manages only its own generated output folder.")
if MARKER.is_file() and json.loads(MARKER.read_text()) != OWNER:
    raise ValueError("The existing output folder belongs to another workflow.")
if WORK.is_dir() and any(p.is_symlink() for p in WORK.rglob("*")):
    raise ValueError("Choose an output folder without symbolic links.")
WORK.mkdir(parents=True, exist_ok=True)
MARKER.write_text(json.dumps(OWNER) + "\n")
SOURCE = WORK / "_source"
EXTERNAL_SOURCE = SOURCE / "external_scripts"
(SOURCE / "wrstudy").mkdir(parents=True, exist_ok=True)
EXTERNAL_SOURCE.mkdir(parents=True, exist_ok=True)
sys.path[:0] = [str(SOURCE), str(EXTERNAL_SOURCE)]

REQUIRED_2027 = ["players.csv", "combine_results.csv", "combine_tracking.csv", "games.csv",
                 "player_play.csv", "game_tracking_2023.csv", "game_tracking_2024.csv",
                 "game_tracking_2025.csv"]
INPUT_PATTERN = re.compile(r"input_\d{4}_w\d{2}\.csv")

def one_candidate(candidates, label, variable):
    unique = sorted(set(Path(p).resolve() for p in candidates))
    if not unique:
        raise FileNotFoundError(f"{label} was not found. Attach its official competition data or set {variable}.")
    if len(unique) != 1:
        choices = "\n".join(str(p) for p in unique)
        raise ValueError(f"Multiple {label} inputs found. Set {variable} explicitly:\n{choices}")
    return unique[0]

cwd = Path.cwd()
mounts = [Path(os.environ["KAGGLE_INPUT_DIR"])] if os.environ.get("KAGGLE_INPUT_DIR") else [cwd / "input", cwd.parent / "input"]
mounts = sorted(set(p.resolve() for p in mounts if p.exists()))

def has_2027_files(folder):
    return folder.is_dir() and all((folder / name).is_file() for name in REQUIRED_2027)

if os.environ.get("WRSTUDY_DATA_DIR"):
    DATA_DIR = Path(os.environ["WRSTUDY_DATA_DIR"]).resolve()
    if not has_2027_files(DATA_DIR):
        raise FileNotFoundError("WRSTUDY_DATA_DIR must contain all eight official 2027 CSV files.")
else:
    candidates = [p for p in [cwd, cwd / "nfl-big-data-bowl-2027", cwd.parent / "nfl-big-data-bowl-2027"] if has_2027_files(p)]
    for mount in mounts:
        candidates.extend(p.parent for p in mount.rglob("combine_tracking.csv") if has_2027_files(p.parent))
    DATA_DIR = one_candidate(candidates, "2027 tracking", "WRSTUDY_DATA_DIR")

def has_tracking_csvs(folder):
    return folder.is_dir() and any(INPUT_PATTERN.fullmatch(p.name) for p in folder.rglob("input_*_w*.csv"))

if os.environ.get("BDB2026_TRACKING_INPUT"):
    TRACKING_INPUT = Path(os.environ["BDB2026_TRACKING_INPUT"]).resolve()
    if not ((TRACKING_INPUT.is_file() and zipfile.is_zipfile(TRACKING_INPUT)) or has_tracking_csvs(TRACKING_INPUT)):
        raise FileNotFoundError("BDB2026_TRACKING_INPUT must be the official 2026 ZIP or a directory containing its input tracking CSVs.")
else:
    candidates = []
    for parent in [cwd, cwd.parent]:
        local_folder = parent / "data/external/bdb2026"
        if local_folder.exists():
            candidates.extend(p for p in local_folder.glob("*big-data-bowl-2026*.zip") if zipfile.is_zipfile(p))
            candidates.extend(p.parent for p in local_folder.rglob("input_*_w*.csv") if INPUT_PATTERN.fullmatch(p.name))
    for mount in mounts:
        candidates.extend(p for p in mount.rglob("*big-data-bowl-2026*.zip") if zipfile.is_zipfile(p))
        candidates.extend(p.parent for p in mount.rglob("input_*_w*.csv") if INPUT_PATTERN.fullmatch(p.name))
    if not candidates:
        raise FileNotFoundError("This edition also requires official 2026 Analytics tracking. Use wr_cut_translation.ipynb with writeup.md for the 2027-only analysis.")
    TRACKING_INPUT = one_candidate(candidates, "2026 defender tracking", "BDB2026_TRACKING_INPUT")

print("Both official inputs located. No network access or precomputed audit files are required.")
'''


def build() -> Path:
    md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
    notebook = nbf.v4.new_notebook()
    notebook.cells = [
        md("""# Was the ball already out?

**NFL Big Data Bowl 2027 · WR speed-outs and NFL OUT routes**

Can a receiver's break explain separation recorded before he finished it? We align the throw with Combine and NFL movement, evaluate held-out receivers, and check how often the nearest observed defender changes. [Read the study and eight figures](#study-results).

Attach the official **NFL Big Data Bowl 2027** files and **NFL Big Data Bowl 2026 – Analytics** tracking. The older input can be a ZIP or an extracted directory containing all 18 weekly `input_2023_wWW.csv` files. Run all cells on a CPU with internet access off. The final cell retains the code, writeups, figures and aggregate summaries and removes temporary tracking exports."""),
        md("""### Inputs and readable implementation appendix

Optional environment overrides: `WRSTUDY_DATA_DIR` for the 2027 CSV directory, `BDB2026_TRACKING_INPUT` for the older ZIP or extracted tracking directory, `WRSTUDY_WORK_DIR` for writable outputs, and `KAGGLE_INPUT_DIR` for the input mount. Ambiguous matches require an explicit choice. No account login, rule acceptance or download occurs here.

The following collapsed cells contain readable source, written into the output directory with IPython `writefile`. The helper modules include the earlier feasibility tools; this notebook calls only the original primary pipeline and the OUT defender extension."""),
        code(BOOTSTRAP),
    ]
    hidden = {"tags": ["hide-input"], "jupyter": {"source_hidden": True}}
    for path in sorted((ROOT / "src/wrstudy").glob("*.py")):
        notebook.cells.append(code(f'%%writefile "{{SOURCE}}/wrstudy/{path.name}"\n' + path.read_text(), metadata=hidden.copy()))
    for name in EXTERNAL_SCRIPTS:
        notebook.cells.append(code(f'%%writefile "{{EXTERNAL_SOURCE}}/{name}"\n' + (ROOT / "scripts" / name).read_text(), metadata=hidden.copy()))
    notebook.cells.extend([
        md("""### Rebuild the primary study

The main analysis uses only 2027 inputs, a fixed seed, and whole receivers held out across all seasons. The code tunes ridge penalties in inner player folds. It centers the separation interaction within each training fold and retains the original uncentered comparison. Target status is used only to audit timing and held-out results. These checks and the defender extension are exploratory. The extension introduces no predictive fits."""),
        code('''import wrstudy
if Path(wrstudy.__file__).resolve().parent != SOURCE / "wrstudy":
    raise RuntimeError("Restart the kernel and run all cells to use the embedded source.")
from wrstudy.pipeline import run_study
primary_summary = run_study(DATA_DIR, WORK, seed=2027, force=True)
assert primary_summary["model_status"] == "complete"
assert primary_summary["report"]["words"] <= 2000
assert primary_summary["report"]["figures"] == 8
print("Primary study rebuilt using the official 2027 files.")'''),
        md("""### Verify the same receiver and retain the same defender

The extension audits the older raw input tracking, joins exact numeric game/play/player IDs, and aligns shared raw receiver coordinates to the 2027 timestamps. It checks metadata and within-play clocks before transferring the receiver clock to the observed defenders.

For each original OUT anchor, the unchanged receiver-only detector must reproduce the same timestamp using prethrow data. Its complete smoothing/turn-validation support must end before the throw or terminal event. The fixed measurement window spans anchor −0.5 to +0.5 seconds. We select the nearest observed coverage defender at the beginning and retain that identity for all eleven frames. Missing windows are excluded rather than interpolated or assembled from different defenders.

Anchor shifts of ±0.1 seconds retain the original defender; lost timing support is reported explicitly. These are sensitivity checks, not confidence intervals. Data selection favors later throws and cannot represent all OUT routes or all defensive assignments."""),
        code('''from contextlib import redirect_stdout
from io import StringIO
from audit_out_defender_windows import run as run_defender_audit
with redirect_stdout(StringIO()):
    defender_summary = run_defender_audit(WORK, tracking_input=TRACKING_INPUT)
assert defender_summary["predictive_models_fitted"] == 0
assert defender_summary["within_play_clock_conflicts"] == 0
print(f"Matched {defender_summary['matched_input_routes']} receiver tracks. Verified {defender_summary['complete_windows']} complete prethrow windows.")'''),
        code(input_check_source(supplement=True), metadata=hidden.copy()),
        code(inspect.getsource(render_extension) + "\n" + inspect.getsource(article_sections) + """
from IPython.display import Image, Markdown, display

article, limits = render_extension((WORK / "writeup.md").read_text(), defender_summary)
(WORK / "writeup_defender_extension.md").write_text(article)
print(f"Article generated with {limits['words']} words and {limits['figures']} figures.")
figure_manifest = json.loads((WORK / "outputs/figures/figure_manifest.json").read_text())
sections, closing_text = article_sections(article, figure_manifest)

def show_section(number):
    passage, filename, alt, caption = sections[number - 1]
    if passage:
        display(Markdown(passage))
    display(Image(filename=str(WORK / filename), alt=alt))
    display(Markdown(caption))
""", metadata=hidden.copy()),
        md("""<a id="study-results"></a>

## Study results

The figures and captions below come from this run. The full article is also saved as `writeup_defender_extension.md`."""),
    ])
    article_metadata = {"tags": ["hide-input", "study-article"], "jupyter": {"source_hidden": True}}
    for number in range(1, 9):
        notebook.cells.append(code(f"show_section({number})", metadata=article_metadata))
    notebook.cells.extend([
        code("display(Markdown(closing_text))", metadata=article_metadata),
        md("""### Sources, access and interpretation

Data: National Football League, [NFL Big Data Bowl 2027](https://www.kaggle.com/competitions/nfl-big-data-bowl-2027/data), and [NFL Big Data Bowl 2026 – Analytics](https://www.kaggle.com/competitions/nfl-big-data-bowl-2026-analytics/data). The older competition lists CC BY-NC 4.0 and includes competition-specific access and redistribution terms. Obtain source data through the official competition workflow and retain the supplied creator/license notices. This notebook transforms the tracking into derived measurements; it does not relicense the source data.

The inspected older archive supplies 2023 tracking. Supplementary 2024 metadata does not establish 2024 trajectories. Coverage defenders are selectively observed; the nearest observed defender is not necessarily the assigned defender or the nearest member of a complete defense. Receiver geometry can characterize a turn without identifying a foot plant.

AI_TEAM assisted with code, measurement, writing and review. Optional portrait links for the private viewer use [nflverse player metadata](https://nflreadr.nflverse.com/reference/load_players.html). The analysis never requests portraits or uses them as model inputs. Aggregate diagnostics, including timing splits and model comparisons, are saved in `outputs/diagnostics/aggregate_evidence.json`.

Private raw-frame caches and row-level exports are generated temporarily for verification. The final cell removes these and the coordinate-bearing HTML from this notebook's own output folder. Original official input files are never modified. For authorized local inspection only, set `WRSTUDY_KEEP_PRIVATE_ARTIFACTS=1`; do not publish that private output folder. Before manual publication, check the actual Kaggle attachment/output access behavior and keep raw data under their source terms."""),
        md("""### Prepare saved outputs

Keep the writeups, eight figures, readable code, source hashes and aggregate audit summaries. Remove the generated raw-coordinate caches and row-level data exports from the notebook output folder. An ownership marker prevents this cell from cleaning an unrelated project directory."""),
        code(inspect.getsource(prepare_public_outputs) + '''
publication_record = prepare_public_outputs(WORK, keep_private=os.environ.get("WRSTUDY_KEEP_PRIVATE_ARTIFACTS") == "1")
''', metadata={"tags": ["publication-cleanup"]}),
    ])
    notebook.metadata = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.12"},
        "kaggle": {"accelerator": "none", "isInternetEnabled": False, "language": "python"},
    }
    destination = ROOT / "notebooks/wr_defender_validation.ipynb"
    destination.parent.mkdir(parents=True, exist_ok=True)
    for index, cell in enumerate(notebook.cells):
        if cell.cell_type == "code":
            body = cell.source.split("\n", 1)[1] if cell.source.startswith("%%writefile ") else cell.source
            compile(body, f"companion-cell-{index}", "exec")
    nbf.write(notebook, destination)
    primary_path = ROOT / "writeup.md"
    summary_path = ROOT / "outputs/external_audit/out_defender_windows/summary.json"
    if primary_path.exists() and summary_path.exists():
        sys.path.insert(0, str(ROOT / "src"))
        candidate, limits = render_extension(primary_path.read_text(), json.loads(summary_path.read_text()))
        (ROOT / "writeup_defender_extension.md").write_text(candidate)
        print(f"Candidate writeup: {limits['words']} words, {limits['figures']} figures")
    print(f"Created {destination.relative_to(ROOT)} with {len(notebook.cells)} cells")
    return destination


if __name__ == "__main__":
    build()
