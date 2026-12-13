# Was the ball already out?

**What half a second on a Combine speed-out can tell us about an NFL receiver**

A scout sees a receiver burst out of his break. The game chart shows separation at the throw. How much credit should the break get if the quarterback had already let go?

On **657 of 874 targeted NFL OUT routes (75.2%)**, the ball was already out by the time the receiver was half a second past the turn midpoint. That count excludes throws exactly at the half-second mark. Measuring the same movement at the Combine gave no clear improvement in predicting NFL movement or separation for unseen receivers.

Start with two speed-outs by Malik Heath. He entered at 6.48 and 6.43 yards per second, yet moved 2.64 and 2.91 yards sideways. His exit angles were 57.4° and 65.4°. A quarter-yard difference between prospects can also show up between two attempts by one receiver.

![Figure 1. Malik Heath’s Combine speed-outs](outputs/figures/fig01_scouting_review.png)

*Figure 1. The diamond starts the clock. Dots are 0.1 seconds apart. Brackets show lateral progress on a common scale. The example is closest to the median among repeat participants with at least 20 complete NFL movement routes.*

**Measure the same turn twice**

[Earlier work on speed-outs](https://github.com/usufalbaz/nfl-big-data-bowl-2027-ktd) uses average separation at release. I ask two questions. Does progress add information beyond how fast and at what angle the receiver turned? Had that movement happened by the time separation was recorded?

The [NFL Big Data Bowl 2027 files](https://www.kaggle.com/competitions/nfl-big-data-bowl-2027/data) link 106 wide receivers by player ID across 2023–2025. All 123 measured Combine speed-outs went left. Each player contributes his median. Game, play and player IDs identify regular-season routes.

I smooth 10 Hz positions with a five-frame quadratic filter. The midpoint is the first sustained crossing of 45° away from the reference direction. At the Combine, the reference follows the receiver's initial straight path. In games, it points downfield. **Progress** is the sideways displacement in the detected turn direction over the next five frames. A rounded break qualifies. Tracking cannot pinpoint a foot plant.

I kept non-nullified OUT routes from wide or slot alignments. The detector requires a forward approach and lateral exit, 2–20 yards downfield from the receiver's snap position and 0.6–4.5 seconds after the snap. I stop the track at the first arrival, contact or terminal event. I flagged 106 initial turns toward the field interior and retained them.

![Figure 2. Which receivers and routes enter the comparison?](outputs/figures/fig02_sample_funnel.png)

*Figure 2. Both outcomes start with the usable cuts. They overlap on 2,511 routes. A pass can occur before the full movement window is observable.*

**NFL movement** uses the same half-second measure on 2,865 routes, including 191 sacks and 157 scrambles. **Separation** uses the supplied distance to the nearest defender at release on 2,571 routes with a verified forward pass. I excluded 6 supplied gaps without verified timing. Each outcome covers 76 receivers. Individual contributions range from 1 to 168 movement routes and 1 to 152 timed routes.

**What the stopwatch misses**

Progress tracked entry speed (ρ=0.69, n=106) more closely than the 40 (ρ=-0.19, n=96), ten-yard split (ρ=0.03, n=96), three-cone (ρ=-0.12, n=32) or shuttle (ρ=-0.08, n=38). As a sensor check, higher peak speed during the dash accompanied faster official 40 times (ρ=-0.84, n=93).

![Figure 3. What does the sensor measure beyond straight-line speed?](outputs/figures/fig03_traditional_and_geometry.png)

*Figure 3. Each point is one receiver. Spearman ρ compares ranks using available pairs. The tracking files lack the official laser start, so the dash check uses peak speed.*

**Put the throw on the same clock**

Of the 874 targets, 209 releases preceded the midpoint and 448 came during the half-second. Another 55 occurred exactly at its endpoint. The share strictly before the endpoint was 75.2% (95% receiver-bootstrap interval 71.9% to 78.2%) versus 49.9% on 1,697 untargeted routes. Target status describes the play and never enters the predictors.

Giving all 68 targeted receivers equal weight yields 75.8%. Requiring a complete movement window gives 654/871 (75.1%). Moving the endpoint one frame earlier or later gives 69.3% and 81.5%. The exact fraction depends on where we stop the clock.

![Figure 4. When did the quarterback release the ball?](outputs/figures/fig04_throw_timing.png)

*Figure 4. Count the first two rows to find releases before +0.5 seconds. The timing audit is exploratory. A play may contribute multiple routes. Coverage, route design and quarterback choices shape both timing and target selection.*

**Which information helps on an unseen receiver?**

I compared four ridge regressions on identical routes and receiver splits for each outcome.

1. **Game context** includes team, opponent, coverage, alignment, motion, cushion, down, distance, season, draft class, experience, break depth, NFL entry speed and exit angle. Separation also uses time to throw and release timing relative to the turn.
2. **Traditional** adds official drill times, height, weight, draft position and undrafted status. Training folds supply missing-test medians and missingness indicators.
3. **Geometry** adds Combine entry speed and exit angle.
4. **Full** adds Combine progress. For separation it also lets progress interact with release timing. I centered progress on training receivers after finding the raw product nearly duplicated timing. The notebook preserves the original check.

Five folds hold out whole receivers across seasons. Three inner folds select the penalty. Each receiver gets equal total weight in training and scoring. I compare root mean squared error (RMSE) in yards. Positive reductions favor the full model. The 95% intervals use 2,000 paired receiver resamples of held-out errors, conditional on fitted models. They omit refitting and shared-game uncertainty.

**The full model barely changed error against traditional inputs.** Movement went from 0.2680 to 0.2680 yards and separation from 1.8851 to 1.8852. Game context alone had the lowest separation error (1.8553). It beat the full model across all 10 fold assignments on these same receivers.

Beyond geometry, the reduction was -0.0002 yd (95% interval -0.0011 to +0.0005) for movement and -0.0066 yd (95% interval -0.0141 to +0.0005) for separation. Both intervals cross zero.

![Figure 5. How much error did the full model save?](outputs/figures/fig05_heldout_value.png)

*Figure 5. Each row compares a different baseline with the same full model. The bottom row tests progress beyond entry speed and angle. Read the yard scales separately.*

Could progress help when the throw comes late enough? Among targets, the reduction beyond geometry was -0.009 yd (95% interval -0.026 to +0.004) before the endpoint and +0.004 yd (95% interval -0.007 to +0.017) on the remaining 217 routes. These exploratory slices reuse held-out predictions. The apparent sign change is too uncertain to support different grades.

**Stress tests**

Game geometry can occur after release and overlaps the movement outcome. This makes the comparison retrospective. Removing NFL entry speed, angle and depth left both traditional-to-full intervals crossing zero. So did training through 2024 and testing 21 rookies in 2025.

Neither NFL turn direction showed a clear gain from adding progress. On the 1,301 routes turning opposite the Combine drill, the estimated reduction in separation error was -0.010 yd (95% interval -0.020 to -0.002). This exploratory split cannot establish a difference between directions.

I also tried a separate post-draft forecast of rookie averages using only Combine and draft data. Requiring five routes left 57 receivers per outcome. Movement improved by +0.0076 yd (95% interval +0.0011 to +0.0149) over traditional inputs in cross-validation. Yet predicting the training mean did slightly better (0.173 versus 0.174 yards). On 15 held-out 2025 rookies the improvement was -0.0017 yd (95% interval -0.0064 to +0.0042). Separation showed no clear gain.

![Figure 6. Does the result survive different evaluation choices?](outputs/figures/fig06_robustness.png)

*Figure 6. The top row refits the route models on ten splits of the same players. The bottom row tests the exploratory rookie forecast. Both compare traditional inputs with the full model for that task.*

Moving the midpoint by one frame or measuring 0.3 or 0.7 seconds barely changed player rankings (ρ=0.978–0.986). Repeating the drill was different. The 17 same-day pairs had ρ=0.51 and a mean absolute change of 0.222 yards. For scale, the standard deviation of all player medians was 0.172 yards. Execution, geometry and protocol could all contribute.

![Figure 7. How stable is the movement measurement?](outputs/figures/fig07_measurement_stability.png)

*Figure 7. The diagonal marks identical attempts. Stable results from remeasuring a rep do not establish that a player will reproduce it on another day.*

**Who was closest?**

I matched 522 of 675 eligible 2023 cuts to [NFL Big Data Bowl 2026 Analytics tracking, CC BY-NC 4.0](https://www.kaggle.com/competitions/nfl-big-data-bowl-2026-analytics/data) by IDs and receiver coordinates. Reproducing the turn before release and requiring half a second on each side left 146 windows across 24 receivers. This exploratory check favors later throws. Only 30 routes were targeted.

Only 5–8 coverage defenders were visible per window. On 32 routes, different observed defenders were closest at the two endpoints. On **14 routes**, the receiver gained distance from the initial defender while his gap to the nearest observed defender shrank. Assignment is unknown.

With the initial defender fixed, shifting the midpoint one frame each way left 133 windows measurable both ways. The median of the larger absolute changes in estimated separation gain was 0.30 yards.

**Monday film review**

On play 135 against DEN, Elic Ayomanor was not targeted. The quarterback threw 0.8 seconds before his turn. The 2.47-yard gap already existed. His next 2.44 yards of lateral progress came too late to explain it.

![Figure 8. The same movement, measured in two settings](outputs/figures/fig08_movement_example.png)

*Figure 8. The diamond marks release. Orange shows the measured window. Both panels share a scale and midpoint. The receiver is closest to median Combine progress among those with at least 20 routes with both outcomes. This is his first such route.*

- **Before the turn**, rewind to alignment, cushion and leverage. Grade the approach separately.
- **During the turn**, freeze at release. Credit only the movement already visible when discussing that gap.
- **At or after the endpoint**, follow the same defender through the turn on film. Check for a coverage exchange before crediting the receiver.

For a prospect visit, request repeat speed-outs in both directions at similar depths and entry speeds. I would leave a close draft grade unchanged on one rep. 89 prospects have only one attempt and 29 lack a usable NFL cut. Unequal opportunities, sparse agility tests, scheme and selective loss of short windows limit generalization. These comparisons cannot establish causation or rule out smaller effects.

The attached notebook regenerates the figures, measurements and checks from the official competition files.
