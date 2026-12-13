# Lessons from past Big Data Bowl winners

Reviewed 2026-10-26. The supplied 2027 directions remain the requirements authority. These are documented characteristics of successful entries, not knowledge of judges' private scoring. No winning code, results or data were copied, and no Kaggle origin access was attempted.

| Entry and verified standing | Documented contribution | Application here |
|---|---|---|
| 2023 overall champions: Hassaan Inayatali, Aaron White, Daniel Hocevar; undergraduate team | Pocket pressure and longevity expressed through animated field heatmaps and football comparisons. [University of Toronto](https://news.engineering.utoronto.ca/u-of-t-students-win-nfls-2023-big-data-bowl-championship-with-improved-model-of-pocket-pressure/) | Inspect the measurement frame by frame; connect the number to a recorded route. |
| 2024 overall champions: Matthew Chang, Katherine Dai, Daniel Jiang, Harvey Cheng | Missed tackle opportunities, extending the question beyond credited tackles. [NFL results](https://operations.nfl.com/gameday/analytics/big-data-bowl/2024-big-data-bowl-winner-and-finalists/) | Define which movement and throw opportunities are actually observable before making player comparisons. |
| 2025 overall champions: Smit Bajaj and Vishakh Sandwar | An interactive digital whiteboard for changing player placement. [NYU account](https://www.sps.nyu.edu/about/news-and-ideas/articles/preston-robert-tisch-institute-for-global-sport/2025/nyu-duo-crowned-winners-of-the-2025-nfl-big-data-bowl.html) | Provide an interactive review surface for recorded trials. The current observational study cannot support causal what-if player changes. |
| 2026 annual analytics winner: Lucca Ferraz, Rice University | Defender movement assessed against hypothetical defender distributions in Ghostbusters. The separate prediction leaderboard is a different competition component. [NFL overview](https://operations.nfl.com/programs-initiatives/innovation/big-data-bowl) | State the comparison baseline clearly and make uncertainty visible. Selected-player tracking cannot support an all-defender simulation. |

The 2024 undergraduate team Smit Bajaj/Viren Bhatia was a finalist, not the overall champion; these distinctions matter when researching precedents. The 2024 NFL announcement was available through the search index on the review date, while its direct URL returned 404. The winners' complete code and validation were not reproduced. Neither polished interaction nor a more complex model guarantees a prize.

## Chosen improvements

1. An offline movement review appendix with receiver/attempt/route selection, synchronized time, recorded and smoothed trajectories, speed, throw and censoring events. It is for inspecting evidence, not issuing draft grades.
2. An eighth submission figure showing one representative receiver's available evidence and repeat-attempt geometry. Selection is independent of NFL outcome magnitude.
3. Same-session repetition audit by draft class, including signed attempt differences and turn geometry. Pooled repeat agreement is not across-day reliability.
4. Ten fixed player-fold assignments for the existing conditional models, plus a separate rookie player-mean forecast using only information available after the draft. Report every result; do not select the best seed or change the primary metric.
5. Correct team aliases before context adjustment; preserve original labels and validate game participants.

The stronger football story is a disciplined decision: inspect turn shape and collect repeated evidence before treating small sensor differences as prospect grades. The original null result remains part of the project. New analyses are explicitly exploratory because they follow that result.
