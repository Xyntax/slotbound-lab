# Inspect a complete battle report

Run `python3 sandbox.py` and open the URL ending in `/engine`. The default page is a replay viewer. It accepts exported JSON files locally in the browser. The [included sample](data/battle.json) starts from a custom roster on Stage 6, wave 93, at seed 53. It has no player save data. Its 1,224 updates cover 19.38 combat seconds, with 205 position samples and 328 counter or state events. The underlying local experiment used selected battle modules from v1.0.4 (2), Steam build 27012123.

Use **Play** or the scrubber to see movement, HP, projectiles and split souls. Click a timestamp in **Observed events** to seek. The team table and unit CSV prefer settlement values. A cutoff displays a partial live panel. **Report JSON** retains the unrounded counters and recorded events.

## Evidence checks

```sh
python3 audit.py
python3 audit.py report.json
python3 audit.py report.json --observed client.json
```

The audit checks the roster and trace boundaries, sums logged counter deltas when the log is complete and compares eight counters per seat with the module's panel. It reports differences explained by rounding separately. The included example covers 64 fields. These checks establish internal consistency only.

To compare an independent client observation, supply `build`, `stage`, `wave` and any measured `outcome` (win or loss), `seconds`, `deaths` or `seats`. Every observed seat needs its one-based `seat`, unit `id` and whichever counters were visible. Omit missing fields. The audit compares only supplied fields and rejects different encounter IDs. Verify the team, placement, unlocks, equipment, enemy forces and timing basis separately. Equal summary numbers alone cannot establish identical combat.

## Optional adapter interface

The repository includes a client and a protocol for an independently supplied Python adapter. It excludes the installed game's runtime, data reader, software, graphics, and saved formations. A public checkout cannot start the original game's combat modules. With no adapter, the Battle tab is read-only and `model="engine"` requests fail. [Squad lab](squad.md) is available for new synthetic trials.

Only select a trusted local Python program. The program runs with your normal permissions. Its path is a startup option and cannot be set through JSON or HTTP.

```sh
python3 sandbox.py --engine /path/to/adapter.py
python3 experiments.py --engine /path/to/adapter.py --catalog
python3 experiments.py --engine /path/to/adapter.py --input examples/battles.jsonl
```

The runner sends one JSON object to a fresh process on stdin. The adapter returns one JSON object on stdout. The discovery request is `{"op":"catalog"}`. Return `build`, `choices` keyed by unit ID with `aw` and `defaults` arrays, `aw_names` and optionally a list of available saved entries. The run request contains `op="run"`, `config` and `detail`. The [sample](data/battle.json) is a concrete response. Adapter errors and wall-time limits produce errors without a battle result.

Custom configs accept stage 1–6, wave 1–1500, seed, `rng` (native or compat), `limit` in combat seconds (5–1200), `stride` in updates (1–600) and `team`. Every unit can specify form, level, X (234–394), Y (174–244), imprint ranks and, for eligible forms, `aw` as three ordered IDs. The engine resolves the class skill. The optional saved mode takes `saved=true`, a stage and run controls. It cannot substitute a team or a wave. Optional `positions` override only the specified seats in memory.

## Reading the output

| Field | Meaning |
|---|---|
| `config.team`, `initial` | Requested inputs and resolved spawn coordinates, starting stats and skill IDs. Map geometry may move a spawn |
| `outcome`, `reason` | Victory and defeat require a callback. A time horizon, update cap or mode exit is unresolved |
| `scoreboard.rows` | Module panel values. Match by seat because display order may depend on damage |
| `telemetry.seats` | High-water counters of original roster objects. Skill and item damage may overlap total damage. Shield loss is separate from HP damage |
| `telemetry.events` | Counter increments by update and state transitions. Multiple hits in one update may merge. Cast starts and cooldown changes do not establish hits |
| `trace` | Each sample has combat time, update number, ally and enemy arrays, split souls and projectile points. A unit row contains x, y, HP, max HP, roster seat or zero, and entity ID. Souls share body HP |
| `traceTruncated`, `telemetry.eventsOmitted` | Sampling and event retention limits. The reference adapter keeps up to 100,000 events and about 60 MB of trajectory samples. The final frame can include scene cleanup |

The reference adapter uses 1/60-second update calls, with combat time read from the module. `native` uses the bundled math generator and combat effects in a fresh isolated state. `compat` uses a substitute random stream and reduced presentation logic. The older boss and group datasets used the earlier compatibility harness. Do not pool seeds across implementations. Random history, GUI launch checks, timing, visuals, progression and external state may differ from a live client. No mode proves equivalence to clicking Start, a campaign clear or leaderboard eligibility.
