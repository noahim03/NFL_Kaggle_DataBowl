"""Download documented public context releases and audit joins; no modeling.

FTN participation and charting: CC BY-SA 4.0, FTN Data via nflverse.
Other releases retain their source owners' terms; see the saved manifest.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import urllib.request

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import spearmanr


RELEASES = {
    "pbp_participation": ("pbp_participation", "load_participation", "CC BY-SA 4.0", "FTN Data via nflverse"),
    "ftn_charting": ("ftn_charting", "load_ftn_charting", "CC BY-SA 4.0", "FTN Data via nflverse"),
    "pbp": ("play_by_play", "load_pbp", "Source owners' terms; dataset-specific license not verified", "nflverse / nflfastR and underlying data owners"),
}
TARGET_CHARTING_FIELDS = ["read_thrown", "is_catchable_ball", "is_contested_ball", "is_drop"]


def public_downloads(root: Path, refresh: bool = False) -> list[dict]:
    folder = root / "data/external/nflverse"
    folder.mkdir(parents=True, exist_ok=True)
    saved = folder / "manifest.json"
    previous = {r["file"]: r for r in json.loads(saved.read_text())} if saved.exists() else {}
    specs = [(tag, f"{prefix}_{year}.parquet", loader, license_, attribution)
             for tag, (prefix, loader, license_, attribution) in RELEASES.items()
             for year in (2023, 2024, 2025)]
    specs.append(("players", "players.parquet", "load_players",
                  "Source owners' terms; dataset-specific license not verified", "nflverse and underlying data owners"))
    records = []
    for tag, name, loader, license_, attribution in specs:
        path = folder / name
        relative = str(path.relative_to(root))
        url = f"https://github.com/nflverse/nflverse-data/releases/download/{tag}/{name}"
        if not path.exists() or refresh:
            request = urllib.request.Request(url, headers={"User-Agent": "wrstudy-public-data-audit"})
            temporary = path.with_suffix(".download")
            try:
                with urllib.request.urlopen(request, timeout=60) as response, temporary.open("wb") as target:
                    shutil.copyfileobj(response, target)
                pq.read_schema(temporary)  # reject HTML/error pages before replacing a good file
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)
            timestamp = datetime.now(timezone.utc).isoformat()
        else:
            timestamp = previous.get(relative, {}).get("retrieved_at", "Unknown; pre-existing local file")
        metadata = pq.read_metadata(path)
        records.append({"file": relative, "url": url, "retrieved_at": timestamp,
                        "bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                        "rows": metadata.num_rows, "columns": pq.read_schema(path).names,
                        "access": "Public release URL; downloaded without credentials or payment",
                        "license": license_, "attribution": attribution,
                        "documentation": f"https://nflreadr.nflverse.com/reference/{loader}.html",
                        "terms_note": "Package MIT license is not a license for underlying data. Public accessibility alone does not establish unrestricted redistribution."})
        saved.write_text(json.dumps(records, indent=2) + "\n")
        print(f"Available: {name} ({metadata.num_rows:,} rows)", flush=True)
    return records


def require_unique(frame: pd.DataFrame, keys: list[str], label: str) -> None:
    if frame[keys].isna().any().any() or frame.duplicated(keys).any():
        raise ValueError(f"{label}: null or duplicated join keys {keys}")


def defender_tracking_status(root: Path) -> dict:
    """Use a hash-verified archive audit rather than a hardcoded access blocker."""
    audit_file = root / "outputs/external_audit/bdb2026/summary.json"
    archive = root / "data/external/bdb2026/nfl-big-data-bowl-2026-analytics.zip"
    if audit_file.exists() and archive.exists():
        summary = json.loads(audit_file.read_text())
        with archive.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        if summary.get("archive_sha256") == digest:
            status = {"external_defender_tracks_acquired": True,
                    "paired_receiver_defender_windows": summary.get("paired_receiver_defender_windows"),
                    "tracking_blocker": None,
                    "external_tracking_audit": str(audit_file.relative_to(root)),
                    "tracking_next_gate": summary.get("next_gate")}
            window_file = root / "outputs/external_audit/hitch_windows/summary.json"
            if window_file.exists():
                windows = json.loads(window_file.read_text())
                hashes = windows.get("input_hashes", {})
                current = bool(hashes) and windows.get("upstream_archive_sha256") == digest
                for relative, expected in hashes.items():
                    path = (root / relative).resolve()
                    current = current and path.is_relative_to(root.resolve()) and path.is_file()
                    if current:
                        current = hashlib.sha256(path.read_bytes()).hexdigest() == expected
                if current:
                    status.update(paired_receiver_defender_windows=windows["complete_windows"],
                                  paired_window_definition=windows["algorithm"],
                                  paired_window_players=windows["complete_window_players"],
                                  paired_window_audit=str(window_file.relative_to(root)),
                                  tracking_next_gate="HITCH coverage/measurement is insufficient for the proposed player model; assess the separate OUT validation supplement.")
            return status
    return {"external_defender_tracks_acquired": False,
            "paired_receiver_defender_windows": None,
            "tracking_blocker": "No current hash-verified official 2026 archive audit; provide the archive and run scripts/audit_bdb2026.py."}


def map_players(cohort: pd.DataFrame, external: pd.DataFrame) -> pd.DataFrame:
    external = external.copy()
    external["nfl_id"] = pd.to_numeric(external.nfl_id, errors="coerce").astype("Int64")
    external = external.dropna(subset=["nfl_id"])
    require_unique(external, ["nfl_id"], "external player IDs")
    fields = ["nfl_id", "gsis_id", "display_name", "birth_date", "draft_year"]
    mapped = cohort[["nfl_id", "display_name", "birth_date", "draft_year"]].merge(
        external[fields], on="nfl_id", how="left", validate="one_to_one", suffixes=("", "_external"))
    mapped["id_match"] = mapped.gsis_id.notna()
    mapped["birth_date_disagreement"] = (mapped.id_match & mapped.birth_date_external.notna()
        & pd.to_datetime(mapped.birth_date).ne(pd.to_datetime(mapped.birth_date_external)))
    mapped["draft_year_disagreement"] = (mapped.id_match & mapped.draft_year_external.notna()
        & mapped.draft_year.ne(mapped.draft_year_external))
    # Stable numeric ID remains the join. Disagreements are exported, not silently
    # resolved by name-only matching or by overwriting the competition record.
    return mapped


def normalize_key(frame: pd.DataFrame, column: str) -> pd.DataFrame:
    frame = frame.copy()
    frame[column] = pd.to_numeric(frame[column], errors="raise").astype("Int64")
    return frame


def mask_receiver_fields(frame: pd.DataFrame) -> pd.DataFrame:
    """Target charting never becomes an observation for another route runner."""
    frame = frame.copy()
    frame["target_id_agrees"] = frame.target & frame.gsis_id.notna() & frame.gsis_id.eq(frame.pbp_receiver_player_id)
    frame["target_only_charting_eligible"] = frame.target_id_agrees & frame.charting_matched
    for field in TARGET_CHARTING_FIELDS:
        frame["charting_" + field] = frame["charting_" + field].convert_dtypes()
        frame.loc[~frame.target_only_charting_eligible, "charting_" + field] = pd.NA
    frame["participation_route"] = frame.participation_route.convert_dtypes()
    frame.loc[~frame.target_id_agrees, "participation_route"] = pd.NA
    return frame


def audit_local_tracking(root: Path) -> dict:
    """Scan the supplied game files for exact eligible HITCH trajectory keys."""
    out = root / "outputs/external_audit"
    routes = pd.read_csv(out / "hitch_context_join_audit.csv")
    keys = ["game_id", "play_id", "nfl_id"]
    selected = pd.MultiIndex.from_frame(routes[keys])
    columns = keys + ["time", "x", "y", "s", "event"]
    kept = []
    for year in (2023, 2024, 2025):
        for chunk in pd.read_csv(root / f"nfl-big-data-bowl-2027/game_tracking_{year}.csv", usecols=columns, chunksize=250000):
            match = pd.MultiIndex.from_frame(chunk[keys]).isin(selected)
            if match.any():
                kept.append(chunk.loc[match])
        print(f"Scanned local HITCH tracking for {year}", flush=True)
    frames = pd.concat(kept, ignore_index=True)
    timestamps = pd.to_datetime(frames.time, format="ISO8601", utc=True, errors="coerce")
    frames["_timestamp"] = timestamps
    rows = []
    for key, group in frames.groupby(keys, sort=True):
        group = group.sort_values("_timestamp")
        delta = group._timestamp.diff().dt.total_seconds().iloc[1:]
        rows.append({**dict(zip(keys, map(int, key))), "frames": len(group),
                     "valid_times": bool(group._timestamp.notna().all()),
                     "duplicate_timestamps": int(group._timestamp.duplicated().sum()),
                     "continuous_10hz": bool(np.allclose(delta, .1, atol=.006)),
                     "finite_kinematics": bool(np.isfinite(group[["x", "y", "s"]].to_numpy()).all()),
                     "snap_events": int(group.event.eq("ball_snap").sum()),
                     "throw_events": int(group.event.eq("pass_forward").sum())})
    audited = routes[keys + ["season", "draft_year", "target"]].merge(pd.DataFrame(rows), on=keys, how="left", validate="one_to_one")
    audited.to_csv(out / "local_hitch_tracking_audit.csv", index=False)
    summary = {"eligible_route_rows": len(routes), "routes_with_tracking": int(audited.frames.notna().sum()),
               "players_with_tracking": int(audited.loc[audited.frames.notna(), "nfl_id"].nunique()),
               "continuous_tracks": int(audited.continuous_10hz.eq(True).sum()),
               "tracks_with_one_snap": int(audited.snap_events.eq(1).sum()),
               "tracks_with_one_throw": int(audited.throw_events.eq(1).sum()),
               "note": "Presence and frame audit only; no NFL braking detector, defender window or separation outcome has been validated."}
    (out / "local_tracking_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    return summary


def summarize_braking_overlap(root: Path) -> None:
    out = root / "outputs/external_audit"
    attempt_file = out / "combine_braking/attempt_audit.csv"
    if not attempt_file.exists():
        return
    attempts = pd.read_csv(attempt_file)
    routes = pd.read_csv(out / "hitch_context_join_audit.csv")
    measurable = attempts[attempts.status.eq("measurable")]
    medians = measurable.groupby(["nfl_id", "drill_name"]).braking_distance_yd.median().unstack()
    paired = medians.dropna()
    comparison = {"paired_drill_players": len(paired),
                  "descriptive_cross_drill_spearman": float(spearmanr(paired.iloc[:, 0], paired.iloc[:, 1]).statistic) if len(paired) > 2 else None,
                  "interpretation": "Different drills and approach speeds; this is not repeat reliability or an NFL association."}
    (out / "combine_braking/cross_drill_comparison.json").write_text(json.dumps(comparison, indent=2) + "\n")
    counts = []
    populations = [("any_preliminary_braking", set(measurable.nfl_id)),
                   ("curl_preliminary_braking", set(measurable.loc[measurable.drill_name.eq("CURL_ROUTE_RIGHT"), "nfl_id"]))]
    for label, players in populations:
        for year in (2023, 2024, 2025):
            sample = routes[routes.nfl_id.isin(players) & routes.season.eq(year)]
            man = sample[sample.team_coverage_man_zone.eq("MAN_COVERAGE")]
            counts.append({"combine_requirement": label, "season": year, "players": sample.nfl_id.nunique(),
                           "routes": len(sample), "man_players": man.nfl_id.nunique(), "man_routes": len(man)})
    pd.DataFrame(counts).to_csv(out / "candidate_cohort_upper_bounds.csv", index=False)


def audit_context(root: Path) -> dict:
    source = root / "data/external/nflverse"
    out = root / "outputs/external_audit"
    out.mkdir(parents=True, exist_ok=True)
    cohort = pd.read_csv(root / "data/derived/cohort.csv")
    identities = map_players(cohort, pd.read_parquet(source / "players.parquet"))
    identities.to_csv(out / "player_id_audit.csv", index=False)
    identities[~identities.id_match | identities.birth_date_disagreement | identities.draft_year_disagreement].to_csv(
        out / "player_identity_exceptions.csv", index=False)
    cohort.groupby("draft_year").size().rename("players").to_csv(out / "cohort_by_draft_year.csv")

    pbp_fields = ["old_game_id", "game_id", "play_id", "season", "season_type", "posteam", "defteam",
                  "receiver_player_id", "qb_hit", "air_yards"]
    pbp = pd.concat([pd.read_parquet(source / f"play_by_play_{y}.parquet", columns=pbp_fields)
                     for y in (2023, 2024, 2025)], ignore_index=True)
    pbp = normalize_key(normalize_key(pbp, "old_game_id"), "play_id")
    require_unique(pbp, ["old_game_id", "play_id"], "nflverse play-by-play")
    game_map = pbp[["old_game_id", "game_id"]].drop_duplicates()
    require_unique(game_map, ["game_id"], "game crosswalk")
    require_unique(game_map, ["old_game_id"], "game crosswalk")
    game_map.to_csv(out / "game_id_crosswalk.csv", index=False)
    pbp = pbp.rename(columns={"game_id": "nflverse_game_id", "old_game_id": "game_id"})

    part = pd.concat([pd.read_parquet(source / f"pbp_participation_{y}.parquet") for y in (2023, 2024, 2025)], ignore_index=True)
    part = normalize_key(normalize_key(part, "old_game_id"), "play_id").rename(columns={"old_game_id": "game_id"})
    require_unique(part, ["game_id", "play_id"], "FTN participation")
    agreement = part[["game_id", "play_id", "nflverse_game_id"]].merge(
        pbp[["game_id", "play_id", "nflverse_game_id"]], on=["game_id", "play_id"],
        how="inner", validate="one_to_one", suffixes=("_part", "_pbp"))
    assert agreement.nflverse_game_id_part.eq(agreement.nflverse_game_id_pbp).all()

    chart = pd.concat([pd.read_parquet(source / f"ftn_charting_{y}.parquet") for y in (2023, 2024, 2025)], ignore_index=True)
    chart = normalize_key(chart, "nflverse_play_id").rename(columns={"nflverse_play_id": "play_id"})
    chart = chart.merge(game_map.rename(columns={"game_id": "nflverse_game_id", "old_game_id": "game_id"}),
                        on="nflverse_game_id", how="left", validate="many_to_one")
    require_unique(chart, ["game_id", "play_id"], "FTN charting after game crosswalk")

    fields = ["game_id", "play_id", "nfl_id", "route_ran", "lined_up_position", "play_nullified_by_penalty",
              "target", "team_abbr", "team_coverage_man_zone", "cushion", "play_direction"]
    local = pd.read_csv(root / "nfl-big-data-bowl-2027/player_play.csv", usecols=fields)
    local = local[local.nfl_id.isin(cohort.nfl_id)]
    local = local.merge(pd.read_csv(root / "nfl-big-data-bowl-2027/games.csv", usecols=["game_id", "season", "season_type"]),
                        on="game_id", validate="many_to_one")
    local = local.merge(cohort[["nfl_id", "draft_year"]], on="nfl_id", validate="many_to_one")
    local = local[local.season_type.eq("REG") & local.season.ge(local.draft_year)]
    hitch = local[local.route_ran.eq("HITCH")].copy()
    stages = [{"stage": "Regular-season labeled HITCH", "rows": len(hitch), "players": hitch.nfl_id.nunique()}]
    hitch = hitch[hitch.lined_up_position.isin(["WR", "SLOT_WR"]) & hitch.play_nullified_by_penalty.eq("N")]
    require_unique(hitch, ["game_id", "play_id", "nfl_id"], "eligible HITCH routes")
    stages.append({"stage": "WR/slot, non-nullified HITCH", "rows": len(hitch), "players": hitch.nfl_id.nunique()})
    hitch = hitch.merge(identities[["nfl_id", "gsis_id", "birth_date_disagreement", "draft_year_disagreement"]],
                        on="nfl_id", how="left", validate="many_to_one")

    def attach(frame, external, columns, label):
        selected = external[["game_id", "play_id"] + columns].copy()
        selected[label + "_matched"] = True
        selected = selected.rename(columns={c: label + "_" + c for c in columns})
        merged = frame.merge(selected, on=["game_id", "play_id"], how="left", validate="many_to_one")
        merged[label + "_matched"] = merged[label + "_matched"].eq(True)
        return merged

    hitch = attach(hitch, pbp, ["nflverse_game_id", "receiver_player_id", "posteam", "qb_hit", "air_yards"], "pbp")
    hitch = attach(hitch, part, ["offense_players", "route", "defense_man_zone_type", "was_pressure", "time_to_throw"], "participation")
    chart_fields = ["is_play_action", "is_motion", "read_thrown", "is_catchable_ball", "is_contested_ball", "is_drop"]
    hitch = attach(hitch, chart, chart_fields, "charting")
    hitch["offense_membership_verified"] = [isinstance(players, str) and pd.notna(gsis) and gsis in players.split(";")
                                            for players, gsis in zip(hitch.participation_offense_players, hitch.gsis_id)]
    # Target-level charting must not be interpreted as this untargeted receiver's
    # catchability, drop or QB progression. Preserve missingness for those rows.
    target_fields = TARGET_CHARTING_FIELDS
    hitch = mask_receiver_fields(hitch)
    canonical = lambda s: s.replace({"LA": "LAR"})
    hitch["offense_team_agrees"] = canonical(hitch.team_abbr).eq(canonical(hitch.pbp_posteam))
    hitch.to_csv(out / "hitch_context_join_audit.csv", index=False)
    for source_name in ("pbp", "participation", "charting"):
        matching = hitch[hitch[source_name + "_matched"]]
        stages.append({"stage": f"Eligible HITCH with {source_name}", "rows": len(matching), "players": matching.nfl_id.nunique()})
    pd.DataFrame(stages).to_csv(out / "context_sample_funnel.csv", index=False)
    by_year = hitch.groupby(["draft_year", "season"]).agg(players=("nfl_id", "nunique"), routes=("nfl_id", "size"),
        targets=("target", "sum"), pbp_matches=("pbp_matched", "sum"), participation_matches=("participation_matched", "sum"),
        charting_matches=("charting_matched", "sum"), offense_membership_verified=("offense_membership_verified", "sum")).reset_index()
    by_year.to_csv(out / "context_coverage_by_year.csv", index=False)
    hitch.groupby("nfl_id").agg(routes=("play_id", "size"), games=("game_id", "nunique"), targets=("target", "sum")).to_csv(out / "hitch_opportunities_by_player.csv")
    availability = []
    for field in ["participation_route", "participation_defense_man_zone_type", "participation_was_pressure",
                  "participation_time_to_throw"] + ["charting_" + c for c in chart_fields]:
        applicable = (hitch.target_id_agrees if field == "participation_route" else
                      hitch.target_only_charting_eligible if field in ["charting_" + c for c in target_fields]
                      else pd.Series(True, index=hitch.index))
        values = hitch.loc[applicable, field]
        known = values.notna() & values.astype(str).str.strip().ne("")
        availability.append({"field": field, "applicable_route_rows": len(values), "nonmissing_rows": int(known.sum()),
                             "target_only": field in ["charting_" + c for c in target_fields] or field == "participation_route"})
    pd.DataFrame(availability).to_csv(out / "context_field_availability.csv", index=False)
    summary = {"study_type": "descriptive feasibility only", "predictive_models_fitted": 0,
        "cohort_players": len(cohort), "numeric_player_id_matches": int(identities.id_match.sum()),
        "birth_date_disagreements": int(identities.birth_date_disagreement.sum()),
        "draft_year_disagreements": int(identities.draft_year_disagreement.sum()), "funnel": stages,
        "target_rows": int(hitch.target.sum()), "target_rows_with_agreeing_pbp_receiver_id": int(hitch.target_id_agrees.sum()),
        "verified_offense_memberships": int(hitch.offense_membership_verified.sum()),
        "pbp_team_disagreements": int((hitch.pbp_matched & ~hitch.offense_team_agrees).sum()),
        **defender_tracking_status(root),
        "documented_tracking_year_upper_bound": {"2023": int(cohort.draft_year.le(2023).sum()), "through_2024_if_obtained": int(cohort.draft_year.le(2024).sum())},
        "notes": ["FTN route labels describe the primary receiver; they are not all-receiver route labels.",
                  "Target-level charting is missing for untargeted receivers and target identity mismatches.",
                  "Public context data contain no defender xy trajectories.",
                  "Nonmissing field counts do not establish valid information timing or causal adjustment."]}
    (out / "context_summary.json").write_text(json.dumps(summary, indent=2, default=int) + "\n")
    summarize_braking_overlap(root)
    print(json.dumps(summary, indent=2, default=int))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--download-only", action="store_true")
    parser.add_argument("--scan-local-tracking", action="store_true")
    args = parser.parse_args()
    public_downloads(args.root.resolve(), args.refresh)
    if not args.download_only:
        audit_context(args.root.resolve())
        if args.scan_local_tracking:
            audit_local_tracking(args.root.resolve())


if __name__ == "__main__":
    main()
