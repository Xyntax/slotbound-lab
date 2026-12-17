<p align="center">
  <a href="https://store.steampowered.com/app/4459590/Slotbound/">
    <img src="https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/4459590/9abceb76e4f410fd6cbe4732b0004bdd37f2dcdc/library_hero.jpg" width="100%" alt="Slotbound on Steam · Official artwork by Optima Arch">
  </a>
</p>

<h1 align="center">Slotbound Lab</h1>

<p align="center">
  <strong>English</strong> · <a href="README.zh-CN.md">简体中文</a>
  &nbsp; | &nbsp;
  <a href="#quick-start">Quick&nbsp;start</a> ·
  <a href="#first-experiment">First&nbsp;experiment</a> ·
  <a href="#battle-replay">Battle&nbsp;replay</a> ·
  <a href="#ai-and-batch-experiments">AI &amp; API</a> ·
  <a href="#endless-mode-findings">Findings</a>
</p>

A local **combat simulator and replay viewer** for [Slotbound](https://store.steampowered.com/app/4459590/Slotbound/). Compare formations against the same enemies, trace a damage spike back to its source, or let an AI agent test loadouts in batches.

**Python 3.9+** · Standard library only · Runs offline · [Download ZIP](https://github.com/Xyntax/slotbound-lab/archive/refs/heads/main.zip) · [Player guide](sandbox.md) · [Agent guide](AGENTS.md)

## What you can test

| Feature | Included in this repository | With a separate local battle adapter |
|---|---|---|
| **Units and builds** | [155 unit forms](data/catalog.json), levels 1–50,000, 125 simplified class skill profiles and 33 imprints at ranks I–V | Resolve the form's class skill and choose three awakenings in order for eligible units |
| **Positioning** | Drag 1–8 units per squad or enter X/Y coordinates for each slot | Choose from **6 maps** and **waves 1–1,500**. Compare requested positions with actual spawns |
| **Auto-battles** | Test packs, swarms, ranged enemies, judgment encounters and single bosses in [Squad lab](squad.md) | Run an isolated normal, judgment or boss wave directly, skipping earlier waves |
| **Replay** | Scrub the included [battle report](data/battle.json) or open a local report. Follow movement, HP, projectiles and split souls | Record new battles with a configurable sampling interval, down to one sample per update |
| **Unit statistics** | Inspect damage by source, damage taken, healing, kills, casts and modeled triggers. Export JSON or CSV | Capture panel totals, skill and item damage, HP and shield damage taken, healing, kills and state changes |
| **Automation and saves** | Send [JSON Lines requests](examples/requests.jsonl) to run paired experiments or query recorded trials | Read a pre-battle save without modifying it. Simulate its team and wave. Test temporary position changes in memory |

> [!NOTE]
> The public models approximate combat and run without the game. Starting a custom map and wave, configuring awakenings or reading a save requires a separate adapter, even if you own the game. This repository provides the [client and protocol](battle.md#optional-adapter-interface).

## Quick start

```sh
git clone https://github.com/Xyntax/slotbound-lab.git
cd slotbound-lab
python3 sandbox.py
```

If you downloaded the ZIP, extract it and run `python3 sandbox.py` inside the extracted folder. Open one of the local URLs printed in the terminal. The port is assigned at startup. Press **Ctrl+C** to stop the server.

| Open | Start here |
|---|---|
| **[Squad lab](squad.md)** · `/squad` | Select a preset, choose **Copy A → B**, change one position or imprint in B, then click **Compare squads**. |
| **[Battle lab](battle.md)** · `/engine` | Play the bundled wave 93 simulation. Select a timestamp in **Observed events** to jump to the corresponding sample. |
| **[Boss waves](env.md)** · `/` | Test imprint allocations on eight level-1,000 Seraphs against Stage 6 bosses at waves 1,000, 1,100, 1,200 and 1,300. This model assumes survival by default. |

## First experiment

**How much does Transfer V help a Seraph that already has Soul Split V?**

Both squads have one level-250 Seraph in the same position. Only B adds Transfer V. The synthetic boss has 24,000 HP and zero attack, so this test isolates damage output. Each trial has a 90-second limit.

| Three paired trials · seeds 53–55 | Enemy HP over time · seed 53 |
|:---:|:---:|
| ![Both squads won all three trials. Mean clear times were 50.13 and 43.53 seconds.](docs/images/one-slot-results.png) | ![The dashed orange curve for squad B reaches zero HP before the solid teal curve for squad A.](docs/images/one-slot-curve.png) |

**Both squads cleared 3/3.** Adding Transfer V reduced mean clear time from **50.13 s to 43.53 s** in this scenario. On seed 53, the model credited **3,252.31 damage** to `transfer_soul`, the damage routed through the split soul.

Reproduce it in **Squad lab** with **Import setup** → [`examples/one-slot.json`](examples/one-slot.json) → **Compare squads**, or run the same file from the terminal.

```sh
python3 experiments.py --input examples/one-slot.json
```

Open **Unit diagnostics** to inspect each damage source. Then give the boss some attack power and repeat on fresh seeds to test whether the faster setup also survives.

## Battle replay

![Simulated battle on Stage 6 at 7.695 seconds. Lines trace movement up to sample 82.](docs/images/wave-93.svg)

This diagram plots **sample 82 of 205** from the [included simulation](data/battle.json). Open **Battle lab** and seek to **7.695 s**. Gold dots mark 29 projectile positions and purple rings mark two split souls. Several projectiles overlap.

<details>
<summary><strong>View the replay screen</strong> · Stage 6 · Wave 93 · Seed 53</summary>

![Battle lab showing the sample at update 486, the positions of both sides, the playback controls and HP timeline.](docs/images/battle-replay.png)

Eight level-1,000 Seraphs cleared this custom encounter in **19.38 combat seconds**. The report contains 1,224 updates and 328 events. Seats 2, 5 and 8 requested Y = 209 and spawned at Y = 201. Check `initial` before attributing an outcome to placement.

</details>

Run `python3 audit.py` to compare the recorded counters with the settlement panel. All **64 fields** match in this example. An independent client comparison is still pending. [How to compare a client observation →](battle.md#evidence-checks)

## AI and batch experiments

Use the [agent guide](AGENTS.md) for input limits, validation and examples. Each nonblank input line is one JSON request. The runner returns one line with the same `id`. Keep it running with `python3 experiments.py` or pass a batch file.

```sh
python3 experiments.py --catalog
python3 experiments.py --schema
python3 experiments.py --demo
python3 experiments.py --input examples/requests.jsonl
```

To inspect the first experiment programmatically, request per-unit counters and events.

```python
import json
from pathlib import Path
from experiments import evaluate

request = json.loads(Path("examples/one-slot.json").read_text())
request["detail"] = "trace"
result = evaluate(request)["result"]
seat = result["b"]["rows"][0]["seats"][0]
print(result["paired"])
print(seat["triggers"], seat["damage_by_source"])
```

| `model` | What it returns |
|---|---|
| [`squad`](squad.md) | Fresh synthetic A/B trials for up to 20 paired seeds per request |
| [`ice`](env.md) | A calibrated approximation for four fixed Stage 6 boss encounters |
| [`measured`](comparison.md) | Results from 19 recorded wave 1,000 trials |
| [`waves`](mob_tests.md) | Recorded group fights with repeat observation windows deduplicated by default |
| [`engine`](battle.md) | One new isolated battle through a configured external adapter. A missing adapter returns an error |

Use `summary` to screen candidates, `rows` to inspect individual trials and `trace` for diagnostics. In `squad`, traces cover the first seed and retain up to 600 events per side. A trigger can fire without dealing damage. Skill damage may already be part of the total.

**Compare outcomes before speed.** Keep wins, losses and timeouts separate. The paired time difference is **B − A** across seeds both squads cleared. A negative value favors B. With no shared clears the value is `null`.

<details>
<summary><strong>Run a local adapter or test an IceEnv policy</strong></summary>

Only select an adapter you trust. It runs with your local permissions. See the [protocol](battle.md#optional-adapter-interface) and [example requests](examples/battles.jsonl).

```sh
python3 sandbox.py --engine /path/to/adapter.py
python3 experiments.py --engine /path/to/adapter.py --input examples/battles.jsonl
```

For [IceEnv](env.md), choose a build once per encounter. After `reset(seed)` and `step(build)`, each `step()` advances the simulation by half a second.

```python
from env import Build, rollout

def policy(obs):
    return Build(transfer=8, soul_split=2, timeless=8, earthquake=8, bash=5)

for seed in (53, 54, 55):
    row = rollout(policy, seed=seed, wave=1000, limit=450)
    print(seed, row["status"], row["seconds"], row["exposed_seconds"])
```

Lower `--proximity` to test separation between a target and its soul. Use `--exposure-budget 12` to stop after 12 cumulative seconds without control. This is a hypothetical stress test.

</details>

## Endless mode findings

**The fastest boss build in this sample lost all three wave 995 trials.** Starting at a boss skips the group fights a team would need to survive on the way there.

| Stage 6 · isolated offline trials | Eight Seraphs | Same team with two Volley V |
|---|---:|---:|
| [Wave 995 · group](mob_tests.md) | 0/3 wins | 0/3 wins |
| [Wave 1,000 · boss](comparison.md) | 3/3 wins · 357.89 s mean | 3/3 wins · **352.95 s mean** |
| [Wave 1,300 · boss](data/extended.json) | Seed 53 · 790.99 s | Untested |

At wave 1,000, the Volley variant was fastest on average among six builds that finished all three paired trials. It saved **4.94 s** over baseline. Buildup was faster on seed 54. A seventh build timed out in screening. [See all 19 observations](data/challenger.json).

<details>
<summary><strong>Inspect the builds, damage interaction and time limits</strong></summary>

- **Baseline.** Eight three-star level-1,000 Seraphs, default positions, 1× HP and attack, no items, cores or random traits. All carry Timeless, Earthquake, Transfer and Shadow Clone V. The fifth slot holds Majesty V on seat 1, Soul Split V on seats 2–3 and Bash V on seats 4–8.
- **Variant.** Replace Bash V with Volley V on seats 4 and 5. These recorded alternatives extend beyond the actions available in IceEnv.
- **Damage interaction.** Soul Split creates a nearby target that shares HP with the original. [Single-hit observations](public_model.md) suggest the extra Transfer component grew roughly with the square of the overtime multiplier under the tested conditions. Removing either imprint left over 99.997% boss HP at 450 s on wave 1,000, seed 53.
- **Observation window.** At the 450 s cutoff on wave 1,300, the boss still had 87.98% HP against the baseline. The longer window captured a clear at 790.99 s. Count that seed once. Open [`replay.html`](replay.html) locally for both boss HP curves.

</details>

## Reproducibility

The [offline data](data/) came from selected combat modules for **v1.0.4 (2) · Steam build 27012123** with controlled starting conditions. The replay uses `native` randomness. Earlier boss and group trials used a compatibility harness. Keep these random streams separate, even with matching seed numbers.

Save the commit, model, exact request, seeds, time limit and raw results. Retest on unseen seeds and encounters. Check `traceTruncated` and `telemetry.eventsOmitted` before interpreting absent events. A time cutoff leaves the eventual outcome unknown.

<details>
<summary><strong>Run the analyses and test suite</strong></summary>

```sh
python3 env.py --wave 1000 --seeds 53 54 55
python3 env.py --wave 1300 --limit 1200 --proximity 0.8
python3 env.py --validate data
python3 search.py --csv results.csv
python3 compare_builds.py
python3 public_model.py
python3 audit.py
python3 -m unittest -v env_test experiment_test test_squad test_experiments test_dashboard
```

[Policy search](search.md) · [Recorded lineup comparisons](comparison.md) · [Group encounters](mob_tests.md) · [Damage model](public_model.md) · [Report fields](battle.md#reading-the-output)

</details>

---

Banner art via [Slotbound on Steam](https://store.steampowered.com/app/4459590/Slotbound/) · Optima Arch. Slotbound Lab is an independent project. This repository excludes game code, game assets, saves and local readers. Matching a report internally does not establish live-client equivalence, a complete Endless run, an optimal lineup or a leaderboard result.
