"""Bundle the 2027-only WR study into a standalone, publication-safe notebook."""
from __future__ import annotations

import inspect
from pathlib import Path

import nbformat as nbf

if __package__:
    from .build_defender_notebook import article_sections, input_check_source, prepare_public_outputs
else:
    from build_defender_notebook import article_sections, input_check_source, prepare_public_outputs


ROOT = Path(__file__).resolve().parents[1]

BOOTSTRAP = r'''from pathlib import Path
import json
import os
import sys

WORK = Path(os.environ.get("WRSTUDY_WORK_DIR") or "wr-study-output").resolve()
MARKER = WORK / ".wr_defender_notebook_output.json"
OWNER = {"owner": "wr-defender-notebook-v1", "workflow": "2027-only"}
if WORK.exists() and any(WORK.iterdir()):
    if not MARKER.is_file() or json.loads(MARKER.read_text()) != OWNER:
        raise ValueError("Use a new, empty output folder. This folder is not owned by the 2027-only notebook.")
    if any(path.is_symlink() for path in WORK.rglob("*")):
        raise ValueError("Choose an output folder without symbolic links.")
WORK.mkdir(parents=True, exist_ok=True)
MARKER.write_text(json.dumps(OWNER) + "\n")
SOURCE = WORK / "_source"
(SOURCE / "wrstudy").mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(SOURCE))
print("Output folder ready. Using the 2027 competition files and seed 2027.")
'''


def build() -> Path:
    md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
    notebook = nbf.v4.new_notebook()
    notebook.cells = [
        md("""# Was the ball already out?

**NFL Big Data Bowl 2027 · WR speed-outs and regular-season OUT routes**

How much of a receiver's break can a scout fairly credit for the separation measured when the quarterback releases the ball? We align NFL throws to the turn and test whether half a second of Combine movement improves predictions for unseen receivers. [Read the study and eight figures](#study-results).

Attach **NFL Big Data Bowl 2027** and run all cells on a CPU with internet off. This edition uses the 2027 competition files alone. The last cell removes temporary tracking, player-level exports and the interactive viewer. Check that it finishes successfully before saving a public version."""),
        md("""### Reproducibility appendix

The collapsed cells contain the source code. IPython writes it into a dedicated output folder. The default folder is `wr-study-output`. For local use, set `WRSTUDY_DATA_DIR` to the directory containing all eight official CSVs, `KAGGLE_INPUT_DIR` to an alternative input mount, or `WRSTUDY_WORK_DIR` to an empty output folder. The notebook reads official files in place and performs no downloads."""),
        code(BOOTSTRAP),
    ]
    hidden = {"tags": ["hide-input"], "jupyter": {"source_hidden": True}}
    for path in sorted((ROOT / "src/wrstudy").glob("*.py")):
        notebook.cells.append(code(
            f'%%writefile "{{SOURCE}}/wrstudy/{path.name}"\n' + path.read_text(),
            metadata=hidden.copy()))
    notebook.cells.extend([
        md("""### Rebuild and evaluate

Five outer folds hold out entire receivers across seasons. Three inner player folds select the Ridge penalty. The model gives receivers equal total weight in training and evaluation. Player bootstraps condition on the fitted folds and omit refitting and shared-game uncertainty.

NFL turn geometry can extend beyond the throw, so the conditional comparisons are retrospective. The separate rookie forecast uses only Combine measurements and draft information and covers receivers with observed opportunities. Checks by throw timing, target status and turn direction are descriptive. They cannot establish why a receiver was open."""),
        code('''import wrstudy
if Path(wrstudy.__file__).resolve().parent != SOURCE / "wrstudy":
    raise RuntimeError("Restart the kernel and run all cells so the embedded source is used.")
from wrstudy.pipeline import run_study
summary = run_study(os.environ.get("WRSTUDY_DATA_DIR") or None, WORK, seed=2027, force=True)
assert summary["model_status"] == "complete"
assert summary["report"]["words"] <= 2000
assert summary["report"]["figures"] == 8
print("Rebuilt the study and all eight figures from the official 2027 files.")'''),
        code(input_check_source(), metadata=hidden.copy()),
        code(inspect.getsource(article_sections) + """
from IPython.display import Image, Markdown, display

article = (WORK / "writeup.md").read_text()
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

The article and figures below come from this run. The saved Markdown file is `writeup.md`."""),
    ])
    article_metadata = {"tags": ["hide-input", "study-article"], "jupyter": {"source_hidden": True}}
    for number in range(1, 9):
        notebook.cells.append(code(f"show_section({number})", metadata=article_metadata))
    notebook.cells.extend([
        code("display(Markdown(closing_text))", metadata=article_metadata),
        md("""### Sources and interpretation

The National Football League supplies the [NFL Big Data Bowl 2027 data](https://www.kaggle.com/competitions/nfl-big-data-bowl-2027/data) under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) and competition access and redistribution terms. This study transforms recorded positions into movement measures. The original data retain their source terms. Use the official competition input and keep row-level data private.

Player ID and draft year connect Combine records. Game, play and player IDs identify each game trajectory. The tracking covers selected players, so this analysis uses the supplied nearest-defender separation at release. That measure does not identify the coverage assignment. The optional private viewer uses portrait links matched to the [nflverse players release](https://nflreadr.nflverse.com/reference/load_players.html). Portraits play no role in the measurements or models.

AI_TEAM assisted with implementation, checks of measurement boundaries and player-level validation. The findings support a film-review question. They do not establish causation or validate a draft grade."""),
        md("""### Prepare saved outputs

The final cell keeps the article, figures, source code, input hashes and aggregate diagnostics. It removes generated tracking caches, player-level tables and coordinate-bearing HTML from this notebook's own folder. Only for authorized local inspection, set `WRSTUDY_KEEP_PRIVATE_ARTIFACTS=1` to retain these private files. Never publish a run with that setting or an incomplete cleanup."""),
        code(inspect.getsource(prepare_public_outputs) + '''
publication_record = prepare_public_outputs(WORK, keep_private=os.environ.get("WRSTUDY_KEEP_PRIVATE_ARTIFACTS") == "1")
''', metadata={"tags": ["publication-cleanup"]}),
    ])
    notebook.metadata = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.12"},
        "kaggle": {"accelerator": "none", "isInternetEnabled": False, "language": "python"},
    }
    destination = ROOT / "notebooks/wr_cut_translation.ipynb"
    destination.parent.mkdir(parents=True, exist_ok=True)
    for index, cell in enumerate(notebook.cells):
        if cell.cell_type == "code":
            body = cell.source.split("\n", 1)[1] if cell.source.startswith("%%writefile ") else cell.source
            compile(body, f"primary-cell-{index}", "exec")
    nbf.write(notebook, destination)
    print(f"Created {destination.relative_to(ROOT)} with {len(notebook.cells)} cells")
    return destination


if __name__ == "__main__":
    build()
