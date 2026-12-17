# Testing the Transfer and Soul Split interaction

In the wave 200 samples, the full combination saved **22.0242 battle seconds on average** relative to removing both marks. At wave 1000, removing either mark left the fight unfinished at the observation cutoff. A separate single-hit experiment helps explain why the gap grows with fight duration. The ratio of extra damage to primary damage rose with the overtime multiplier.

[Run the analysis](public_model.py) with Python 3 from the directory containing the script and the `data` folder.

```sh
python3 public_model.py
```

Use `--data PATH` to point to another directory containing the seven files. The script reads local samples, uses only the standard library and writes its report to the terminal. It checks the recorded conditions and arithmetic. It cannot replay a full battle, generate fresh battle observations or verify a leaderboard result. For new simulated trials, see [the policy search](search.md).

## What the files measure

| Data | Role in this analysis |
|---|---|
| [probe.json](data/probe.json) | Single-hit damage with and without Transfer at five times |
| [interaction.json](data/interaction.json) | Four combinations per seed at stage 1, wave 200, seeds 53, 54 and 55 |
| [ice.ndjson](data/ice.ndjson) | Complete build at stage 6, wave 1000, three seeds |
| [ice-replay.json](data/ice-replay.json) | Trace for seed 53 in the preceding row, counted only once |
| [ice_control.json](data/ice_control.json) | Two single-mark removals at wave 1000, seed 53 |
| [frontier.json](data/frontier.json) | Stage 6, seed 53, short observations at waves 1100, 1200 and 1300 |
| [extended.json](data/extended.json) | Longer observation of the same wave 1300 configuration and seed |

The wave trials use eight level 1000 Seraphs (`A50a3`). In the full combination, all eight carry Timeless, Earthquake, Transfer and Shadow Clone. One also carries Majesty, two carry Soul Split and five carry Bash. "Both" describes the team's access to Transfer and Soul Split. The removal arms leave vacated slots empty. Their results do not measure the benefit of another mark in the freed slot.

All durations are battle seconds from the `seconds` field, including setup and resolution. The script checks paired conditions including seed, lineup, marks removed, forces, initial enemy HP and attack. Identical seeds do not guarantee identical event sequences after an intervention. The seven files alone cannot establish the precise build, full trigger state or internal implementation.

## How much damage does a single hit add?

The probe input was 10,000 at a recorded distance of 10. Each hit is checked against the difference between HP before and after the hit. Let B be the HP loss without Transfer and E be the difference between the paired HP losses. E excludes the primary hit. The input and distance are fixed, so this analysis cannot identify a distance threshold or a law for varying inputs.

1. Set the onset to 60 seconds. The 30th root of the ratio of the recorded multipliers at 90 and 60 seconds is 1.06. Write M for the multiplier since onset. The primary hit at 60 seconds is 0.672 of the input. All five primary values match `B = round_half_up(6720 * M)`.
2. Take the median of `E / (B * M)` at 60, 90 and 120 seconds. Rounded to two decimal places it is 0.18. The smooth approximation is **E ≈ 0.18 × B × M**. Since B already grows with M, this implies an approximately quadratic dependence on M in the tested range.
3. Hold out 150 and 180 seconds for this approximation. Relative error is the estimated extra damage minus observed E, divided by E. Using the observed B isolates errors in the extra term.

| Seconds | Primary B | Extra E | E/B | E/(B×M) | Relative error |
|---:|---:|---:|---:|---:|---:|
| 60 | 6,720 | 1,210 | 0.180059524 | 0.180059524 | −0.03305785% |
| 90 | 38,596 | 39,900 | 1.033785885 | 0.179992596 | +0.00411367% |
| 120 | 221,677 | 1,316,275 | 5.937805907 | 0.180000653 | −0.00036298% |
| 150 | 1,273,202 | 43,420,908 | 34.103707032 | 0.180000501 | −0.00027859% |
| 180 | 7,312,622 | 1,432,351,063 | 195.873800533 | 0.180000005 | −0.00000302% |

**Two different coefficient pairs reproduce every integer.** Let R round nonnegative values to the nearest integer with ties rounded up. A separate search uses all five probes and tests `R(R(R(B * a) * b) * M)` for a and b from 1% through 100% in one percentage point increments. Both 25% followed by 72% and 30% followed by 60% match exactly. Their products are both 0.18. The grid search uses the full sample, so it provides no further holdout test. Neither pair is uniquely identified. Changing forces, mitigation or distance might change the effective ratio.

## Paired time savings

For each seed at wave 200, define time saved as the time with neither mark minus the time with both. The interaction column measures how much more time adding Transfer saves when Soul Split is present. Its formula is `(S only − Both) − (Neither − T only)`, with T for Transfer and S for Soul Split.

| Seed | Both | T only | S only | Neither | Saved | Interaction |
|---:|---:|---:|---:|---:|---:|---:|
| 53 | 111.4508 | 135.0108 | 138.3833 | 135.0108 | 23.5600 | 26.9325 |
| 54 | 117.8158 | 142.5950 | 142.4842 | 142.5950 | 24.7792 | 24.6684 |
| 55 | 111.0075 | 128.7408 | 127.2367 | 128.7408 | 17.7333 | 16.2292 |
| Mean | 113.4247 | 135.4489 | 136.0347 | 135.4489 | 22.0242 | 22.6100 |

Dividing each seed's savings by its own time with neither mark, then averaging, gives **16.200735%**. Transfer alone took exactly the same time as neither mark on each of the three seeds. This single encounter does not settle how Transfer behaves against groups.

Wave 1000 took 359.9075, 360.2558 and 353.4950 seconds, averaging 357.8861. Only seed 53 has matching removal arms. At 450.0150 seconds the team without Transfer had removed 0.002654700% of starting HP. The team without Soul Split had removed 0.002682833%. Both were still fighting, already 90.1075 seconds beyond the matched full combination's clear. That gives a lower bound on extra observation time. Final completion times remain unknown. Wave 1000 lacks the double-removal arm needed for a four-way interaction estimate.

## From individual hits to cumulative damage

This section models the stage-six traces with one visible target and constant maximum HP. The assumed multiplier is 1 before 60 seconds. Compare a capped model with a version that keeps growing. **The cap of 10⁹ is a hypothesis for this comparison.** The five single-hit probes alone cannot determine its value.

```text
M(t) = min(C, 1.06 ^ max(t − 60, 0))
Aₖ(t) = ∫₀ᵗ M(u)ᵏ du
Cumulative HP loss ≈ p × A₁(t) + q × A₂(t)
```

For C=10⁹, the plateau starts at approximately 415.648776 seconds. Set r=ln(1.06), τ=60+ln(C)/r and x=max(0,min(t,τ)−60). Then the integral is

```text
Aₖ(t) = min(t,60) + expm1(k × r × x)/(k × r) + max(0,t−τ) × Cᵏ
```

For unlimited growth, drop the last term and use x=max(0,t−60). The script uses bisection to find when cumulative damage reaches `firstMax`, then checks the answer by substitution. The two effective rates absorb attack timing, survival, deferred damage, trigger uptime, mitigation and resolution delays. They cannot directly identify attack stats or proc probabilities.

**Wave 1000 calibration.** Assume each single-mark removal has only a first-order term. The mean of `(firstMax−lastHP)/A₁(t)` for the two controls gives p=23563.023118. For each complete build use `(firstMax−p×A₁(t))/A₂(t)` at its finish time. The three q estimates are 3512.312303, 3372.601712 and 7415.507761. Use the median, 3512.312303. The largest estimate is more than twice the smallest, despite clear times differing by only seconds. The estimated q/p is 0.149060343. [The strategy environment](env.md) fits a different coefficient from points along a trace and uses a different time origin.

**Cross-wave check.** Hold p and q fixed and substitute the observed starting HP for each wave. The uncapped column changes only the growth rule. It is a sensitivity check with the same fitted rates. Error is the capped estimate minus the observed time.

| Stage 6 wave | Capped seconds | Uncapped seconds | Observed seconds | Error in seconds |
|---:|---:|---:|---:|---:|
| 1100 | 390.5045 | 390.5045 | 384.9083 | +5.5962 |
| 1200 | 425.2024 | 422.0697 | 419.2667 | +5.9357 |
| 1300 | 1102.1419 | 453.3574 | 790.9858 | +311.1561 |

The capped model overestimates wave 1300 time by **39.34%**. Forces also vary across waves, so this comparison cannot separate their effects from wave scaling. At 450.0150 seconds the capped model predicted 6.17878497% HP loss against the observed 12.02431842%. Keeping p fixed and updating q from this cutoff alone gives q=6835.188777 and a revised total time of 764.2368 seconds, 26.7490 seconds below the extended observation. This update uses information from the target encounter. The short and extended windows are one seed.

**Trace check.** Ignore empty frames at setup and resolution. At wave 1000, seed 53, the first visible samples showing at least 10%, 50% and 90% HP loss occurred at 334.3525, 350.5025 and 351.4525 seconds. At wave 1300 they occurred at 442.6525, 598.4525 and 755.2025 seconds. The latter intervals are 155.8000 and 156.7500 seconds, consistent with roughly constant late net damage. Sample times cannot identify the exact hit frame.

## Limits

- Each encounter starts from a preset team. Recruitment, progression, mark acquisition, gold, base losses and survival across waves are outside the samples.
- There are only three seeds in the paired wave 200 experiment and one matched seed for the wave 1000 removal controls. Extra decimal places help verify arithmetic.
- Time stops, target choice, animations and distance may change the fraction of attacks benefiting from the extra term. Applying the square multiplier to every hit would exceed the evidence.
- These observations support further tests of the two marks and their effective range. They do not establish a global optimum, a reachable maximum wave or a world record.
