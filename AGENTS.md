# Agent quick start

Run commands in the repository root with Python 3.9 or newer. The portable models require only the standard library. No API key, service or game installation is needed.

```sh
python3 experiments.py --demo
python3 experiments.py --schema
python3 experiments.py --catalog
python3 experiments.py --input examples/requests.jsonl
python3 audit.py
```

For a persistent process, start `python3 experiments.py` once. Send one UTF-8 JSON object per line on stdin. Read one flushed line of stdout for each nonblank line. Retain the input with each result, especially when requesting summaries. An invalid row returns an error and the process continues. Exit status is 1 if any row failed. The input limit is 65,536 characters per line. Duplicate keys and unknown fields are rejected.

## Pick the evidence you need

| model | Type | Use it for |
|---|---|---|
| `squad` | Synthetic | A/B teams, positions, incoming hits, trigger and survival hypotheses |
| `ice` | Calibrated approximation | Four Stage 6 bosses with a fixed 8-Seraph roster and a limited action set |
| `measured` | Recorded offline | Inspect 19 earlier Stage 6 wave 1000 trials, without generating new results |
| `waves` | Recorded offline | Inspect 16 earlier non-boss configurations and three extended windows |
| `engine` | Optional local adapter | One isolated battle on a specified map and wave. Requires an explicitly configured external adapter |

The protocol is version 1. Use `{"id":"run-1","protocol":1,"model":"squad","detail":"rows","config":{}}`. Success returns `protocol`, `id`, `ok:true` and `result`. A failure has `ok:false` and an `error` string. Use `summary` for quick sweeps, `rows` for per-seed metrics and `trace` for detailed diagnostics. Measurements return the available evidence only. A missing backend fails explicitly. Never relabel an approximation as an observed client outcome.

## A controlled position experiment

```python
from copy import deepcopy
from experiments import evaluate, team

a = team("mixed")
b = deepcopy(a)
b[0]["x"] = 275
report = evaluate({
    "id": "front-seat", "model": "squad", "detail": "trace",
    "config": {"a": a, "b": b, "mode": "pack", "count": 4, "seed": 101}
})["result"]
print(report["paired"])
print(report["b"]["rows"][0]["seats"][0])
print(report["b"]["events"][:2])
```

Use `python3 experiments.py --catalog` for IDs, skill labels, mark keys, limits, scenarios and presets. In `squad`, each team is a preset or 1–8 members. A member requires an `id`. Optional fields are `level`, starting `x`, `y` and `marks` mapping keys to ranks 1–5. The unit form determines its innate skill. A missing level uses the form threshold. Imprint capacity depends on the form. The server validates these relationships in addition to the JSON Schema.

- Use `mode` from `pack`, `swarm`, `ranged`, `judgment` or `boss`. Specify enemy count, per-enemy HP and attack, spawn spacing and range as `enemies`, `hp`, `atk`, `spawn` and `range`. Boss mode requires one enemy. The synthetic scenarios have no map or wave equivalent.
- Consecutive seeds start at `seed`. Use `count` up to 20 pairs. Keep incoming schedules identical across A and B. Compare wins, losses and unresolved trials before timing. The signed paired time difference is B minus A, restricted to seeds won by both. It is null for zero paired wins. Different HP totals after Majesty can confound damage comparisons.
- Inspect `rows[i].seats[j]` for attacks, casts, trigger counts, damage by source, damage taken and effective healing. The first seed alone provides traces and up to 600 events per arm. Compare `events_total` with the returned length. Folded effects can lack separate counters. See [squad limitations](squad.md).
- For `ice`, pass `wave`, `seed`, `count`, `limit`, `proximity` from 0 to 1, optional `exposure_budget` and a `build` of holder counts. Soul Split and Bash share seven positions. A stress stop is hypothetical. See [IceEnv](env.md).
- For `measured`, pass an optional array of unique `seeds` from 53, 54 and 55. For `waves`, filter by `wave` and `window`. The default `longest` deduplicates observations of the same team, wave and seed. Use 450 or 1200 for a specific window. Some combinations have no observation.
- For `engine`, see [the adapter contract](battle.md). `python3 audit.py` checks the included sample without an adapter. It does not generate a new fight.

## Reproducibility

Save commit ID, model, exact request, seeds, assumptions, time limit, censoring, diagnostics, warnings and raw rows. Evaluate changes on fresh seeds after choosing a candidate. Model disagreement is a reason to check the corresponding live mechanics. A missed trigger in a finite trial does not demonstrate impossibility.

```sh
python3 -m unittest -v env_test experiment_test test_squad test_experiments test_dashboard
```

The HTTP tests bind an ephemeral IPv4 loopback port. All other tests can run without socket access.
