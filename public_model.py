#!/usr/bin/env python3
"""Check single-hit, paired and cumulative damage models against seven datasets with the Python standard library."""
import argparse
import json
import math
import statistics as st
from pathlib import Path

START = 60.0             # Assumed onset. No probes before60 seconds
CAP = 1e9                # Hypothesized cap. The five probes alone cannot identify the plateau.
T, S = "transfer", "soul_split"
BOTH, ONLY_T, ONLY_S, NEITHER = (), (S,), (T,), tuple(sorted((T, S)))


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(folder, name):
    text = (folder / name).read_text(encoding="utf-8")
    if name.endswith(".ndjson"):
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    return json.loads(text)


def nearest(x):
    """Round nonnegative numbers to the nearest integer with ties rounded up."""
    return math.floor(x + 0.5)


def probe_model(rows):
    rows = sorted(rows, key=lambda x: x["t"])
    check([x["t"] for x in rows] == [60, 90, 120, 150, 180], "unexpected probe timestamps")
    # Estimate growth from two recorded multipliers, then check observed HP losses.
    gain = (rows[1]["multiplier"] / rows[0]["multiplier"]) ** (1 / 30)
    scale = rows[0]["base"]["damage"] / rows[0]["base"]["input"]
    values = []
    for row in rows:
        t, base, pair = row["t"], row["base"], row[T]
        check(all(base[k] == pair[k] for k in ("t", "input", "before", "distance", "timeOfFork")),
              "probe conditions differ across arms")
        check(base["t"] == t and base["input"] == 10000 and base["distance"] == 10, "unexpected probe conditions")
        for event in (base, pair):
            check(event["before"] - event["after"] == event["damage"], "HP change inconsistent with damage")
        m = gain ** (t - START)
        main = base["damage"]
        extra = pair["damage"] - main
        check(math.isclose(m, row["multiplier"], rel_tol=1e-10), "unexpected multiplier")
        check(math.isclose(extra / main, row["ratio"], rel_tol=1e-10), "extra damage ratio mismatch")
        check(nearest(base["input"] * scale * m) == main, "primary hit model mismatch")
        values.append((t, m, main, extra))

    # Fit the first three probes and test on the last two. Exclude the main hit from extra.
    z = round(st.median(extra / main / m for _, m, main, extra in values[:3]), 2)
    print(f"Single-hit model  growth per second {gain:.9f}  primary factor {scale:.9f}  extra factor {z:.9f}")
    print("sec    main       extra       extra/main       normalized      relative error")
    for t, m, main, extra in values:
        err = (main * m * z - extra) / extra
        print(f"{t:3} {main:9d} {extra:12d} {extra / main:15.9f} {extra / main / m:14.9f}"
              f" {err:+15.8%}  {'fit' if t <= 120 else 'held out'}")

    # Use all five points for a separate identifiability check on this specific grid.
    matches = []
    for a in range(1, 101):
        for b in range(1, 101):
            if all(nearest(nearest(nearest(main * a / 100) * b / 100) * m) == extra
                   for _, m, main, extra in values):
                matches.append(f"{a}% x {b}%")
    print("Exact grid matches after two rounding steps, multiplication by M and rounding  " + ", ".join(matches))
    return gain


def removed(row):
    value = row.get("removed", [])
    return (value,) if isinstance(value, str) else tuple(sorted(value))


def comparable(reference, other, *, same_wave=True, same_seed=True):
    """Allow only stated mark removals and differences in wave, seed or observation limit."""
    c, d = reference["config"], other["config"]
    keys = ["stage", "level", "atk", "hp"]
    if same_wave:
        keys.append("wave")
        check(all(reference[k] == other[k] for k in ("firstMax", "firstAtk", "forces")),
              "starting enemy or forces differ")
    if same_seed:
        keys.append("seed")
    check(all(c[k] == d[k] for k in keys), "experiment settings do not match")
    target = [{**u, "marks": [k for k in u["marks"] if k not in removed(other)]}
              for u in c["team"]]
    check(target == d["team"], "unreported lineup change")


def paired(rows):
    grouped = {}
    for row in rows:
        key = row["config"]["seed"]
        group = grouped.setdefault(key, {})
        check(row["outcome"] == "win" and removed(row) not in group, "missing or duplicate paired sample")
        group[removed(row)] = row
    check(sorted(grouped) == [53, 54, 55], "unexpected paired seeds")
    print("\nWave 200 -  four arms per seed, in battle seconds")
    print("Seed      Both      T only    S only    Neither    Saved    Interaction")
    reports = []
    for seed, group in sorted(grouped.items()):
        check(set(group) == {BOTH, ONLY_T, ONLY_S, NEITHER}, "missing arm")
        for row in group.values():
            comparable(group[BOTH], row)
        all_on, only_t, only_s, neither = (
            group[k]["seconds"] for k in (BOTH, ONLY_T, ONLY_S, NEITHER))
        # Measure the extra time saved by adding transfer when soul split is present.
        effect = (only_s - all_on) - (neither - only_t)
        reports.append((all_on, only_t, only_s, neither, neither - all_on, effect))
        print(f"{seed:4}" + "".join(f"{v:10.4f}" for v in reports[-1]))
    print("Mean" + "".join(f"{st.mean(v):10.4f}" for v in zip(*reports)))
    relative = st.mean(row[4] / row[3] for row in reports)
    print(f"Mean fraction of time saved relative to removing both marks {relative:.6%}")


def area(t, power, gain, cap=CAP):
    """Integrate from zero to t with multiplier exponent power across the constant, rising and plateau phases."""
    check(t >= 0 and power in (1, 2) and gain > 1 and cap >= 1, "invalid integral parameters")
    r = math.log(gain)
    plateau = START + math.log(cap) / r
    duration = max(0.0, min(t, plateau) - START)
    total = min(t, START) + math.expm1(power * r * duration) / (power * r)
    if t > plateau:  # cap may be infinite. Avoid zero times infinity.
        total += (t - plateau) * cap**power
    return total


def damage(t, p, q, gain, cap=CAP):
    return p * area(t, 1, gain, cap) + q * area(t, 2, gain, cap)


def solve(hp, p, q, gain, cap=CAP):
    """Solve for the time when cumulative damage reaches HP under nonnegative rates."""
    check(hp > 0 and p >= 0 and q >= 0 and p + q > 0, "invalid HP or rates")
    lo, hi = 0.0, START
    while damage(hi, p, q, gain, cap) < hp:
        hi *= 2
    for _ in range(70):
        mid = (lo + hi) / 2
        if damage(mid, p, q, gain, cap) < hp:
            lo = mid
        else:
            hi = mid
    check(math.isclose(damage(hi, p, q, gain, cap), hp, rel_tol=1e-9), "inverse solution failed substitution")
    return hi


def trace_check(row):
    """Use visible single-target frames with constant max HP. Ignore empty frames."""
    frames = row["trace"]
    check(all(a["t"] < b["t"] for a, b in zip(frames, frames[1:])), "timestamps must strictly increase")
    check(frames[-1]["t"] == row["seconds"], "final timestamp differs from end time")
    filled = [x for x in frames if x["e"]]
    check(all(len(x["e"]) == 1 and x["e"][0][3] == row["firstMax"] for x in filled),
          "expected one visible enemy with constant max HP")
    marks = []
    for pct in (10, 50, 90):
        t = next((x["t"] for x in filled if x["e"][0][2] <= row["firstMax"] * (1 - pct / 100)), None)
        marks.append(f"{pct}% {t:.4f}" if t is not None else f"{pct}% missing")
    print(f"Wave {row['config']['wave']} -  {len(frames)} samples  first observed damage thresholds  " + "  ".join(marks))


def pressure(folder, gain):
    ice = read(folder, "ice.ndjson")
    controls = read(folder, "ice_control.json")
    replay = read(folder, "ice-replay.json")
    frontier = read(folder, "frontier.json")
    extended = read(folder, "extended.json")
    check(sorted(x["config"]["seed"] for x in ice) == [53, 54, 55], "Wave 1000 has unexpected seeds")
    anchor = next(x for x in ice if x["config"]["seed"] == 53)
    check({k: replay[k] for k in anchor} == anchor, "replay differs from seed 53 summary")
    check(len(controls) == 2 and {removed(x) for x in controls} == {ONLY_T, ONLY_S},
          "Wave 1000 missing single-mark removals")
    check([x["config"]["wave"] for x in frontier] == [1100, 1200, 1300], "unexpected stress-test waves")
    for row in ice + controls + frontier + [extended]:
        check(row["firstMax"] == row["peakMax"] and row["config"]["stage"] == 6, "stage or maximum HP changed")
        check(0 <= row["nearFrames"] <= row["soulFrames"] <= row["ticks"], "inconsistent counts")
        check(row["outcome"] in ("win", "timeout"), "expected wins or timeouts")
        if row["outcome"] == "win":
            check(row["lastHP"] == 0, "unexpected final HP")
    for row in ice:
        comparable(anchor, row, same_seed=False)
        check(row["outcome"] == "win", "calibration group includes an unfinished fight")
    print("\nWave 1000 -  full pair times across three seeds " + ", ".join(f"{x['seconds']:.4f}" for x in ice))
    print(f"Mean {st.mean(x['seconds'] for x in ice):.4f}  Seed 53 paired comparison")
    rates = []
    for x in controls:
        comparable(anchor, x)
        check(x["outcome"] == "timeout", "expected unfinished single-removal run")
        cutoff = x["seconds"]
        loss = x["firstMax"] - x["lastHP"]
        rates.append(loss / area(cutoff, 1, gain))
        print(f"Removed {x['removed']:10}  cutoff {cutoff:.4f}  damage fraction {loss / x['firstMax']:.9%}"
              f"  elapsed beyond paired clear by {cutoff - anchor['seconds']:.4f} seconds, still unfinished")
    # Estimate first-order rates from removals and second-order rates from complete builds.
    p = st.mean(rates)

    def infer_q(row):
        t = row["seconds"]
        loss = row["firstMax"] - row["lastHP"]
        return (loss - p * area(t, 1, gain)) / area(t, 2, gain)

    qs = [infer_q(x) for x in ice]
    q = st.median(qs)
    print("\nCumulative model  first-order p and second-order q are effective rates")
    print(f"Assumed cap {CAP:.0e}  reached at {START + math.log(CAP) / math.log(gain):.6f}")
    print("Single removals imply p  " + ", ".join(f"{x:.6f}" for x in rates))
    print("Complete builds imply q  " + ", ".join(f"{x:.6f}" for x in qs))
    print(f"p mean {p:.6f}  q median {q:.6f}  q/p {q / p:.9f}")
    # 1300 short and extended samples share a seed and build. Count a single clear.
    short = frontier[-1]
    comparable(short, extended)
    check(short["outcome"] == "timeout" and extended["outcome"] == "win", "unexpected extended sample outcome")
    print("Wave   Capped s    Uncapped s      Observed s    Error s    Error rate")
    for row in frontier[:-1] + [extended]:
        comparable(anchor, row, same_wave=False)
        check(row["outcome"] == "win", "time validation requires completed samples")
        target, observed = row["firstMax"], row["seconds"]
        estimate = solve(target, p, q, gain)
        uncapped = solve(target, p, q, gain, math.inf)
        err = estimate - observed
        print(f"{row['config']['wave']:4} {estimate:12.4f} {uncapped:12.4f} {observed:11.4f}"
              f" {err:+13.4f} {err / observed:+13.6%}")
    h, t = short["firstMax"], short["seconds"]
    print(f"Wave 1300 cutoff {t:.4f}  estimated damage fraction {damage(t, p, q, gain) / h:.8%}"
          f"  observed damage fraction {1 - short['lastHP'] / h:.8%}")
    local_q = infer_q(short)
    local_t = solve(h, p, local_q, gain)
    print(f"Cutoff estimate of q {local_q:.6f}  estimated total seconds {local_t:.4f}"
          f"  error against extended sample {local_t - extended['seconds']:+.4f} sec")
    trace_check(replay)
    trace_check(extended)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path(__file__).resolve().parent / "data",
                        help="Directory containing seven samples, defaulting to the adjacent data directory")
    folder = parser.parse_args().data
    gain = probe_model(read(folder, "probe.json"))
    paired(read(folder, "interaction.json"))
    pressure(folder, gain)
    print("\nChecks complete. This analysis uses recorded samples and generates no new battles.")


if __name__ == "__main__":
    main()
