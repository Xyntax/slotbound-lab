# Slotbound Lab

Test Slotbound battle hypotheses with a local dashboard or a JSON Lines API. Inspect a recorded encounter, compare teams on identical enemy schedules and audit per-unit damage, healing and incoming hits. **The portable combat models are approximations.** The original game and the separate local adapter are excluded.

## Start here

Use Python 3.9+ and the standard library. No package installation or API key is required.

```sh
git clone https://github.com/Xyntax/slotbound-lab.git
cd slotbound-lab
python3 experiments.py --demo
python3 sandbox.py
```

Open the printed local URL for the tool you want. Press Control-C to stop the server.

| Goal | Entry point | What it uses |
|---|---|---|
| [Test your own formations](squad.md) | **Squad lab** at `/squad` | Two squads of 1–8, editable positions, 155 forms, 125 reduced skill profiles, 33 imprints, five synthetic encounter types |
| [Inspect movement and combat counters](battle.md) | **Battle lab** at `/engine` | Replay an isolated battle or import a report. New engine runs require an external adapter |
| [Automate experiments](AGENTS.md) | `python3 experiments.py --schema` | Machine-readable requests, catalog, batch examples, per-seat diagnostics and explicit errors |
| [Check a report](battle.md) | `python3 audit.py` | Compare panel values against observed counters and inspect missing evidence |
| [Stress-test four Stage 6 bosses](env.md) | **Boss waves** at `/` | Calibrated approximation with eight fixed Seraphs |
| [Inspect group-wave outcomes](mob_tests.md) | `{"model":"waves"}` on stdin | Recorded trials. Extended time windows count once |

**For coding agents**, start with [AGENTS.md](AGENTS.md) and [the sample batch](examples/requests.jsonl). **For players**, follow the [dashboard guide](sandbox.md). Use the Battle tab to isolate what happened in a report. Use the Squad tab to explore alternatives. A synthetic trigger cannot confirm an undocumented in-game interaction.

## Earlier research

| Experiment | Command | What changes |
|---|---|---|
| [Run fresh trials](env.md) | `python3 env.py --wave 1000` | Imprint counts, proximity and control |
| [Search policies](search.md) | `python3 search.py --csv results.csv` | Train on one set of seeds and evaluate on another |
| [Compare recorded lineups](comparison.md) | `python3 compare_builds.py` | Select measured seeds. Add `--seeds 54` to see the ranking change |
| [Test the damage interaction](public_model.md) | `python3 public_model.py` | Recompute the hit ratios and compare two different models |
| [Inspect two fights](replay.html) | Open `replay.html` locally | Scrub the HP curves for waves 1000 and 1300 |

### Run without a browser

```sh
python3 env.py --wave 1000 --seeds 53 54 55
python3 env.py --wave 1300 --limit 1200 --proximity 0.8
python3 env.py --validate data
python3 -m unittest -v env_test experiment_test test_squad test_experiments test_dashboard
```

The first command after changing directories compares eight loadouts on paired seeds. Drop `--proximity` below 1 to ask how much the result depends on keeping the split soul close. A run that hits the observation limit is **censored**. Its eventual outcome is unknown.

### Plug in a policy

```python
from env import Build, rollout

def policy(obs):
    return Build(transfer=8, soul_split=2, timeless=8, earthquake=8, bash=5)

for seed in (53, 54, 55):
    row = rollout(policy, seed=seed, wave=1000, limit=450)
    print(seed, row["status"], row["seconds"], row["exposed_seconds"])
```

Use `IceEnv.reset(seed)`, `step(build)`, then `step()` for half-second observations. Decisions happen once per episode. Compare reward only within a fixed encounter and time budget. The default model assumes survival. Use `--exposure-budget 12` to stop after 12 cumulative seconds without control as a sensitivity check. This threshold is hypothetical.

## Fastest measured wave-1000 build

**Eight Seraphs with two Volley users** had the lowest mean time among the six lineups that completed all three paired tests. Each carried **Timeless, Earthquake, Transfer and Shadow Clone**. The fifth imprint was **Majesty ×1, Soul Split ×2, Volley ×2 and Bash ×3**, all rank V. This took **352.95 s** on average, saving **4.94 s** over the baseline. Buildup was faster on seed 54. A seventh team timed out during screening. [Check all 19 observations](comparison.md).

The wave-1300 replay uses the **baseline** with five Bash and no Volley. The Volley variant has no wave-1300 observation. Both teams lost the [wave-995 group trials](mob_tests.md). The measured comparisons include classes and imprints outside the action set of IceEnv. Use `compare_builds.py` to inspect those observations, and `env.py` for new simulations within its narrower action space.

## What the evidence supports

The reference setup is an isolated Stage 6 boss fight with eight three-star level-1000 Seraphs, 1× HP and attack, no items, cores or random traits. Every unit has Timeless, Earthquake, Transfer and Shadow Clone V. The last slots hold Majesty on seat 1, Soul Split on seats 2–3, and Bash on seats 4–8. The reference build is 1.0.4 (2), Steam build 27012123.

| Offline reference experiment | Result |
|---|---|
| Wave 1000, full loadout, seeds 53 / 54 / 55 | Cleared in 359.91 / 360.26 / 353.50 battle seconds |
| Wave 1000, seed 53, remove all Transfer or all Soul Split | Both controls still had over 99.997% boss HP at 450 seconds |
| Wave 1300, seed 53, full loadout | 87.98% HP at the short cutoff, cleared at 790.99 seconds after extending the window |

**Why the pair matters.** Soul Split supplies a second nearby target. Transfer can hit that target and the damage returns to the boss. A controlled damage probe showed that the extra component grew roughly with the square of the overtime multiplier under the tested conditions. Range, timing and survival matter. This suggests a mechanism worth testing across teams. It does not establish a universally optimal roster.

## Scope and reproducibility

- **Reference data** in [data](data/) came from isolated offline experiments using selected local combat logic, substitute display and random-number interfaces, and synthetic starting conditions. Each fight starts directly at a specified wave. No campaign progression, leaderboard submission, or proof that all the materials can be obtained in a run.
- **The IceEnv simulator** is a data-calibrated approximation. It models the fixed Seraph lineup on four Stage 6 boss encounters at waves 1000, 1100, 1200 and 1300. It does not simulate every class, movement, items, incoming damage, or acquisition. Its random stream differs from the reference experiments. Its predictions are separate from the recorded outcomes.
- **Test generalization** by withholding entire encounters. The two observation windows at wave 1300 describe the same setup. Frames from one fight are correlated. Report both clears and censored observations, plus sensitivity to assumptions, before comparing policies.
- Game code, assets, saves, local readers and executable game components are excluded. No connection to Steam or the game is made at runtime. This project is independent of [Optima Arch and Slotbound](https://store.steampowered.com/app/4459590/Slotbound/).
