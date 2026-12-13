# External data and braking feasibility audit

Started 2026-10-26 after the existing speed-out analysis and its 2025 results were examined. This is a new exploratory investigation authorized by the author. The completed submission is preserved in dist/wr_cut_study_review_bundle_2026-10-26.zip.

## Decision

Determine whether a focused WR braking-to-NFL-separation study has adequate measurement and external tracking coverage before fitting any new predictive relationship. Supplied 2027 directions and rules govern the project; Section 2.6 allows free, public, equally accessible external data. Each source's own access and reuse terms also apply. Publication remains manual.

## Workstreams and boundaries

- Acquire the official public nflverse participation, FTN charting, play-by-play game crosswalk and player ID files for 2023–2025. Record retrieval URLs, timestamps, sizes, SHA-256, licensing/attribution and source documentation. Do not publish raw competition tracks.
- Investigate the official 2026 Big Data Bowl tracking release. Published documentation currently lists 2023 input/output files; the NFL overview's broader 2023/2024 wording is unresolved. Treat 2023 as the documented lower coverage, never infer a 2024 file. No rule acceptance or access-control bypass is authorized. Actual overlap is unknown until files are acquired.
- Join game/play IDs before player names. Verify participant identity and many-to-one mappings; report missing, duplicate or conflicting keys explicitly. Use unique exact identity evidence for cross-source player mappings; do not silently fuzzy-match names.
- Count strict WRs, Combine drill availability, regular-season HITCH rows, valid alignment/penalty rows, targeted versus untargeted opportunities, coverage by year, and source field availability. These are descriptive audit counts, not fitted results.
- Audit Combine curl/comeback traces under a fixed preliminary geometry-and-speed rule, with complete windows, competing turns, sparse repeats and +/-one-frame sensitivity recorded. Do not tune against NFL outcomes.

## Receiver-defender outcome gate

When external tracks are present, establish actual seasons, player roles, frame frequency, input-window length, and presence of required defenders. Do not filter input rows to player_to_predict. Align overlapping receiver coordinates to the provided game tracking and verify direction/time; file-local frame IDs are not interchangeable timestamps. No interpolation over missing terminal windows.

Choose the observed defender at a pre-break anchor and keep that ID through the window. Report defender switches and coverage gaps. Call the object nearest observed coverage defender unless complete defender coverage or assignment labels are established. A future model should predict post-window distance conditional on starting distance, while displaying the change for football interpretation; a raw change target shares measurement error with starting distance.

## Gates before modeling

Proceed to a revised model specification only if actual aligned windows, sufficient within-player observations, approach-speed/geometry overlap and stable braking measurements support the question. Report the full player-count distribution; no arbitrary threshold certifies power. Simulate detection precision using observed counts/measurement variability before claiming ability to detect useful effects. Do not fit the Combine-to-NFL relationship or pick a metric during this audit. More routes improve player measurement but do not create independent Combine prospects.

External veterans could train a context benchmark only after holding all Combine-cohort players out of benchmark fitting/tuning. Benchmark and target estimates need their own validation and uncertainty. The already-inspected 2025 class is not an untouched confirmatory holdout. A 2023-only defender subset may support mechanism inspection but is capped at 38 current Combine WRs before eligibility filters.
