"""Eight reproducible figures for the WR cut study, using computed artifacts.

Examples are chosen without NFL outcome values. All plotting paths are relative
 to ``work_dir``; input data are never fetched or modified here.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator
from scipy.signal import savgol_filter
from scipy.stats import spearmanr

from .review import trace_record
from .tracking import TERMINAL_EVENTS, prepare_track

NAVY = "#183A54"
TEAL = "#007F82"
ORANGE = "#C66A16"
GRAY = "#A6B3BD"
LIGHT = "#E5EBEF"
YEARS = {2023: NAVY, 2024: TEAL, 2025: ORANGE}
MARKERS = {2023: "o", 2024: "s", 2025: "^"}
PRIMARY = "combine_exit_distance_05"
OUTCOMES = {"game_exit_distance_05": "NFL lateral progress",
            "separation_at_pass_forward": "Separation at the throw"}


def _style():
    return plt.rc_context({
        "font.family": "DejaVu Sans", "font.size": 12,
        "axes.titlesize": 15, "axes.titleweight": "bold",
        "axes.labelsize": 12, "axes.labelcolor": NAVY,
        "text.color": NAVY, "xtick.color": NAVY, "ytick.color": NAVY,
        "axes.edgecolor": GRAY, "axes.spines.top": False,
        "axes.spines.right": False, "axes.grid": False,
        "figure.facecolor": "white", "axes.facecolor": "white",
        "savefig.facecolor": "white", "svg.fonttype": "none",
    })


def _clean(ax, axis="x"):
    ax.grid(axis=axis, color=LIGHT, linewidth=0.7)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, pad=6)


def _rho(pair: pd.DataFrame) -> float:
    pair = pair.replace([np.inf, -np.inf], np.nan).dropna()
    if len(pair) < 3 or pair.nunique().min() < 2:
        return np.nan
    return float(spearmanr(pair.iloc[:, 0], pair.iloc[:, 1]).statistic)


def _missing(ax, message="Insufficient data for this comparison"):
    ax.text(0.5, 0.5, message, transform=ax.transAxes, ha="center", va="center",
            wrap=True, color=NAVY)
    ax.set_axis_off()


def _save(fig, out: Path, number: int, slug: str, title: str,
          caption: str, alt: str) -> dict:
    filename = f"fig{number:02d}_{slug}.png"
    fig.savefig(out / filename, dpi=180, bbox_inches="tight", pad_inches=0.2)
    fig.savefig(out / filename.replace(".png", ".svg"), bbox_inches="tight", pad_inches=0.2)
    plt.close(fig)
    return {"number": number, "file": f"outputs/figures/{filename}",
            "title": title, "caption": caption, "alt": alt}


def _trajectory(ax, frames, row, *, kind, subtitle):
    """Reproduce extractor smoothing and stop at its terminal boundary."""
    track, status = prepare_track(frames)
    if status != "ok":
        _missing(ax, f"Trajectory unavailable: {status}")
        return
    if kind == "game":
        snap = track.loc[track.event.eq("ball_snap"), "t"].iloc[0]
        terminals = track.loc[track.event.isin(TERMINAL_EVENTS) & track.t.gt(snap), "t"]
        if len(terminals):
            track = track[track.t.le(terminals.min() + 1e-8)].reset_index(drop=True)
        forward = np.array([1.0 if row.play_direction == "right" else -1.0, 0.0])
    points = savgol_filter(track[["x", "y"]].to_numpy(), 5, 2, axis=0, mode="interp")
    if kind == "combine":
        j = np.flatnonzero(track.s.to_numpy() >= 3)[0]
        forward = points[j + 3] - points[j]
        forward = forward / np.linalg.norm(forward)
    cut = int(row.cut_index)
    outward = np.array([row.outgoing_x, row.outgoing_y])
    local = points - points[cut]
    x, y = local @ outward, local @ forward
    start, end = max(0, cut - 20), min(len(track), cut + 16)
    ax.plot(x[start:end], y[start:end], color=GRAY, linewidth=2.5, zorder=1)
    endpoint = cut + 5
    if endpoint < len(track):
        ax.plot(x[cut:endpoint + 1], y[cut:endpoint + 1], color=ORANGE,
                linewidth=5, solid_capstyle="round", zorder=3)
        ax.scatter(x[endpoint], y[endpoint], s=100, facecolor="white",
                   edgecolor=ORANGE, linewidth=2.3, zorder=5)
    ax.scatter(0, 0, color=NAVY, s=100, zorder=5)
    ax.annotate("45° midpoint", (0, 0), xytext=(-6, -23), textcoords="offset points",
                ha="right", fontsize=11)
    if kind == "game":
        throw = np.flatnonzero(track.event.eq("pass_forward"))
        if pd.notna(row.throw_after_break) and len(throw) == 1 and start <= throw[0] < end:
            ax.scatter(x[throw[0]], y[throw[0]], color=TEAL, marker="D", s=100,
                       edgecolor="white", linewidth=0.8, zorder=6)
            ax.annotate(f"Throw ({row.throw_after_break:+.1f} s)", (x[throw[0]], y[throw[0]]),
                        xytext=(9, -4), textcoords="offset points", fontsize=11,
                        bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.0})
    distance = row.exit_distance_05 if kind == "combine" else row.game_exit_distance_05
    ax.text(0.03, 0.97, f"0.5 s lateral progress  ·  {distance:.2f} yd", transform=ax.transAxes,
            ha="left", va="top", fontsize=11,
            bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.9})
    ax.set_title(subtitle, loc="left", fontsize=13, pad=12)
    ax.set_xlabel("Lateral distance from midpoint (yd)")
    ax.set_ylabel("Downfield from midpoint (yd)")
    ax.set_aspect("equal", adjustable="box")
    _clean(ax, "both")


def _figure_movement_example(work, cohort, plays, attempts, out):
    title = "The same movement, measured in two settings"
    fig, axes = plt.subplots(1, 2, figsize=(12.0, 6.4), layout="constrained")
    fig.get_layout_engine().set(h_pad=.12, w_pad=.1)
    usable = plays.dropna(subset=["game_exit_distance_05", "throw_after_break", "separation_at_pass_forward"])
    counts = usable.groupby("nfl_id").size()
    eligible = cohort[cohort.nfl_id.isin(counts[counts >= 20].index)].dropna(subset=[PRIMARY]).copy()
    selection = "No player met the prespecified illustration criteria."
    example = None
    if len(eligible):
        eligible["median_distance"] = abs(eligible[PRIMARY] - eligible[PRIMARY].median())
        receiver = eligible.sort_values(["median_distance", "nfl_id"]).iloc[0]
        trial = attempts[attempts.nfl_id.eq(receiver.nfl_id) & attempts.qc_status.eq("ok")].copy()
        trial["median_distance"] = abs(trial.exit_distance_05 - receiver[PRIMARY])
        trial = trial.sort_values(["median_distance", "event_id"]).iloc[0]
        route = usable[usable.nfl_id.eq(receiver.nfl_id)].sort_values(["game_id", "play_id"]).iloc[0]
        combine = pd.read_parquet(work / "data/derived/combine_speedout_frames.parquet")
        nfl = pd.read_parquet(work / "data/cache/out_tracking.parquet")
        cf = combine[combine.nfl_id.eq(receiver.nfl_id) & combine.event_id.eq(trial.event_id)]
        gf = nfl[nfl.nfl_id.eq(receiver.nfl_id) & nfl.game_id.eq(route.game_id) & nfl.play_id.eq(route.play_id)]
        _trajectory(axes[0], cf, trial, kind="combine", subtitle=f"Combine · {receiver.display_name}")
        status = "targeted" if route.target else "untargeted"
        _trajectory(axes[1], gf, route, kind="game",
                    subtitle=f"NFL vs. {route.opponent} · play {int(route.play_id)} · {status}")
        # A yard must have the same length and the turn the same location on both panels.
        xmin, ymin = np.min([ax.dataLim.min for ax in axes], axis=0)
        xmax, ymax = np.max([ax.dataLim.max for ax in axes], axis=0)
        pad = max(1.0, .12 * max(xmax - xmin, ymax - ymin))
        for ax in axes:
            ax.set_xlim(xmin - pad, xmax + pad)
            ax.set_ylim(ymin - pad, ymax + 1.4 * pad)
        selection = (f"Illustration: {receiver.display_name}, chosen nearest the median Combine metric among receivers "
                     "with at least 20 routes with both outcomes. The panels show his closest-to-median Combine attempt and first such NFL route.")
        example = {"name": receiver.display_name, "opponent": route.opponent,
                   "play_id": int(route.play_id), "game_id": int(route.game_id),
                   "targeted": bool(route.target), "throw_after_break": float(route.throw_after_break),
                   "game_exit_distance_05": float(route.game_exit_distance_05),
                   "separation_at_pass_forward": (float(route.separation_at_pass_forward)
                                                  if pd.notna(route.separation_at_pass_forward) else None)}
    else:
        for ax in axes:
            _missing(ax)
    handles = [Line2D([0], [0], color=ORANGE, linewidth=4, label="First 0.5 s after midpoint"),
               Line2D([0], [0], marker="o", color="none", markeredgecolor=ORANGE,
                      markerfacecolor="white", markersize=8, label="Window endpoint"),
               Line2D([0], [0], marker="D", color="none", markerfacecolor=TEAL,
                      markersize=8, label="NFL throw")]
    fig.legend(handles=handles, loc="outside lower center", ncol=3, frameon=False, fontsize=11)
    fig.suptitle(title, fontsize=18, weight="bold")
    caption = (selection + " Coordinates are rotated/reflected and centered on the detected 45° turn midpoint. "
               "The reference axis is the initial movement stem in the Combine and the offense's downfield direction in NFL tracking. "
               "Orange marks the measured window; gray is context. NFL smoothing and plotted observations stop at the first arrival/contact/terminal event. "
               "Outward progress is perpendicular displacement, not total path length or a foot-plant measurement.")
    item = _save(fig, out, 8, "movement_example", title, caption,
                 "Paired Combine and NFL trajectories with the turn midpoint, first half-second, and NFL throw marked. " + selection +
                 (f" This {status} route had a release lag of {route.throw_after_break:+.1f} s." if example else ""))
    if example is not None:
        item["example"] = example
    return item


def _figure_two(work, cohort, out):
    title = "Which receivers and routes enter the comparison?"
    raw = pd.read_csv(work / "data/derived/sample_funnel.csv")
    stages = ["OUT route labels", "WR/slot, valid play", "Matching raw tracking",
              "Valid Combine and NFL cuts", "0.5 s NFL movement outcome", "Separation and throw timing"]
    labels = ["Combine WR cohort", "NFL OUT labels", "WR / slot; valid play", "Raw tracking available",
              "Usable Combine + NFL cuts", "Movement outcome", "Separation + throw timing"]
    selected = raw.set_index("stage").reindex(stages)
    players = np.r_[len(cohort), selected.players.to_numpy()]
    routes = np.r_[np.nan, selected.plays.to_numpy()]
    fig, axes = plt.subplots(1, 2, figsize=(12.4, 6.4), sharey=True, layout="constrained")
    y = np.arange(len(labels))
    colors = [NAVY] * 5 + [TEAL, ORANGE]
    for ax, values, name in zip(axes, [players, routes], ["Players", "Routes"]):
        ax.barh(y, values, color=colors, height=0.62)
        limit = np.nanmax(values) * 1.25
        ax.set_xlim(0, limit)
        for i, value in enumerate(values):
            if np.isfinite(value):
                ax.text(value + limit * 0.025, i, f"{int(value):,}", va="center", fontsize=12)
            else:
                ax.text(limit * 0.025, i, "Not applicable", va="center", color="#536A7B", fontsize=11)
        ax.set_xlabel(name)
        ax.xaxis.set_major_locator(MaxNLocator(4, integer=True))
        ax.axhline(4.5, color=GRAY, linewidth=0.8, linestyle=(0, (3, 3)))
        _clean(ax)
    axes[0].set_yticks(y, labels)
    axes[0].invert_yaxis()
    fig.suptitle(title, fontsize=18, weight="bold")
    fig.supxlabel("The last two rows each start from the usable cuts above the line.", fontsize=11)
    caption = ("Eligibility is counted from supplied files after limiting the Combine and NFL roster positions to WR. "
               "The bottom two rows branch from the usable-cut sample. Players contribute unequal route counts; model training and evaluation weight each player equally.")
    return _save(fig, out, 2, "sample_funnel", title, caption,
                 "; ".join(f"{label}: {int(p)} players" + (f", {int(r)} routes" if np.isfinite(r) else "")
                           for label, p, r in zip(labels, players, routes)))


def _figure_three(cohort, out):
    title = "What does the sensor measure beyond straight-line speed?"
    fig, axes = plt.subplots(1, 2, figsize=(12.0, 5.3), sharey=True, layout="constrained")
    notes = []
    for ax, column, xlabel in zip(axes, ["forty", "combine_entry_speed"],
                                  ["40-yard dash time (s)", "Speed entering the turn (yd/s)"]):
        sample = cohort.dropna(subset=[column, PRIMARY])
        for year, color in YEARS.items():
            part = sample[sample.draft_year.eq(year)]
            ax.scatter(part[column], part[PRIMARY], color=color, marker=MARKERS[year], s=48, alpha=0.84,
                       edgecolor="white", linewidth=0.4, label=str(year))
        rho = _rho(sample[[column, PRIMARY]])
        text = f"n = {len(sample)} players\nSpearman ρ = {rho:+.2f}" if np.isfinite(rho) else f"n = {len(sample)}; correlation unavailable"
        ax.text(0.04, 0.97, text, transform=ax.transAxes, va="top", fontsize=11,
                bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.9})
        ax.set_xlabel(xlabel)
        ax.margins(x=0.1, y=0.22)
        _clean(ax, "both")
        notes.append(f"{xlabel}: n={len(sample)}, Spearman rho={rho:.3f}")
    axes[0].set_ylabel("Combine outward progress in 0.5 s (yd)")
    handles, labels = axes[1].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncol=3, frameon=False, fontsize=11)
    fig.suptitle(title, fontsize=17, weight="bold")
    caption = ("One point per Combine WR; attempts are summarized by the player median. Correlations are descriptive, using complete pairs without filling missing test times. "
               "Entry speed can mechanically influence outward displacement, so the stronger predictive baseline also includes Combine entry speed and turn angle. " + "; ".join(notes) + ".")
    return _save(fig, out, 3, "traditional_and_geometry", title, caption,
                 "Two player-level scatterplots compare half-second outward progress with 40 time and entry speed; draft years have different colors. " + "; ".join(notes))


def _figure_four(work, out):
    """Partition every timed route once. Never move +0.5 s ties into 'before'."""
    timing = json.loads((work / "outputs/validation/validation_summary.json").read_text())["release_timing"]
    title = "When did the quarterback release the ball?"
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 5.3), layout="constrained", sharey=True)
    bins = [("before_midpoint", "Before the turn\n< 0 s"),
            ("during_window", "During the window\n0 to under +0.5 s"),
            ("at_endpoint", "At the endpoint\nexactly +0.5 s"),
            ("after_endpoint", "After the window\n> +0.5 s")]
    notes = []
    for ax, key, label in zip(axes, ["targeted", "untargeted"], ["Targeted", "Untargeted"]):
        group = timing[key]
        n = group["routes"]
        counts = np.array([group[k] for k, _ in bins])
        if counts.sum() != n or counts[:2].sum() != group["before_endpoint"]:
            raise ValueError("Release groups must partition the eligible sample.")
        shares = 100 * counts / n
        y = np.arange(len(bins))
        ax.barh(y, shares, height=.54, color=[TEAL, TEAL, NAVY, NAVY])
        for j, (value, count) in enumerate(zip(shares, counts)):
            ax.text(value + 1.0, j, f"{value:.1f}%  ({count:,})", va="center", fontsize=11)
        ax.axhline(1.5, color="#75899A", lw=1, ls=(0, (4, 4)))
        ax.set_yticks(y, [text for _, text in bins], fontsize=11)
        ax.set_ylim(3.55, -.55)
        ax.set_xlim(0, 75)
        ax.set_xticks([0, 20, 40, 60], ["0%", "20%", "40%", "60%"])
        ax.set_xlabel("Share of routes in this group")
        ax.set_title(f"{label} · {n:,} routes\n{group['share_before_endpoint']:.1%} released before +0.5 s",
                     fontsize=13, loc="left", pad=12)
        _clean(ax)
        notes.append(f"{label}, {n:,} routes. {group['before_endpoint']:,} releases before the endpoint "
                     f"({group['share_before_endpoint']:.1%}). Counts from top to bottom are "
                     + ", ".join(str(k) for k in counts) + ".")
    fig.suptitle(title, fontsize=18, weight="bold")
    fig.supxlabel("The first two rows count releases before the full half-second could elapse.", fontsize=11)
    caption = ("Release time relative to the receiver's detected turn on routes with timed separation. "
               "The four rows are before the turn, during the half-second, exactly at its end, and later. "
               "A play can include several receivers. Target status is an observed label. " + " ".join(notes))
    return _save(fig, out, 4, "throw_timing", title, caption, caption)


def _read_improvements(work):
    path = work / "outputs/models/model_improvements.csv"
    columns = ["outcome", "subset", "baseline", "augmented", "players", "routes", "rmse_improvement", "ci_low", "ci_high"]
    return pd.read_csv(path) if path.exists() else pd.DataFrame(columns=columns)


def _interval(ax, row, y, color):
    estimate, low, high = [float(row[c]) for c in ["rmse_improvement", "ci_low", "ci_high"]]
    ax.plot([low, high], [y, y], color=color, linewidth=2.2, solid_capstyle="round")
    ax.plot([low, low], [y - 0.07, y + 0.07], color=color, linewidth=1.5)
    ax.plot([high, high], [y - 0.07, y + 0.07], color=color, linewidth=1.5)
    ax.scatter(estimate, y, color=color, s=70, edgecolor="white", linewidth=0.6, zorder=3)


def _figure_five(work, out):
    title = "How much error did the full model save?"
    improvements = _read_improvements(work)
    fig, axes = plt.subplots(1, 2, figsize=(12.6, 5.5), layout="constrained", sharey=True)
    descriptions = []
    comparisons = [("context", "Game context alone", "#8B541D"),
                   ("traditional", "Context + traditional\ntests, size and draft", NAVY),
                   ("geometry", "All of the above +\nentry speed and angle", TEAL)]
    for ax, (outcome, label) in zip(axes, OUTCOMES.items()):
        rows = improvements[improvements.outcome.eq(outcome) & improvements.subset.eq("all")
                            & improvements.augmented.eq("sensor")].set_index("baseline")
        if set(rows.index) != {c[0] for c in comparisons} or not rows.index.is_unique:
            raise ValueError(f"Missing or duplicated model comparison for {label}")
        for i, (baseline, _, color) in enumerate(comparisons):
            row = rows.loc[baseline]
            _interval(ax, row, i, color)
            precision = 5 if abs(row.rmse_improvement) < .00005 else 4
            ax.text(row.rmse_improvement, i - .20, f"{row.rmse_improvement:+.{precision}f}",
                    ha="center", fontsize=11, color=color, weight="bold")
            descriptions.append(f"{label} versus {baseline}, improvement {row.rmse_improvement:+.4f} yd, "
                                f"95% interval [{row.ci_low:+.4f}, {row.ci_high:+.4f}]")
        ax.axvline(0, color="#718797", linestyle=(0, (3, 3)), linewidth=1.3, zorder=0)
        ax.set_yticks(range(3), [label for _, label, _ in comparisons])
        ax.set_ylim(2.52, -.58)
        ax.set_title(f"{label}\n{int(rows.iloc[0].players)} receivers · {int(rows.iloc[0].routes):,} routes",
                     loc="left", fontsize=13, pad=10)
        ax.set_xlabel("RMSE reduction (yd)")
        ax.margins(x=.20)
        ax.xaxis.set_major_locator(MaxNLocator(5))
        _clean(ax)
    fig.suptitle(title, fontsize=18, weight="bold")
    fig.supxlabel("Left of zero favors the baseline. Right favors the full model. Lines show 95% player-bootstrap intervals.",
                  fontsize=11)
    caption = ("Error for the indicated baseline minus error for the full model. The two axes use different scales. "
               "The final row isolates progress and its timing interaction for separation. "
               "Intervals condition on fitted folds. " + ". ".join(descriptions) + ".")
    return _save(fig, out, 5, "heldout_value", title, caption, caption)


def _figure_seven(work, cohort, attempts, out):
    title = "How stable is the movement measurement?"
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 5.5), layout="constrained")
    columns = [("combine_exit_distance_05_early", "Midpoint 0.1 s earlier"),
               ("combine_exit_distance_05_late", "Midpoint 0.1 s later"),
               ("combine_exit_distance_03", "0.3 s window"),
               ("combine_exit_distance_07", "0.7 s window")]
    notes = []
    for i, (column, label) in enumerate(columns):
        pair = cohort[[PRIMARY, column]].dropna()
        rho = _rho(pair)
        axes[0].barh(i, rho, color=[NAVY, NAVY, TEAL, TEAL][i], height=0.58)
        axes[0].text(rho - 0.02, i, f"ρ={rho:.3f}; n={len(pair)}", va="center", ha="right", color="white", fontsize=11)
        notes.append(f"{label}: rho={rho:.3f}, n={len(pair)}")
    axes[0].set_yticks(range(4), [v for _, v in columns])
    axes[0].set_ylim(3.6, -0.6)
    axes[0].set_xlim(0, 1.02)
    axes[0].set_xlabel("Rank correlation with primary 0.5 s metric")
    axes[0].set_title("Sensitivity of player rankings", loc="left", fontsize=13)
    _clean(axes[0])
    pair = pd.read_csv(work / "outputs/validation/repeat_attempt_pairs.csv").set_index("nfl_id")[
        ["first_progress_yd", "second_progress_yd"]]
    pair.columns = [1, 2]
    if len(pair) >= 3:
        rho, mae = _rho(pair), (pair[1] - pair[2]).abs().mean()
        lower, upper = pair.min().min() - 0.1, pair.max().max() + 0.1
        axes[1].plot([lower, upper], [lower, upper], color=GRAY, linestyle=(0, (3, 3)), label="Equal attempts")
        years = cohort.set_index("nfl_id").draft_year.reindex(pair.index)
        for year, color in YEARS.items():
            part = pair.loc[years.eq(year)]
            axes[1].scatter(part[1], part[2], color=color, marker=MARKERS[year], s=64,
                            alpha=0.9, edgecolor="white", linewidth=0.5, label=str(year))
        axes[1].set_xlim(lower, upper)
        axes[1].set_ylim(lower, upper)
        axes[1].text(0.04, 0.97, f"{len(pair)} receivers\nρ = {rho:.2f}\nMean gap {mae:.2f} yd",
                     transform=axes[1].transAxes, va="top", fontsize=11)
        notes.append(f"Repeated attempts: n={len(pair)}, rho={rho:.3f}, mean absolute difference={mae:.3f} yd")
        axes[1].set_aspect("equal", adjustable="box")
        handles, labels = axes[1].get_legend_handles_labels()
        fig.legend(handles, labels, loc="outside lower center", ncol=4, frameon=False, fontsize=11)
    else:
        _missing(axes[1], "Too few repeated attempts to estimate agreement")
    axes[1].set_xlabel("First attempt: outward progress (yd)")
    axes[1].set_ylabel("Second attempt: outward progress (yd)")
    axes[1].set_title("Same-session repeat agreement", loc="left", fontsize=13)
    _clean(axes[1], "both")
    fig.suptitle(title, fontsize=18, weight="bold")
    caption = ("Left: player-median metric rankings under fixed alternative windows and ±0.1 s midpoint shifts; correlations are descriptive. "
               "Right: the first two chronological Combine attempts among repeat participants, with the identity line. "
               "All repeats are from the same calendar day. Their signed differences vary by class and can reflect turn geometry, execution or protocol; they are not isolated sensor noise. "
               "Repeat participants are a small selected subset. Rank stability is not proof of construct validity or NFL predictive value. " + "; ".join(notes) + ".")
    return _save(fig, out, 7, "measurement_stability", title, caption,
                 "Window and midpoint sensitivity correlations beside repeated-attempt measurements. " + "; ".join(notes))


def _figure_robustness(work, out):
    title = "Does the result survive different evaluation choices?"
    fig, axes = plt.subplots(2, 2, figsize=(12.2, 8.4), layout="constrained")
    splits = pd.read_csv(work / "outputs/robustness/partition_gains.csv")
    cv = pd.read_csv(work / "outputs/robustness/rookie_cv_comparisons.csv")
    held = pd.read_csv(work / "outputs/robustness/rookie_holdout_comparisons.csv")
    for col, (outcome, label) in enumerate(OUTCOMES.items()):
        values = splits[splits.outcome.eq(outcome) & splits.baseline.eq("traditional") & splits.augmented.eq("sensor")]
        ax = axes[0, col]
        ax.axhline(0, color=GRAY, linestyle="--")
        ax.plot(np.arange(1, len(values)+1), values.rmse_improvement, "o", color=TEAL)
        ax.set_xticks([1, 5, 10])
        ax.set_xlabel("Fold assignment (same receivers refitted)")
        ax.set_ylabel("RMSE reduction (yd)")
        ax.set_title(label + " · route outcomes", loc="left", fontsize=12)
        _clean(ax, "y")
        ax = axes[1, col]
        ax.axvline(0, color=GRAY, linestyle="--")
        labels = []
        for y, data, color in [(0, cv, NAVY), (1, held, ORANGE)]:
            row = data[data.outcome.eq(outcome) & data.baseline.eq("traditional") & data.augmented.eq("sensor")].iloc[0]
            split_name = "Player CV" if y == 0 else "2025 holdout"
            labels.append(f"{split_name}\n{int(row.players)} rookies")
            ax.errorbar(row.rmse_improvement, y, xerr=[[row.rmse_improvement-row.ci_low], [row.ci_high-row.rmse_improvement]], fmt="o", color=color, capsize=5, linewidth=2)
        ax.set_yticks([0, 1], labels)
        ax.set_ylim(1.65, -.65)
        ax.set_xlabel("RMSE reduction (yd) · positive is better")
        ax.set_title(label + " · rookie player means", loc="left", fontsize=12)
        _clean(ax)
    fig.suptitle(title, fontsize=17, weight="bold")
    caption = ("Top: traditional-to-sensor gains across ten fixed player-fold assignments, refitting and tuning each time; this range is not a confidence interval. "
               "Bottom: a separate post-draft forecast uses only Combine/draft inputs to estimate rookie player means among receivers with at least five eligible routes. "
               "Its target differs from the primary route outcome. Whiskers are conditional paired player-bootstrap 95% intervals. The exploratory movement gain in player CV does not recur in the 2025 holdout. All extensions follow the initial primary result.")
    return _save(fig, out, 6, "robustness", title, caption, caption)


def _figure_scouting_review(work, cohort, attempts, out):
    summary = json.loads((work / "outputs/review/review_summary.json").read_text())
    player_id = summary["default_player_id"]
    name = cohort.set_index("nfl_id").loc[player_id, "display_name"]
    trials = attempts[attempts.nfl_id.eq(player_id) & attempts.qc_status.eq("ok")].dropna(
        subset=["exit_distance_05"]).copy()
    trials["order"] = pd.to_datetime(trials.break_timestamp, format="ISO8601", utc=True)
    trials = trials.sort_values(["order", "event_id"]).head(2)
    title = f"{name}’s Combine speed-outs"
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 6.3), sharex=True, sharey=True, layout="constrained")
    if len(trials) < 2:
        for ax in axes:
            _missing(ax, "Two complete attempts are needed for this comparison.")
        return _save(fig, out, 1, "scouting_review", title,
                     "Fewer than two complete attempts are available for the selected receiver.",
                     "No pair of complete attempts is available.")

    frames = pd.read_parquet(work / "data/derived/combine_speedout_frames.parquet",
                             filters=[("nfl_id", "=", player_id)])
    paths = []
    for row in trials.itertuples(index=False):
        trace = trace_record(frames[frames.event_id.eq(row.event_id)], row._asdict(), "combine")
        points = np.asarray(trace["points"])
        anchor = np.flatnonzero(points[:, 0] == 0).item()
        path = points[anchor - 5:anchor + 6, 1:3]
        if len(path) != 11 or not np.isclose(path[-1, 0], row.exit_distance_05, rtol=0, atol=1e-6):
            raise ValueError(f"Displayed window disagrees with measured progress for {row.event_id}")
        paths.append(path)

    all_points = np.concatenate(paths)
    xmin, ymin = all_points.min(axis=0)
    xmax, ymax = all_points.max(axis=0)
    bracket_y = ymax + 0.65
    details = []
    for number, (ax, row, path) in enumerate(zip(axes, trials.itertuples(index=False), paths), 1):
        x, y = path.T
        ax.plot(x[:6], y[:6], "--o", color="#60788A", linewidth=2.0, markersize=4)
        ax.plot(x[5:], y[5:], "-o", color=TEAL, linewidth=3.0, markersize=4)
        ax.scatter(x[[0, 10]], y[[0, 10]], s=68, marker="o", facecolor="white",
                   edgecolor=[NAVY, TEAL], linewidth=2, zorder=4)
        ax.scatter(0, 0, s=70, marker="D", color=NAVY, zorder=4)
        ax.vlines([0, x[-1]], [0, y[-1]], bracket_y, color=GRAY, linestyle=":", linewidth=1)
        ax.annotate("", xy=(x[-1], bracket_y), xytext=(0, bracket_y),
                    arrowprops={"arrowstyle": "|-|", "color": NAVY, "linewidth": 1.4,
                                "shrinkA": 0, "shrinkB": 0})
        ax.text(x[-1] / 2, bracket_y + 0.12, f"{row.exit_distance_05:.2f} yd outward",
                ha="center", va="bottom", fontsize=13, weight="bold")
        ax.set_title(f"Attempt {number}\nEntry {row.entry_speed:.2f} yd/s  ·  Turn {row.turn_angle:.1f}°",
                     fontsize=13, loc="left", pad=10)
        ax.set_xlim(xmin - 0.45, xmax + 0.45)
        ax.set_ylim(ymin - 0.35, bracket_y + 0.65)
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("Outward from turn (yd)")
        _clean(ax, "both")
        details.append(f"Attempt {number} covered {row.exit_distance_05:.2f} yards outward, "
                       f"with entry speed {row.entry_speed:.2f} yd/s and turn angle {row.turn_angle:.1f}°.")
    axes[0].set_ylabel("Along incoming stem from turn (yd)")
    handles = [Line2D([], [], color="#60788A", linestyle="--", marker="o", markersize=4,
                      label="Approach (−0.5 to 0 s)"),
               Line2D([], [], color=NAVY, linestyle="none", marker="D", label="Detected turn (0 s)"),
               Line2D([], [], color=TEAL, marker="o", markersize=4, label="Exit (0 to +0.5 s)")]
    fig.legend(handles=handles, loc="outside lower center", ncol=3, frameon=False, fontsize=11)
    fig.suptitle(title, fontsize=18, weight="bold")
    caption = ("Each dot marks one 10 Hz frame on a smoothed path. The horizontal brackets measure outward "
               "displacement in the five frames after the detected turn. Both panels use the same scale. "
               "The receiver was closest to the median progress among repeat participants with at least "
               "20 complete NFL movement routes.")
    alt = f"Two side-by-side paths for {name}, aligned at the detected turn. " + " ".join(details)
    return _save(fig, out, 1, "scouting_review", title, caption, alt)


def make_figures(work_dir: Path) -> list[dict]:
    """Write exactly eight figures and return captions and accessible alt text."""
    work = Path(work_dir)
    out = work / "outputs/figures"
    out.mkdir(parents=True, exist_ok=True)
    cohort = pd.read_csv(work / "data/derived/cohort.csv")
    attempts = pd.read_csv(work / "data/derived/combine_attempts.csv")
    plays = pd.read_parquet(work / "data/derived/analysis_plays.parquet")
    with _style():
        figures = [
            _figure_scouting_review(work, cohort, attempts, out),
            _figure_two(work, cohort, out),
            _figure_three(cohort, out),
            _figure_four(work, out),
            _figure_five(work, out),
            _figure_robustness(work, out),
            _figure_seven(work, cohort, attempts, out),
            _figure_movement_example(work, cohort, plays, attempts, out),
        ]
    for old_stem in ["fig06_timing_value", "fig08_scouting_review", "fig01_movement_example"]:
        for suffix in [".png", ".svg"]:
            (out / (old_stem + suffix)).unlink(missing_ok=True)
    (out / "figure_manifest.json").write_text(json.dumps(figures, indent=2) + "\n")
    return figures
