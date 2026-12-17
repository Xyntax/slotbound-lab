# IceEnv single-wave research environment

Use this small, independent surrogate to screen pre-battle imprint allocations for a fixed team of eight level 1000 Seraphs on stage 6. An agent sees the encounter, chooses a build once, then observes automatic combat at half-second intervals. This supports contextual bandit experiments, offline policy search and sensitivity tests. Campaign progression, active combat controls and leaderboard access are outside its scope.

The simulation needs only Python 3.9+ and its standard library. A normal run reads no game files or datasets. For an interactive comparison see [the local dashboard](sandbox.md).

## Run an experiment

```sh
python3 env.py --wave 1000 --seeds 53 54 55
python3 env.py --wave 1300 --limit 1200 --proximity 0.8
python3 env.py --wave 1000 --exposure-budget 12
python3 env.py --validate data
python3 -m unittest -v env_test
```

The default comparison covers eight allocations. It reports clears, time cutoffs, exposure stops, mean time among clears, mean uncontrolled time and mean progress. The same seed gives both builds the same stream of random draws at each step. Python generates the stream independently of the original engine. The seed labels allow reproducible comparisons within this environment.

The optional validation command reads reference samples. The test suite skips its numerical regression test if the samples are absent.

## One choice per encounter

```python
from env import IceEnv, Build

env = IceEnv(wave=1000, limit=450)
initial = env.reset(seed=53)
choice = Build(transfer=8, soul_split=2, bash=5, timeless=8, earthquake=8)
print(choice.lineup())
obs, reward, done = env.step(choice)
while not done:
    obs, reward, done = env.step()
print(obs, reward)
```

The first call to `step` requires a `Build`. Any action after that raises an error. Alternatively call `rollout(policy, seed, wave=..., limit=...)`, where the policy receives the initial observation and returns a build. Intermediate rewards are zero. A clear earns one plus the fraction of time remaining. Other terminal observations earn the fraction of boss HP removed. Compare rewards under the same wave, time limit and exposure settings.

| Status | Meaning |
|---|---|
| `choose` | Waiting for the only decision |
| `running` | Combat advances automatically |
| `clear` | Applied damage reached the observed reference HP |
| `censored` | Observation time expired. Outcome unknown |
| `stress_stop` | Cumulative uncontrolled time reached a user-defined threshold. No death inferred |

`hp_fraction` is the remaining boss health after applied damage. `pending_fraction` is the damage awaiting release divided by the starting HP. `near_seconds` counts time with an active soul in range. `exposed_seconds` counts time after contact when the boss is neither frozen nor stunned. Without a stress threshold the team is assumed to survive.

### Policy search

This example allocates seven shared slots between Soul Split and Bash. It selects an allocation on one set of seeds and evaluates it on another.

```python
from statistics import mean
from env import Build, rollout

def score(n, seeds):
    action = Build(soul_split=n, bash=7-n)
    rows = [rollout(lambda obs: action, seed=s, exposure_budget=12) for s in seeds]
    return mean(row['reward'] for row in rows)

pick = max(range(8), key=lambda n: score(n, range(20)))
print(pick, score(pick, range(20, 40)))
```

The search space is deliberately narrow. All eight units carry Shadow Clone. Unit 1 carries Majesty. Time stop, Earthquake and Transfer each go to the first N units in roster order. For the final slot, Soul Split goes to consecutive units starting at unit 2. Bash goes to the next group. Their counts can total at most seven. All imprints are rank V. Removing a mark leaves the slot empty. Each unit uses at most five distinct marks. Whether these builds can be acquired through ordinary play remains open.

## Evidence and assumptions

Reference measurements are from isolated offline encounters on v1.0.4 (2), build 27012123. Each scenario uses its observed first boss HP after Majesty. Other enemy forces, templates and stages require fresh calibration.

| Wave | Observed force IDs | Approximate starting HP |
|---|---|---:|
| 1000 | sand / deep | 4.550 × 10¹⁹ |
| 1100 | blood / deep | 1.609 × 10²¹ |
| 1200 | ash / royal | 6.369 × 10²² |
| 1300 | royal / frost | 2.441 × 10²⁴ |

**Observed samples.** In `ice_control.json`, the two single-factor removals left more than 99.997% boss HP at 450.015 s. With both marks present, the three records in `ice.ndjson` cleared in 353.4950 to 360.2558 s. Stage 1 results in `interaction.json` and artificial single-hit measurements in `probe.json` provide additional evidence for the interaction. Neither dataset contributed to the stage 6 coefficient fit. The overtime multiplier is modeled as `M(t) = min(10^9, 1.06^max(0, t−60))`. It reaches its cap near 415.65 s. The five single-hit probes alone cannot establish this cap.

**Calibration.** Assume first contact at 8 s. Let Iₖ(t) denote the integral of M to power k from contact to t. For each removal control divide total boss HP lost by I₁, then average the estimates to obtain 23563.02. In the seed 53 trace in `ice-replay.json`, take the median of `(cumulative damage − 23563.02 × I₁) / I₂` over 120 samples between 240 and 354 s. This yields 6670.79. The window avoids the smallest early changes and potential overkill. The simulation rounds both fitted coefficients. Each absorbs the combined effects of the reference team, skills and target.

**Proxy dynamics.** Let A be the active fraction of the team, B the fraction of the whole team that is active and carries Transfer, and S an indicator for a live soul in range. Evaluate M at each half-second midpoint.

```text
damage per second = 23563 × A × M + 6671 × B × S × M²
```

- Each active unit gets one trial per half-second. Time stop has an 18% chance and lasts 6 s. The triggering unit waits 14 s from activation, and the team waits 8 s. Only time-stop carriers act during the freeze. Damage accrues and is released on thaw. Clone output is folded into the coefficients. A soul lasts 5 s with an 8 s cooldown per carrier. Another eligible carrier can renew the effect immediately on expiry. Each step draws a proximity event with probability `proximity`, default 1.
- Bash uses an 18% chance, 1.3 s duration and 2 s cooldown. Earthquake uses 12%, 1 s of boss stun and a 6 s cooldown. Overlapping effects extend coverage to the later end time. The trial cadence, synchronization, stored damage, control coverage and boss susceptibility are approximations. The model omits movement, collisions, actual attack frames, individual summons and enemy retaliation. Control gaps alone cannot determine survival.
- The default exposure budget is disabled. A value of 12 tests a hypothetical cutoff after 12 cumulative uncontrolled seconds. There is no evidence of a corresponding game threshold. The observation limit can be set up to 1200 s.

## Held-out checks

The fit used wave 1000 seed 53 and two removals. Each additional scenario supplies its own observed maximum HP, so the checks evaluate damage progression conditional on that input.

| Wave | Seed | Limit (s) | Offline sample (s) | Surrogate (s) |
|---|---:|---:|---:|---:|
| 1000 | 54 | 450 | 360.2558 | 358.0 |
| 1000 | 55 | 450 | 353.4950 | 360.0 |
| 1100 | 53 | 450 | 384.9083 | 386.0 |
| 1200 | 53 | 450 | 419.2667 | 418.5 |
| 1300 | 53 | 450 | Cutoff | Cutoff |
| 1300 | 53 | 1200 | 790.9858 | 776.0 |

Mean absolute time error across the five matched clears was **5.121 s**. The two wave 1300 rows cover the same conditions at two horizons. Treat them as related observations. At 450 s the remaining HP differed by 1.80 percentage points. Across 830 recorded frames with an enemy in the extended run, mean absolute HP error was 0.93 percentage points and maximum error was 5.61 points. Samples were aligned to the nearest half-second and HP was treated as zero after the simulated clear. Consecutive observations from one fight are highly correlated.

**Counterfactual example.** At wave 1000 with seeds 53–55, a 450 s limit and no exposure budget, the reference setup averaged 357.5 s to clear with 8.23 s of uncontrolled time. One Soul Split and six Bash averaged 362.67 s with a 6.13 s gap. Dropping time stop alone averaged 354.5 s with a 26.53 s gap. Enabling the hypothetical 12 s threshold stopped all three runs without time stop. This illustrates the model's trade-off between speed and control. Independent encounters are needed to validate the altered setups. The baseline errors cannot establish accuracy for other builds, a maximum wave or a record.
