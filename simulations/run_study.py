"""Sweep backoff factors, then validate each candidate using independent trials."""

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal
from hashlib import blake2b
from itertools import product
from math import sqrt
from pathlib import Path
from statistics import fmean, stdev

from backoff import NOMINAL, PROTOCOLS, Timing, persistent_slots, simulate
from model import appendix_counter, benchmark

HERE = Path(__file__).resolve().parent
INPUTS = HERE.parent / "reproduction" / "inputs"


def paper_values():
    # Only for overlays and evaluation. No values influence grid selection.
    result = {}
    with (INPUTS / "table3.csv").open() as f:
        for row in csv.DictReader(f):
            for protocol in PROTOCOLS:
                result[int(row["N"]), protocol] = {"paper": float(row[protocol])}
    with (INPUTS / "figures.csv").open() as f:
        for row in csv.DictReader(f):
            if row["figure"] in ("20", "21"):
                key = "measured" if row["series"] == "experiment" else "figure"
                result[int(row["N"]), row["protocol"]][key] = float(row["r"])
    return result


def write_csv(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    k: format(v, ".10g") if isinstance(v, float) else v
                    for k, v in row.items()
                }
            )


def factor_grid(lo, hi, step):
    lo, hi, step = map(lambda x: Decimal(str(x)), (lo, hi, step))
    if lo < 1 or hi < lo or step <= 0:
        raise ValueError("Require 1 <= min-r <= max-r and step > 0")
    grid = [float(lo + i * step) for i in range(int((hi - lo) / step) + 1)]
    if grid[-1] < float(hi):
        grid.append(float(hi))
    return grid


def trial_seed(seed, phase, n, protocol, r, repeat):
    # Stable across process counts, sweep order and subsets of the station range.
    key = f"{seed}/{phase}/{n}/{protocol}/{r!r}/{repeat}"
    return int.from_bytes(blake2b(key.encode(), digest_size=8).digest(), "big")


def persistent_trial(job):
    n, protocol, model, repeat, args = job
    seed = trial_seed(args.seed, "persistent", n, protocol, model["revised_r"], repeat)
    trial = persistent_slots(
        n, model["revised_b"], slots=args.slots, seed=seed, timing=args.timing
    )
    return dict(
        n=n,
        protocol=protocol,
        repeat=repeat,
        seed=seed,
        r=model["revised_r"],
        mean_draw=model["revised_b"],
        **trial,
    )


def evaluate(job):
    n, protocol, r, phase, args = job
    trials = []
    for repeat in range(args.repeats):
        seed = trial_seed(args.seed, phase, n, protocol, r, repeat)
        counts = simulate(
            n,
            protocol,
            r,
            seed=seed,
            warmup=args.warmup,
            events=args.events if phase == "sweep" else args.check_events,
        )
        trials.append(
            dict(
                n=n,
                protocol=protocol,
                r=r,
                repeat=repeat,
                seed=seed,
                idle=counts.idle,
                successes=counts.successes,
                collisions=counts.collisions,
                attempts=counts.attempts,
                drops=counts.drops,
                **counts.metrics(args.timing),
            )
        )
    # Average ratios across independently initialized runs of equal event count.
    stats = {k: fmean(t[k] for t in trials) for k in counts.metrics(args.timing)}
    se = stdev(t["mbps"] for t in trials) / sqrt(len(trials))
    stats["appendix_slot"] = appendix_counter(protocol, r, stats["p_collision_slot"])
    stats["appendix_attempt"] = appendix_counter(
        protocol, r, stats["q_collision_attempt"]
    )
    return dict(n=n, protocol=protocol, r=r, mbps_se=se, **stats), trials


def run(args):
    grid = factor_grid(args.min_r, args.max_r, args.step)
    args.out.mkdir(parents=True, exist_ok=True)
    reference = paper_values()
    configs = list(product(sorted(set(args.stations)), args.protocols))
    points = [(n, p, r, "sweep", args) for n, p in configs for r in grid]
    print(
        f"Sweeping {len(points)} configurations with {args.repeats} seeds each",
        flush=True,
    )
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        sweep = [row for row, _ in pool.map(evaluate, points, chunksize=4)]
        write_csv(args.out / "sweep.csv", sweep)
        candidates = {}
        models = {}
        for n, proto in configs:
            rows = [s for s in sweep if (s["n"], s["protocol"]) == (n, proto)]
            best = max(rows, key=lambda x: x["mbps"])
            model = models[n, proto] = benchmark(n, proto, args.timing)
            rs = {"grid": best["r"]}
            # Neighbors get fresh trials too, to expose broad or noisy peaks.
            j = grid.index(best["r"])
            if j:
                rs["below"] = grid[j - 1]
            if j + 1 < len(grid):
                rs["above"] = grid[j + 1]
            study_grid = [
                s
                for s in rows
                if 1.2 <= s["r"] <= 2.6 and abs(10 * s["r"] - round(10 * s["r"])) < 1e-8
            ]
            if study_grid:
                rs["coarse"] = max(study_grid, key=lambda x: x["mbps"])["r"]
            for key in ("literal", "revised", "conditional"):
                rs[key] = model[key + "_r"]
            rs.update(reference.get((n, proto), {}))
            candidates[n, proto] = rs
        jobs = [
            (n, p, r, "check", args)
            for (n, p), rs in candidates.items()
            for r in sorted(set(rs.values()))
        ]
        print(f"Validating {len(jobs)} distinct candidates on fresh seeds", flush=True)
        checked = {}
        raw = []
        for row, trials in pool.map(evaluate, jobs):
            checked[row["n"], row["protocol"], row["r"]] = row
            raw.extend(trials)
        print(
            "Simulating independent attempts using the revised probability", flush=True
        )
        persistent = list(
            pool.map(
                persistent_trial,
                (
                    (n, p, models[n, p], i, args)
                    for n, p in configs
                    for i in range(args.repeats)
                ),
            )
        )
    checks = []
    summary = []
    for (n, p), rs in candidates.items():
        best = checked[n, p, rs["grid"]]
        for name, r in rs.items():
            row = checked[n, p, r]
            checks.append(
                dict(
                    candidate=name,
                    **row,
                    difference_from_grid_mbps=row["mbps"] - best["mbps"],
                )
            )
        s = dict(n=n, protocol=p, **models[n, p])
        runs = [t for t in persistent if (t["n"], t["protocol"]) == (n, p)]
        s["persistent_pt"] = fmean(t["p_observed"] for t in runs)
        s["persistent_mbps"] = fmean(t["mbps"] for t in runs)
        s["persistent_se"] = stdev(t["mbps"] for t in runs) / sqrt(len(runs))
        test = checked[n, p, rs["revised"]]
        for metric in ("mean_counter", "p_from_counter", "p_eligible", "p_global"):
            s["sim_" + metric] = test[metric]
        for name in (
            "grid",
            "coarse",
            "literal",
            "revised",
            "conditional",
            "paper",
            "figure",
            "measured",
        ):
            r = rs.get(name)
            row = checked.get((n, p, r), {})
            s[name + "_r"] = r
            s[name + "_mbps"] = row.get("mbps")
            s[name + "_se"] = row.get("mbps_se")
        summary.append(s)
        print(
            f"{n:2} {p:8} r={best['r']:.4f}   {best['mbps']:.3f} +/- {best['mbps_se']:.3f} Mb/s (SE)"
        )
    write_csv(args.out / "peaks.csv", summary)
    write_csv(args.out / "checks.csv", checks)
    write_csv(args.out / "replicates.csv", raw)
    write_csv(args.out / "persistent.csv", persistent)
    write_csv(
        args.out / "settings.csv",
        [
            dict(
                stations=" ".join(map(str, sorted(set(args.stations)))),
                protocols=" ".join(args.protocols),
                min_r=args.min_r,
                max_r=args.max_r,
                step=args.step,
                repeats=args.repeats,
                events=args.events,
                check_events=args.check_events,
                slots=args.slots,
                warmup=args.warmup,
                seed=args.seed,
                **vars(args.timing),
            )
        ],
    )


def parse_args():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    ap.add_argument("--stations", nargs="+", type=int, default=list(range(2, 13)))
    ap.add_argument(
        "--protocols", nargs="+", choices=PROTOCOLS, default=list(PROTOCOLS)
    )
    ap.add_argument("--min-r", type=float, default=1.0)
    ap.add_argument("--max-r", type=float, default=2.6)
    ap.add_argument("--step", type=float, default=0.02)
    ap.add_argument(
        "--events", type=int, default=20000, help="busy slots per sweep trial"
    )
    ap.add_argument(
        "--warmup", type=int, default=2000, help="busy slots discarded per trial"
    )
    ap.add_argument(
        "--check-events",
        type=int,
        default=80000,
        help="busy slots per confirmation trial",
    )
    ap.add_argument("--repeats", type=int, default=5)
    ap.add_argument(
        "--slots",
        type=int,
        default=200000,
        help="global slots per independent-attempt trial",
    )
    ap.add_argument("--seed", type=int, default=20261229)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=HERE / "results")
    for name, default in vars(NOMINAL).items():
        ap.add_argument(
            "--" + name.replace("_", "-"), type=type(default), default=default
        )
    args = ap.parse_args()
    if (
        min(args.stations) < 2
        or min(args.events, args.check_events, args.workers, args.slots) < 1
        or args.warmup < 0
        or args.repeats < 2
    ):
        ap.error(
            "Require N >= 2, positive events and workers, nonnegative warmup and >= 2 repeats"
        )
    args.timing = Timing(**{name: getattr(args, name) for name in vars(NOMINAL)})
    return args


if __name__ == "__main__":
    run(parse_args())
