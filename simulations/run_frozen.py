"""Choose Case 1 factors analytically, validate them on new countdown trials."""

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import fmean, stdev

from backoff import NOMINAL, PROTOCOLS, STANDARD_FACTOR, simulate
from frozen_model import predict
from model import benchmark
from run_study import HERE, evaluate, factor_grid, trial_seed, write_csv

COUNTS = range(2, 13)
GRID = factor_grid(1, 2.6, 0.01)
CHECK_EVENTS = 150_000
WARMUP = 4_000
METRICS = (
    "mean_counter",
    "mean_width",
    "p_eligible",
    "p_global",
    "p_idle",
    "p_success",
    "p_collision_slot",
    "q_collision_attempt",
    "mbps",
)


def solve(config):
    n, protocol = config
    if protocol == "fixed":
        return [
            dict(n=n, width=w, **predict(n, "fixed", fixed_width=w))
            for w in range(2, 161)
        ]
    factors = (STANDARD_FACTOR,) if protocol == "standard" else GRID
    return [
        dict(n=n, protocol=protocol, r=r, **predict(n, protocol, r)) for r in factors
    ]


def fixed(n):
    return max(solve((n, "fixed")), key=lambda row: row["mbps"])


def check_fixed(job):
    args, solution = job
    n, width = solution["n"], solution["width"]
    trials = []
    for repeat in range(args.repeats):
        seed = trial_seed(args.seed, "frozen-validation", n, "fixed", width, repeat)
        counts = simulate(
            n,
            "fixed",
            fixed_width=width,
            events=args.check_events,
            warmup=args.warmup,
            seed=seed,
        )
        trials.append(
            dict(
                n=n,
                width=width,
                repeat=repeat,
                seed=seed,
                idle=counts.idle,
                successes=counts.successes,
                collisions=counts.collisions,
                attempts=counts.attempts,
                **counts.metrics(),
            )
        )
    sim = {"sim_" + key: fmean(t[key] for t in trials) for key in METRICS}
    sim["sim_se"] = stdev(t["mbps"] for t in trials) / len(trials) ** 0.5
    return dict(**solution, **sim), trials


def read(folder, name):
    with (folder / f"{name}.csv").open() as fp:
        return list(csv.DictReader(fp))


def compare(out, reference, sweep, choices, checked):
    """Use the existing refined sweep for comparisons only after selecting r."""
    config = read(reference, "settings")[0]
    if any(float(config[k]) != v for k, v in vars(NOMINAL).items()):
        raise ValueError("Use the refined countdown sweep with Table 2 timings")
    ref = {(int(d["n"]), d["protocol"]): d for d in read(reference, "peaks")}
    ref_sweep = {
        (int(d["n"]), d["protocol"], float(d["r"])): d for d in read(reference, "sweep")
    }
    ref_checks = {
        (int(d["n"]), d["protocol"]): d
        for d in read(reference, "checks")
        if d["candidate"] == "revised"
    }
    summary = []
    old_points = []
    errors = []
    for config, selected in choices.items():
        n, protocol = config
        trial = checked[config]
        previous = ref[config]
        old_model = benchmark(n, protocol)
        new_at_old = predict(n, protocol, old_model["revised_r"])
        sim_at_old = ref_checks[config]
        assert abs(float(sim_at_old["r"]) - old_model["revised_r"]) < 1e-8
        old_points.append(
            dict(
                n=n,
                protocol=protocol,
                r=old_model["revised_r"],
                original_b=old_model["revised_b"],
                original_pt=old_model["revised_pt"],
                original_mbps=old_model["revised_model_mbps"],
                **new_at_old,
                **{"sim_" + k: float(sim_at_old[k]) for k in METRICS},
            )
        )
        summary.append(
            dict(
                **selected,
                **{"sim_" + k: trial[k] for k in METRICS},
                sim_se=trial["mbps_se"],
                revised_r=old_model["revised_r"],
                revised_sim_mbps=float(previous["revised_mbps"]),
                grid_r=float(previous["grid_r"]),
                grid_sim_mbps=float(previous["grid_mbps"]),
                grid_se=float(previous["grid_se"]),
                table3_r=float(previous["paper_r"]),
                measured_r=float(previous["measured_r"]),
            )
        )
        pairs = [
            (d, ref_sweep[n, protocol, d["r"]])
            for d in sweep[config]
            if (n, protocol, d["r"]) in ref_sweep
        ]
        if not pairs:
            raise ValueError("Missing reference grid")
        row = dict(n=n, protocol=protocol, points=len(pairs))
        for key in METRICS:
            diff = [abs(d[key] - float(v[key])) for d, v in pairs]
            row["mae_" + key] = fmean(diff)
            row["max_" + key] = max(diff)
        errors.append(row)
        print(
            f"{n:2d} {protocol:8s} r={selected['r']:.2f} grid={previous['grid_r']} "
            f"predicted={selected['mbps']:.3f} observed={trial['mbps']:.3f}"
        )
    write_csv(out / "peaks.csv", summary)
    write_csv(out / "at_revised.csv", old_points)
    write_csv(out / "errors.csv", errors)


def run(args):
    args.timing = NOMINAL
    out = args.out
    out.mkdir(exist_ok=True, parents=True)
    configs = [(n, p) for n in COUNTS for p in PROTOCOLS]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        print(f"Solving {len(configs)*len(GRID)} Case 1 settings", flush=True)
        sweep = dict(zip(configs, pool.map(solve, configs)))
        choices = {
            key: max(rows, key=lambda d: d["mbps"]) for key, rows in sweep.items()
        }
        write_csv(out / "sweep.csv", [d for group in sweep.values() for d in group])
        print(
            "Computing fixed-window optima and validating analytical choices",
            flush=True,
        )
        jobs = [
            (n, p, choices[n, p]["r"], "frozen-validation", args) for n, p in configs
        ]
        checked = {}
        raw = []
        for result, trials in pool.map(evaluate, jobs):
            checked[result["n"], result["protocol"]] = result
            raw.extend(trials)
        write_csv(out / "replicates.csv", raw)
        fixed_choices = list(pool.map(fixed, COUNTS))
        controls, fixed_raw = [], []
        for result, trials in pool.map(check_fixed, [(args, d) for d in fixed_choices]):
            controls.append(result)
            fixed_raw.extend(trials)
        write_csv(out / "fixed.csv", controls)
        write_csv(out / "fixed_replicates.csv", fixed_raw)
    compare(out, args.reference, sweep, choices, checked)
    write_csv(
        out / "settings.csv",
        [
            dict(
                seed=args.seed,
                repeats=args.repeats,
                warmup=args.warmup,
                check_events=args.check_events,
                min_r=GRID[0],
                max_r=GRID[-1],
                step=0.01,
                **vars(NOMINAL),
            )
        ],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--out", type=Path, default=HERE / "results" / "case1")
    parser.add_argument("--reference", type=Path, default=HERE / "results" / "refined")
    parser.add_argument("--seed", type=int, default=20270101)
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--check-events", type=int, default=CHECK_EVENTS)
    parser.add_argument("--warmup", type=int, default=WARMUP)
    args = parser.parse_args()
    if args.repeats < 2 or min(args.workers, args.check_events) < 1 or args.warmup < 0:
        parser.error(
            "Need at least two seeds, positive workers and events and nonnegative warmup"
        )
    run(args)
