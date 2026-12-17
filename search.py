#!/usr/bin/env python3
"""Search mark allocations in the stage-six surrogate. Standard library plus env.py."""
import argparse
import csv
import itertools
import math
import statistics as st
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional

from env import Build, HP, IceEnv, rollout


@dataclass(frozen=True)
class Scenario:
    wave: int = 1000
    limit: float = 450.0
    proximity: float = 1.0
    exposure_budget: Optional[float] = None

    def __post_init__(self):
        IceEnv(**asdict(self))  # Use the same validation as the environment.


def fixed(build):
    """Return a fixed pre-battle policy."""
    return lambda observation: build


def candidates(transfers=(0, 4, 8), pair_cap=15):
    """Enumerate transfer counts with seven slots shared by soul split and bash."""
    if type(pair_cap) is not int or not 0 <= pair_cap <= 15:
        raise ValueError("pair_cap must be an integer in [0, 15]")
    for t in sorted(set(transfers)):
        if type(t) is not int or not 0 <= t <= 8:
            raise ValueError("transfer counts must be integers in [0, 8]")
        for s in range(8):
            if t + s <= pair_cap:
                yield Build(transfer=t, soul_split=s, bash=7-s)


def evaluate(policy, scenario, seeds, *, pair_cap=15):
    """A policy sees the initial observation and scenario without the RNG stream."""
    context = asdict(scenario)

    def choose(initial):
        action = policy({**initial, **context, "pair_cap": pair_cap})
        if not isinstance(action, Build):
            raise TypeError("policy must return env.Build")
        if action.transfer + action.soul_split > pair_cap:
            raise ValueError("policy exceeds pair_cap")
        return action

    return [rollout(choose, seed, **context) for seed in seeds]


def summarize(rows):
    cleared = [r["seconds"] for r in rows if r["status"] == "clear"]
    return dict(n=len(rows), clear=len(cleared),
                censored=sum(r["status"] == "censored" for r in rows),
                stopped=sum(r["status"] == "stress_stop" for r in rows),
                clear_seconds=st.mean(cleared) if cleared else None,
                reward=st.mean(r["reward"] for r in rows),
                exposure=st.mean(r["exposed_seconds"] for r in rows),
                progress=st.mean(1-r["hp_fraction"] for r in rows))


def rank(arm):
    # Prioritize clears. Break exact ties by total pair cost, then soul count.
    stats, build = arm["stats"], arm["build"]
    return (stats["clear"], stats["reward"], -stats["exposure"],
            -(build.transfer + build.soul_split), -build.soul_split)


def label(build):
    return f"T{build.transfer}_S{build.soul_split}_B{build.bash}"


def run(scenario, train_seeds, test_seeds, *, transfers=(0, 4, 8), pair_cap=15,
        policies=None):
    """Select on training seeds before comparing policies on held-out seeds."""
    tr, te = tuple(train_seeds), tuple(test_seeds)
    if not tr or not te or len(set(tr + te)) != len(tr) + len(te):
        raise ValueError("training and holdout seeds must be nonempty, unique and disjoint")
    pool = list(candidates(transfers, pair_cap))
    if not pool:
        raise ValueError("empty search grid")
    training = []
    for build in pool:
        rows = evaluate(fixed(build), scenario, tr, pair_cap=pair_cap)
        training.append(dict(name=label(build), build=build, rows=rows, stats=summarize(rows)))
    training.sort(key=rank, reverse=True)
    selected = training[0]["build"]
    # Under a resource limit, prioritize two soul users on the reference team.
    s = min(2, pair_cap)
    reference = Build(transfer=min(8, pair_cap-s), soul_split=s, bash=7-s)
    choices = {"reference": fixed(reference), "selected": fixed(selected)}
    for name, policy in (policies or {}).items():
        if name in choices:
            raise ValueError("policy name must be unique")
        choices[name] = policy
    held = {}
    for name, policy in choices.items():
        rows = evaluate(policy, scenario, te, pair_cap=pair_cap)
        stats = summarize(rows)
        if name == "reference":
            baseline = rows
        gains = [a["reward"] - b["reward"] for a, b in zip(rows, baseline)]
        stats.update(delta_reward=st.mean(gains),
                     better=sum(g > 0 for g in gains), worse=sum(g < 0 for g in gains))
        held[name] = dict(rows=rows, stats=stats)
    return dict(scenario=asdict(scenario), pair_cap=pair_cap, train=training, holdout=held,
                selected=selected, reference=reference)


def records(result):
    """One row per scenario, policy and seed. Paired deltas apply only to held-out rows."""
    common = dict(result["scenario"], pair_cap=result["pair_cap"])
    base = {r["seed"]: r for r in result["holdout"]["reference"]["rows"]}

    def record(row, split, name, position):
        ref = base.get(row["seed"])
        return dict(common, partition=split, policy=name, train_rank=position,
                    seed=row["seed"], **row["build"], status=row["status"],
                    seconds=row["seconds"], reward=row["reward"],
                    delta_reward=row["reward"]-ref["reward"] if ref else None,
                    progress=1-row["hp_fraction"], pending_fraction=row["pending_fraction"],
                    exposed_seconds=row["exposed_seconds"], near_seconds=row["near_seconds"])

    for i, arm in enumerate(result["train"], start=1):
        for row in arm["rows"]:
            yield record(row, "train", arm["name"], i)
    for name, arm in result["holdout"].items():
        for row in arm["rows"]:
            yield record(row, "holdout", name, None)


def write_csv(stream, results):
    writer = None
    for res in results:
        for row in records(res):
            if writer is None:
                writer = csv.DictWriter(stream, fieldnames=list(row))
                writer.writeheader()
            writer.writerow(row)


def report(result, out):
    c = result["scenario"]
    level = c["exposure_budget"] if c["exposure_budget"] is not None else "off"
    print(f"\nW{c['wave']}  limit {c['limit']:g}  proximity {c['proximity']:g}  exposure budget {level}"
          f"  candidates {len(result['train'])}  train pick {label(result['selected'])}"
          f"  reference {label(result['reference'])}", file=out)
    for name, arm in result["holdout"].items():
        z = arm["stats"]
        seconds = "n/a" if z["clear_seconds"] is None else f"{z['clear_seconds']:.3f}"
        print(f"  {name}  holdout clears {z['clear']}/{z['n']}  censored {z['censored']}  stress stops {z['stopped']}"
              f"  mean clear s {seconds}  mean exposure s {z['exposure']:.3f}  mean reward {z['reward']:.8f}"
              f"  paired delta {z['delta_reward']:+.8f}  better/worse {z['better']}/{z['worse']}", file=out)


def budget(text):
    if text.lower() == "off":
        return None
    value = float(text)
    if not math.isfinite(value) or not 0 < value <= 1200:
        raise argparse.ArgumentTypeError("budget must be off or in (0, 1200]")
    return value


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--wave", type=int, choices=sorted(HP), default=1000)
    p.add_argument("--limit", type=float, default=450)
    p.add_argument("--proximity", type=float, nargs="+", default=[1., .25])
    p.add_argument("--budget", type=budget, nargs="+", default=[None, 7.], metavar="OFF_OR_SECONDS")
    p.add_argument("--transfers", type=int, nargs="+", default=[0, 4, 8])
    p.add_argument("--pair-cap", type=int, default=15)
    p.add_argument("--train", type=int, default=8, metavar="N")
    p.add_argument("--holdout", type=int, default=8, metavar="N")
    p.add_argument("--train-start", type=int, default=1000)
    p.add_argument("--holdout-start", type=int, default=10000)
    p.add_argument("--csv", metavar="FILE", help="Export one row per seed and policy. Use - to write CSV to stdout")
    args = p.parse_args()
    if args.csv and args.csv != "-" and Path(args.csv).exists():
        p.error("CSV already exists, choose a new file")
    train = range(args.train_start, args.train_start + args.train)
    test = range(args.holdout_start, args.holdout_start + args.holdout)
    out = sys.stderr if args.csv == "-" else sys.stdout
    results = []
    try:
        for prox, cap in itertools.product(dict.fromkeys(args.proximity), dict.fromkeys(args.budget)):
            result = run(Scenario(args.wave, args.limit, prox, cap), train, test,
                         transfers=args.transfers, pair_cap=args.pair_cap)
            results.append(result)
            report(result, out)
        if args.csv == "-":
            write_csv(sys.stdout, results)
        elif args.csv:
            with Path(args.csv).open("x", encoding="utf-8", newline="") as f:
                write_csv(f, results)
    except (ValueError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
