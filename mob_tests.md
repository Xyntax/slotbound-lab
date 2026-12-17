# Does the boss setup survive groups?

**Both builds lost the wave 995 trial on all three tested seeds.** Both cleared the wave 1,000 boss on the same seeds when started directly at that fight. A high-wave start skips the earlier encounters that can end a run. After all follow-ups, the six wave 999 tests produced one win, four explicit losses and one unresolved fight. Both wave 1,001 builds lost on seed 53.

## Setup

These are independent single-wave simulations on v1.0.4 (2), build 27012123, stage 6. The eight level-1,000 Seraphs have their default positions and awakenings, with HP and attack multipliers at 1×. Every unit carries Timeless, Earthquake, Transfer and Shadow Clone. The last imprint is Majesty on seat 1, Soul Split on seats 2–3 and Bash on seats 4–8. The Volley variant replaces Bash on seats 4 and 5. All imprints are rank V. The low-wave control is deliberately overleveled. It is unrelated to any saved run.

## Results at the 450-second cutoff

| Wave | Seed | Build | First / peak enemy count | Outcome | Combat seconds | Death events | Souls in range |
|---:|---:|---|---:|---|---:|---:|---:|
| 93 | 53 | Baseline | 8 / 8 | Win | 24.2883 | 0 | 77.96% |
| 93 | 53 | Volley | 8 / 8 | Win | 24.2408 | 0 | 77.69% |
| 995 | 53 | Baseline | 7 / 7 | Loss | 112.7017 | 13 | 41.99% |
| 995 | 53 | Volley | 7 / 7 | Loss | 119.9692 | 18 | 41.31% |
| 995 | 54 | Baseline | 7 / 7 | Loss | 88.4292 | 17 | 0.00% |
| 995 | 54 | Volley | 7 / 7 | Loss | 110.7225 | 16 | 0.00% |
| 995 | 55 | Baseline | 6 / 6 | Loss | 75.5250 | 14 | 0.00% |
| 995 | 55 | Volley | 6 / 6 | Loss | 87.1308 | 16 | 0.00% |
| 999 | 53 | Baseline | 10 / 10 | Unresolved | 450.0150 | — | 8.85% |
| 999 | 53 | Volley | 10 / 10 | Win | 345.4675 | 0 | 14.82% |
| 999 | 54 | Baseline | 13 / 13 | Loss | 432.6142 | 12 | 0.00% |
| 999 | 54 | Volley | 13 / 13 | Unresolved | 450.0308 | — | 0.00% |
| 999 | 55 | Baseline | 7 / 7 | Loss | 360.0342 | 16 | 0.00% |
| 999 | 55 | Volley | 7 / 7 | Loss | 340.9550 | 15 | 0.00% |
| 1,001 | 53 | Baseline | 7 / 7 | Unresolved | 450.0467 | — | 0.00% |
| 1,001 | 53 | Volley | 7 / 7 | Loss | 431.5217 | 18 | 0.00% |

“Souls in range” is the percentage of active soul observations at distance 36 or less from the corresponding living body. Several souls can contribute to one update. This measure does not report successful Transfer hits.

- **Wave 93.** The first occupied sample contained eight enemies with combined HP of 89,993. The simulator set the depth-six force to Venom for this control. Both teams won without recorded deaths.
- **Wave 999, seed 53.** The first ten enemies had about 1.788 × 10¹⁹ HP in total. Volley won in 345.4675 seconds. The baseline reached the cutoff with eight roster markers still present and one remaining enemy at 31.87% of its own maximum HP. That percentage describes the last visible target only.
- **Wave 1,001, seed 53.** The first seven enemies had about 8.411 × 10¹⁸ HP in total. The minimum observed soul distance for both teams was 37.62081, outside Transfer range. Volley lost after 431.5217 seconds. At the baseline cutoff, one enemy remained and no living allies were visible. This alone cannot settle the outcome.

## Reading the observations

The first frame has zero enemies. The first occupied sample is the first observation containing a live enemy. We count visible living enemy entities except split souls, then sum their individual HP and maximum HP. These are simultaneous counts and sums. They cannot establish total spawns, kill counts or score. The last occupied sample precedes cleanup in a settled fight. An empty final scene after settlement has no bearing on how many enemies survived.

The simulator samples every six updates. Death events can exceed the eight starting seats. A missing seat means its living roster marker was absent at a sample, without identifying why. The engine's explicit victory or defeat callback determines the outcome. A time limit without a callback leaves the outcome unresolved, even if every allied marker has disappeared. Discrete updates can overshoot the requested cutoff.

The trial is especially informative. On seed 53, the first missing seat appeared at 53.6750 seconds with the baseline and 59.2800 seconds with Volley. In both cases all seven enemy markers were still present at the last occupied sample. Combined enemy maximum HP rose from 1.020 × 10¹⁹ to 1.854 × 10¹⁹. That ratio is consistent with the loss of Majesty V's 45% maximum-HP reduction. Establishing a specific death or cause would require targeted event logging.

## Follow-up with a 1,200-second cutoff

All three unresolved fights were rerun from the start using their original seed and lineup. Each reproduced the original first occupied sample. The 16 tests and three follow-ups represent 16 distinct configurations.

- **Wave 999, seed 53, baseline.** Still unresolved at 1,200.0083 seconds. All eight roster markers remained visible, with one enemy at 29.99% of its own maximum HP. That is only 1.89 percentage points lower than at the shorter cutoff.
- **Wave 999, seed 54, Volley.** Explicit loss at 457.6942 seconds, 18 death events. The first sample with zero allied markers was at 111.6250 seconds, but an allied entity appeared again by 113.1450 seconds.
- **Wave 1,001, seed 53, baseline.** This fight **ended in an explicit loss at 459.7050 combat seconds** with 14 reported death events. The first sample with no visible allies was at 111.7200 seconds and seven enemies remained then. One enemy remained just before the loss callback. The longest interval between six-update samples was 0.3800 seconds, versus 0.0950 early on. The displayed combat clock includes time spent resolving the fight after allied markers were gone. It cannot be used as a measure of how long the team fought intact.
