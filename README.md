# Slotbound Lab

An independent Python environment for testing late-game imprint strategies in **Slotbound**. Pick a loadout before battle, simulate automatic combat, and measure how the result changes with seed, proximity and control gaps. No game installation or API key required.

## Run your first experiment

Python 3.9+ and the standard library are enough.

```sh
git clone https://github.com/Xyntax/slotbound-lab.git
cd slotbound-lab
python3 env.py --wave 1000 --seeds 53 54 55
python3 env.py --wave 1300 --limit 1200 --proximity 0.8
python3 env.py --validate data
python3 -m unittest -v env_test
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
- **The public simulator** is a data-calibrated approximation. It models the fixed Seraph lineup on four Stage 6 boss encounters at waves 1000, 1100, 1200 and 1300. It does not simulate every class, movement, items, incoming damage, or acquisition. Its random stream differs from the reference experiments. Its predictions are separate from the recorded outcomes.
- **Test generalization** by withholding entire encounters. The two observation windows at wave 1300 describe the same setup. Frames from one fight are correlated. Report both clears and censored observations, plus sensitivity to assumptions, before comparing policies.
- Game code, assets, saves, local readers and executable game components are excluded. No connection to Steam or the game is made at runtime. This project is independent of [Optima Arch and Slotbound](https://store.steampowered.com/app/4459590/Slotbound/).
