"""Direct Equation (7) comparison with the constant windows in Table 3."""

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from math import floor, sqrt
from pathlib import Path
from statistics import fmean, stdev

from backoff import MIN_WIDTH, simulate
from model import optimal_p
from run_study import HERE, INPUTS, trial_seed, write_csv

# The fixed protocol has the same number of choices on every retry.
# Its grid includes values below 16 to cover the paper's two-station case.
REPEATS = 5
WARMUP = 2000
SEED = 231229
EVENTS = {"search": 15000, "refine": 50000, "confirm": 120000}


def evaluate(job):
    n, w, phase = job
    samples = []
    for repeat in range(REPEATS):
        c = simulate(
            n,
            "fixed",
            fixed_width=w,
            events=EVENTS[phase],
            warmup=WARMUP,
            seed=trial_seed(SEED, phase, n, "fixed", w, repeat),
        )
        assert c.width_sum == w * c.attempts
        samples.append(c.metrics())
    rates = [d["mbps"] for d in samples]
    return dict(
        n=n,
        phase=phase,
        width=w,
        mbps=fmean(rates),
        se=stdev(rates) / sqrt(REPEATS),
        mean_counter=fmean(d["mean_counter"] for d in samples),
        p_eligible=fmean(d["p_eligible"] for d in samples),
        p_global=fmean(d["p_global"] for d in samples),
    )


def run(out, workers):
    with (INPUTS / "table3.csv").open() as fp:
        paper = {int(d["N"]): d for d in csv.DictReader(fp)}
    target = {n: 2 / optimal_p(n) - 1 for n in paper}
    rounded = {n: floor(w + 0.5) for n, w in target.items()}
    reference = {n: floor(float(d["CW_fixed"]) + 0.5) for n, d in paper.items()}
    out.mkdir(exist_ok=True, parents=True)
    all_runs = []

    def batch(phase, widths):
        jobs = [(n, w, phase) for n in paper for w in sorted(set(widths[n]))]
        print(f"{phase}: {len(jobs)} fixed windows, {REPEATS} trials each", flush=True)
        data = list(pool.map(evaluate, jobs, chunksize=3))
        all_runs.extend(data)
        return {n: {d["width"]: d for d in data if d["n"] == n} for n in paper}

    def best(data, n, lower=2):
        return max((w for w in data[n] if w >= lower), key=lambda w: data[n][w]["mbps"])

    with ProcessPoolExecutor(max_workers=workers) as pool:
        coarse = batch("search", {n: range(2, 161) for n in paper})
        # Cover both the best observed integer and the analytical target.
        focused = batch(
            "refine",
            {
                n: range(
                    max(2, min(best(coarse, n), rounded[n]) - 12),
                    max(best(coarse, n), rounded[n], MIN_WIDTH) + 13,
                )
                for n in paper
            },
        )
        selected = {n: best(focused, n) for n in paper}
        limited = {n: best(focused, n, MIN_WIDTH) for n in paper}
        checks = batch(
            "confirm",
            {
                n: [
                    selected[n],
                    limited[n],
                    rounded[n],
                    reference[n],
                    max(2, selected[n] - 1),
                    selected[n] + 1,
                ]
                for n in paper
            },
        )
    rows = []
    for n, d in paper.items():
        opt = checks[n][selected[n]]
        rows.append(
            dict(
                n=n,
                paper_fixed=float(d["CW_fixed"]),
                paper_ecw=float(d["E_CW"]),
                pt_target=optimal_p(n),
                width_target=target[n],
                counter_target=(target[n] - 1) / 2,
                grid_width=selected[n],
                grid_mean_counter=opt["mean_counter"],
                grid_pt_eligible=opt["p_eligible"],
                grid_mbps=opt["mbps"],
                grid_se=opt["se"],
                min16_width=limited[n],
                min16_mbps=checks[n][limited[n]]["mbps"],
                target_integer=rounded[n],
                target_mbps=checks[n][rounded[n]]["mbps"],
                paper_integer=reference[n],
                paper_mbps=checks[n][reference[n]]["mbps"],
            )
        )
        print(
            f"N={n:2}  target={target[n]:6.2f}  selected={selected[n]:3}  rate={opt['mbps']:.3f} Mb/s"
        )
    write_csv(out / "fixed_trials.csv", all_runs)
    write_csv(out / "fixed.csv", rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=HERE / "results")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    run(args.out, args.workers)
