# Multi-target squad experiments

[The squad model](squad.py) compares two teams on the same synthetic enemy schedule. It estimates how positions, range, cooldowns, burst damage and survival interact. It runs entirely in Python using public numeric inputs and original simulation rules. It cannot reproduce the original engine, establish a maximum wave or submit a score.

## Try a comparison

Run the self-contained tests from this directory.

```sh
python3 -m unittest -v test_squad
```

This example uses a minimal inline catalog and two copies of one unit. Change only the carrier of Soul Split, keeping Transfer and positions fixed.

```python
from squad import compare

catalog = {"units": [
    dict(id="A50a3", name="Seraph", rank=3, grade="prism", hp=280, atk=84,
         aspd=1.5, distance=150, faction="celestial", slots=5, skill="Celestial Return")
]}

def team(carrier):
    return [
        dict(id="A50a3", level=250, x=x, y=202, marks={
            "transfer": 5, "earthquake": 5, "timeless": 5,
            "soul_split" if seat == carrier else "bash": 5,
        })
        for seat, x in enumerate((390, 270), 1)
    ]

report = compare(dict(a=team(1), b=team(2), mode="pack", seed=53, count=5,
                      limit=90, enemies=10, hp=7500, atk=80, spawn=0.5,
                      range=90), catalog)
for side in ("a", "b"):
    result = report[side]
    print(side, result["wins"], result["losses"], result["timeouts"])
    for actor in result["rows"][0]["seats"]:
        print(actor["seat"], actor["triggers"], actor["damage_by_source"])
```

This example clears three of five trials with the front carrier and four with the rear carrier. These five seeds illustrate one assignment comparison and do not establish a general advantage.

For a clean carrier comparison keep the total mark counts and core team unchanged. The swap above moves Bash in the opposite direction, so it tests the assignment of the pair. Follow up by leaving the vacated slots empty to isolate the Soul Split carrier. Compare seeds individually, then repeat on new seeds. A strong contributor may rely on a teammate's control or split soul. Its damage share alone does not identify the best carrier.

## Inputs and scenarios

The caller supplies one to eight valid catalog units per team, integer levels, positions and a mapping of mark identifiers to ranks I through V. The caller handles bounds and slot legality. The simulator reads the supplied base values from `catalog["units"]`. The same seed generates enemy positions, speeds and attack phases for both teams. Each ally has a deterministic random stream tied to its seat. Moving a unit to another seat may change its draws.

| Mode | Arrival and behavior |
|---|---|
| `pack` | One enemy every `spawn` seconds, beginning at zero. Set `spawn=0` for a simultaneous pack. |
| `swarm` | Up to four enemies per arrival, with higher movement speed. |
| `ranged` | Staggered arrivals. Enemy reach has a floor of 145 and movement is slower. |
| `judgment` | Staggered arrivals. Every third enemy starting with the first has a periodic area attack. |
| `boss` | One enemy regardless of the requested count. Has an area attack, reduced durations for some controls and immunity to Execute, launch and knockback. |

The `hp`, `atk` and `range` inputs describe **each enemy**. There is no automatic wave scaling. The strongest initial Majesty modifies each arriving enemy for the full trial. Its reduction is excluded from credited damage. Per-mode speeds, attack timing, lane spacing and the area attack are synthetic assumptions.

## How a trial works

Each 0.2-second step processes arrivals, delayed events, poison, allies in seat order and then enemies. A unit approaches the nearest available target in two dimensions and tends to stay on a target already in reach. Melee, cavalry and ranged units use different movement speeds. There is no collision, projectile flight or interception. The basic attack clock allows at most five attacks per second. A bonus attack from Two Faced Card is independent of that clock. Short effects are rounded by the step clock.

For absorption level L, let G = min(L,30) − 1 + 0.5 × max(L−30,0). Set S = min(L,30) − 1 + 0.5 × min(170,max(L−30,0)) + 0.1 × max(L−200,0). The model multiplies base HP, attack and attack speed by 1+0.015G, 1+0.01G and 1+0.005S respectively. These are growth inputs. The model places no economy or acquisition cost on a higher level.

The multiplier M grows by 6% per battle second after 60 seconds, with a ceiling of 10⁹. It affects ordinary damage on both sides. Healing is halved after 60 seconds. Earthquake's direct component and the poison tick use separate damage paths. Floating-point subtraction is compensated for small hits against very large HP pools. Displayed HP can remain unchanged until hits accumulate.

### Effects and limits

- **Transfer and Soul Split.** Split places a stationary target point behind a living enemy. It shares the body's HP and never counts as another enemy. Transfer considers the closest eligible points, including other living bodies, within distance 36. A moving body can separate from its soul. The model applies M to the primary hit and again to the fraction transferred. Secondary transfers cannot recurse. This is a hypothesis motivated by [single-hit and paired observations](public_model.md). The artificial enemies lack the specific mitigation in those probes. A fixed 0.18 multiplier would be inappropriate here.
- **Class skills.** The current model has 125 reduced profiles covering all named skill forms in this catalog, including passives. The other 30 forms have no named skill. For the supplied catalog, skills without profiles appear by unit ID in `notes`. Those units keep their normal attacks and marks. Most timed abilities start ready in range and use individual cooldowns. Most combine hits into one amount with a short recovery. Healing fields and rays use six delayed pulses. Counter Stance, Seraph rescue and some defensive effects have dedicated approximations. Missing secondary effects include summon AI, exact skill copying, bleed, projectile consumption, chained targeting, detailed cast interruptions and animation timing.
- **Control.** Timeless pauses ordinary enemies and noncarriers. Carriers keep attacking, with immediate damage settlement. Stuns use the later expiry without additive stacking. Fear approximates lost action time. The model omits the full engine's timing interactions and resistances.
- **Meteor.** The model uses the caster's maximum HP at trigger time. Below 500 HP it targets up to two enemies within radius 50. At 500–999 it targets three within 75. At 1000 or above it targets four within 100. This differs from the reported rank I tooltip of up to three enemies. The delayed impact uses the original impact point and can miss moving enemies. The model does not independently validate the tooltip.
- **Poison.** The early-wave percentage applies without a deep-wave adjustment because these synthetic encounters have no wave number. This may significantly overstate its value against late enemies.
- **Summons and survival.** Shadow Clone and Overlord multiply owner output. Colossus adds periodic hits. These proxies lack autonomous triggers, separate HP, blocking and persistence across waves. Enlarge grants shielding. Undying Soul can make reduced basic attacks while another ally lives or awaits revival. Only living bodies count as survivors. Revival, self-destruction and rescue use simplified ordering.
- **Other mechanics.** The model provides a reduced effect for each of 33 mark IDs. A selectable mark does not establish normal availability or its opportunity cost. Only Holy healing, the Abyss retaliation window and Arcane skill damage have faction proxies. Other synergies, awakening, traits, items, recruitment, gold, base HP, map rules, persistent progression and ranking are outside this model. The returned `notes` call out limits relevant to the selected team.

### Selected class assumptions

These profiles combine reported numeric parameters with synthetic choices. The table spells out choices that can strongly influence a carrier comparison. The parameters describe this model and do not establish real combat outcomes.

| Family | Reduced rules and known gaps |
|---|---|
| M20b | The boar has 75% owner HP and 80% owner ATK. The bear uses 110% and 90%, and taunts within 150 on cast. Recasts heal 35 or 50 before modifiers. Owners retain basic attacks. |
| M30b | The fire spirit has 100 or 170 HP and 12 or 18 ATK. Speed is 60 or 55, reach 50 or 55 and attack rate 0.7 or 0.8 per second. Recasts burst within 50 for 70% or 110% of owner power against two or three targets. Burn is omitted. |
| M50b | Three undead initially, up to two replacements per cast, with three active at most. Both forms use a placeholder 20% owner HP and ATK per body. The actual rosters, including the advanced summon table, are unavailable. This assumption can dominate comparisons. |
| M50a | Echo first becomes available after two seconds. Over five seconds, it copies one ally's primary damage coefficient at half power. The advanced profile copies two distinct allies over six seconds at 80% of the mirror's attack. Both fire instantly on the original target, omitting support, extra targets, channels and recursive copies. |
| H30b | One charge per personal kill or six basic hits against a boss. Four charges give the party 15% or 25% attack speed for four seconds. The advanced version also gives 30% movement speed. Only the stronger bonus applies during overlap. |
| H40b | The model stores 30% or 35% of direct HP lost by party seats over four or five seconds. Assumed caps are 3 × min(150, ATK) and 4 × ATK. The pool is shared equally among the two or three lowest HP fractions with missing HP. The advanced version also strikes the highest current HP enemy within 260 for half the pool after 0.75 seconds. |
| J10 | An assumed fair coin selects a redirect of the target's next basic onto the nearest other foe, or a random teammate's immediate basic against a foe in reach. Missing targets can waste the effect. The teammate's hit uses base grown ATK and can trigger marks. |
| M40a | Rays start at 0.4 s and repeat every 0.5 s in six pulses. Single beam coefficients are 40/40/80/80/120/120%. The advanced form distributes three beams cyclically over the nearest one to three foes each pulse at 20/20/35/35/55/55% per beam. |
| S50a and D50a | Arsenal suppresses normal attacks for four or five seconds, adding up to two or three 100% spears on other allies' active casts. Judgment's damage sequence resets on switching targets. Cast reach is 170/180 or 150/160 respectively. |

Class companions have their own HP, walk toward the nearest foe and swing after the party acts. The boar, bear and placeholder undead use speed 42, reach 50 and one attack per second. Companions cannot inherit marks, survive their owner's death or keep a team alive alone. Their attacks credit their owner's damage under the companion name. Their hits taken appear in `companion_hit` events under the owner's seat label and are excluded from the owner's `damage_taken`. Companion healing counts as healing by its caster.

The rank tables use 2/2.5/3/4/5 seconds for Poison before boss reduction, a constant 15% proc chance for Enlarge and 8/10/12/14/16 seconds for the Revival attack bonus. These values do not settle ordering or deep-wave balance.

## Reading trigger and damage reports

Each side contains `wins`, `losses`, `timeouts`, `mean_clear`, `mean_damage`, `mean_survivors`, `mean_kills`, `rows`, `traces`, `events` and `events_total`. Average clear time includes wins only and is null if none finish. Damage excludes overkill and includes all enemy bodies. Timeouts are unresolved. Traces use the first seed and record [seconds, living allies, active enemies, fraction of total enemy HP remaining]. The denominator includes future arrivals. Defeating the current pack does not imply victory while spawns remain.

Each seed row contains `seed`, `outcome`, `seconds`, `kills`, `survivors`, `damage` and `seats`. Every seat reports its one-based `seat`, class `id`, `attack_type`, `attacks`, `casts`, `damage`, `damage_taken`, `healing`, `triggers` and `damage_by_source`.

- Active casts count once per activation, including support. Passive activations use trigger counters. Healing credits the source only for restored HP. Revived HP and shields do not count as healing.
- `basic` includes folded bonuses such as Volley, Brace and active clone output. `attack_type` classifies reach at least 100 as projectile. The simulator does not track a projectile in flight. `skill` covers ordinary active hits. Some effects have dedicated keys such as `ray`, `counter`, `meteor` and `earthquake`.
- `transfer_soul` credits damage routed through the split point to its body. `transfer_nearby` credits damage to other bodies. Both credit the Transfer attacker, who may differ from the Soul Split carrier. The `transfer` counter counts activations with candidates. The two subcounters count chosen targets. They overlap and should not be added to the activation count.
- Trigger counts describe modeled events. A proc can activate and cause no damage. Examples include a missed Meteor and a shield. Continual bonuses may have no trigger count. A missing damage key means zero credited damage for that source.

The first seed logs at most 600 events per side. Compare `events_total` with the returned length to detect truncation. Each event has `time`, `type`, `source`, `target`, `damage` and `healing`. A1 through A8 identify seats, E1 and up identify arrival order. A target can be null. Trigger names start with `trigger_`. Damage events record effective HP loss. Enemy hits also have positive damage, so filter by attacker side before totaling. The per-seat counters cover the entire trial even when the event list is truncated.
