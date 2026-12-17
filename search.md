# Search a pre-battle policy

Which allocation would you choose if the boss could act for only seven cumulative seconds before the trial stopped? In the default wave 1000 benchmark, the pick changes from two Soul Split users to one when that constraint is active. The benchmark makes the tradeoff visible, but the constraint is hypothetical.

[search.py](search.py) runs with Python 3.9 or later and the adjacent [env.py](env.py). It needs no game files, network access, third-party packages or sample data. See the [environment assumptions](env.md) before interpreting the results.

## Run an experiment

From the directory containing both Python files, run the default search and optionally save all trials.

```sh
python3 search.py
python3 search.py --csv results.csv
```

The second command creates a new file and refuses to overwrite an existing one. With `--csv -`, CSV goes to standard output and the human-readable summary goes to standard error.

To test all nine Transfer counts under a shared allocation budget, run

```sh
python3 search.py --wave 1000 --limit 450 --transfers 0 1 2 3 4 5 6 7 8 \
  --pair-cap 8 --proximity 1 0.25 --budget off 7 --train 16 --holdout 32 \
  --train-start 2000 --holdout-start 20000 --csv limited.csv
```

To isolate wave 1300 with a longer observation window, run

```sh
python3 search.py --wave 1300 --limit 1200 --transfers 4 8 \
  --budget off --proximity 1 --train 4 --holdout 8
```

## What the search chooses

An episode has one decision before combat. Each candidate allocates marks to eight fixed Seraphs in the stage-six surrogate. T, S and B denote the counts of Transfer, Soul Split and Bash. The label `T8_S2_B5` therefore means eight Transfer users, two Soul Split users and five Bash users. Every candidate keeps eight Timeless, Earthquake and Shadow Clone marks and one Majesty. S+B equals seven. Use `Build.lineup()` to inspect assignment by slot.

- The default grid uses T in {0, 4, 8} and S from 0 through 7. There are 24 candidates per scenario. Missing Transfer marks leave empty slots. Increasing T has no acquisition cost in the default grid, which favors high coverage by construction.
- `--pair-cap` sets a hypothetical upper bound on T+S. The default of 15 permits every combination. The reference spends up to two units on S first, then up to eight on T. It can fall outside a restricted list of T values, but always respects the cap. These counts are a research constraint with equal unit weights, independent of game currency.
- `--proximity` is the probability at a simulated step that an active split soul is close enough. `--budget` sets a stop threshold in cumulative seconds with neither time stop nor stun. `off` disables it. The program tests every supplied combination of these two settings and selects a policy separately for each scenario.
- `--limit` sets the simulated horizon in half-second increments up to 1200 seconds. Supported waves are 1000, 1100, 1200 and 1300. A cutoff leaves the outcome unknown. A pressure stop does not model an actual death.

### Selection and evaluation

All candidates share the same training seeds, 1000 through 1007 by default. The search ranks them by clear count, then mean terminal reward, then lower mean exposed time. Exact ties favor lower T+S and finally lower S. A clear earns 1 plus the unused fraction of the horizon. Other terminal outcomes earn the fraction of HP already removed. Compare rewards within a scenario.

The selected build is fixed before the search evaluates it and the reference on the same held-out seeds, 10000 through 10007. Seed ranges must be nonempty and disjoint. The mean paired difference is the mean of each policy's reward minus the reference reward on the same seed. Better and worse count positive and negative differences, omitting ties. A few large improvements can outweigh several small regressions.

Reusing the same seed list across scenarios supports controlled sensitivity checks. These scenarios are correlated. If you tune a policy after seeing the results, choose a new untouched holdout range for its final evaluation. The environment's pseudo-random draws approximate a fight. A seed number is only a reproducibility key for this model.

## Default benchmark

Each row uses eight held-out seeds. The reference is `T8_S2_B5` throughout. Clear time is conditional on clearing. The remaining episodes in this table reached the stress threshold.

| Proximity | Exposure budget | Train pick | Pick clears | Reference clears | Pick mean clear seconds | Mean paired reward difference |
|---:|---:|---|---:|---:|---:|---:|
| 1.00 | Off | T8_S2_B5 | 8/8 | 8/8 | 356.875 | 0.00000000 |
| 1.00 | 7 s | T8_S1_B6 | 7/8 | 4/8 | 362.786 | +0.44134858 |
| 0.25 | Off | T8_S2_B5 | 8/8 | 8/8 | 368.875 | 0.00000000 |
| 0.25 | 7 s | T8_S1_B6 | 6/8 | 4/8 | 373.583 | +0.40212919 |

The search favors an extra Bash user under the seven-second constraint. With no stress limit, retaining two Soul Split users improves access to the paired damage term in this model. A choice depends on how much uncontrolled time the scenario permits. These small trials cannot identify a universal optimum or an actual survival threshold.

## Bring your own policy

A policy is a Python callable that takes a dictionary and returns one `env.Build`. It sees the initial observation plus `wave`, `limit`, `proximity`, `exposure_budget` and `pair_cap`. The interface omits the seed and future draws. Optimize on training data only, freeze your policy and pass it through `policies` for paired holdout evaluation. A custom policy can select any valid build within the resource cap, including one outside the training grid. Report that difference when comparing results.

```python
from env import Build
from search import Scenario, run, write_csv

def cautious(obs):
    tight = obs["exposure_budget"] is not None and obs["exposure_budget"] <= 8
    split = min(obs["pair_cap"], 1 if tight else 2)
    transfer = min(8, obs["pair_cap"] - split)
    return Build(transfer=transfer, soul_split=split, bash=7 - split)

result = run(
    Scenario(wave=1000, limit=450, proximity=0.6, exposure_budget=8),
    train_seeds=range(3000, 3008),
    test_seeds=range(30000, 30016),
    transfers=(4, 6, 8),
    policies={"cautious": cautious},
)
print(result["selected"].lineup())
print(result["holdout"]["cautious"]["stats"])
with open("custom.csv", "x", newline="", encoding="utf-8") as stream:
    write_csv(stream, [result])
```

For a learned policy, use `result["train"]` or filter the CSV to `partition == "train"` before fitting. A useful baseline predicts the terminal reward of each allocation from scenario features. For stronger generalization tests, withhold entire scenarios as well as seeds. Policies that use internal randomness should manage and report their own random seed.

## CSV contract

Each row contains one scenario, one policy and one seed. Defaults produce 832 rows plus a header. For each of four scenarios there are 24 × 8 training rows and 2 × 8 held-out rows. The reference and selected policy can be identical. Their paired rows do not count as independent replications.

| Columns | Meaning |
|---|---|
| `wave`, `limit`, `proximity`, `exposure_budget`, `pair_cap` | Scenario and allocation limits. Blank exposure budget means disabled. |
| `partition`, `policy`, `train_rank`, `seed` | Split, candidate name or evaluation role, training rank and pairing key. Held-out rows have blank rank. |
| `transfer`, `soul_split`, `bash`, `earthquake`, `timeless` | Mark counts produced by the policy |
| `status`, `seconds`, `reward`, `delta_reward` | Terminal state, elapsed battle seconds, terminal reward and held-out difference from the reference |
| `progress`, `pending_fraction` | Fraction of HP removed and fraction of damage awaiting settlement |
| `exposed_seconds`, `near_seconds` | Time without modeled control and time with a close active split soul |

Keep the three terminal states `clear`, `censored` and `stress_stop` separate. A short interrupted episode can have less exposed time simply because observation ended early. These results describe the [surrogate](env.md). Actual single-wave sample comparisons and scaling errors are documented in [the sample analysis](public_model.md).
