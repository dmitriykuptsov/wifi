"""Case 2. Every station draws a new counter after a success or collision."""

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from math import sqrt
from pathlib import Path
from random import Random
from statistics import fmean, stdev

from backoff import PROTOCOLS, attempt_from_counter, equation7, rules
from model import benchmark
from run_study import HERE, INPUTS, factor_grid, paper_values, trial_seed, write_csv


def fixed_round(n, width):
    """Exact equal-width round statistics for independent uniform draws."""
    if n < 1 or not isinstance(width, int) or width < 2:
        raise ValueError("Need positive N and an integer width of at least 2")
    # E[min B] is the sum of P(min B >= j) over j >= 1.
    idle = sum((j / width) ** n for j in range(1, width))
    # For a tagged draw to win, all other draws must be strictly larger.
    # For that station to attempt, equality is also allowed.
    success = n / width * sum((j / width) ** (n - 1) for j in range(width))
    attempts = n / width * sum((j / width) ** (n - 1) for j in range(1, width + 1))
    return dict(
        width=width,
        mean_draw=(width - 1) / 2,
        mean_min=idle,
        mean_senders=attempts,
        success_per_round=success,
        p_global=attempts / (n * (1 + idle)),
        p_from_draw=attempt_from_counter((width - 1) / 2),
        mbps=equation7(idle, success, 1 - success),
    )


def simulate_redraw(
    n,
    protocol,
    r=1.0,
    *,
    events=20_000,
    warmup=2_000,
    seed=1,
    fixed_width=None,
    draw=None,
):
    """One round consists of the minimum number of idle slots and a busy slot.

    Non-senders keep their retry and penalty state, but discard their counters.
    mean_draw includes discarded draws. Only the minimum completes each round.
    """
    if n < 1 or events < 1 or warmup < 0:
        raise ValueError("Need n >= 1, events >= 1 and warmup >= 0")
    transitions = rules(protocol, r, fixed_width)
    if draw is None:
        draw = Random(seed).randrange
    state = [transitions[0]] * n
    for length in (warmup, events):
        idle = successes = attempts = drops = draw_sum = width_sum = 0
        total_width = sum(rule.width for rule in state)
        for _ in range(length):
            counters = [draw(rule.width) for rule in state]
            first = min(counters)
            idle += first
            draw_sum += sum(counters)
            width_sum += total_width
            senders = counters.count(first)
            attempts += senders
            if senders == 1:
                successes += 1
                i = counters.index(first)
                old = state[i]
                state[i] = transitions[old.on_success]
                total_width += state[i].width - old.width
            else:
                for i, counter in enumerate(counters):
                    if counter == first:
                        old = state[i]
                        drops += old.drop_on_failure
                        state[i] = transitions[old.on_failure]
                        total_width += state[i].width - old.width
        assert total_width == sum(rule.width for rule in state)
    slots = idle + events
    return dict(
        idle=idle,
        successes=successes,
        collisions=events - successes,
        attempts=attempts,
        drops=drops,
        draw_sum=draw_sum,
        width_sum=width_sum,
        mean_width=width_sum / (n * events),
        mean_draw=draw_sum / (n * events),
        mean_min=idle / events,
        mean_senders=attempts / events,
        p_from_draw=attempt_from_counter(draw_sum / (n * events)),
        p_global=attempts / (n * slots),
        p_collision_slot=(events - successes) / slots,
        q_collision_attempt=(attempts - successes) / attempts,
        mbps=equation7(idle, successes, events - successes),
    )


def evaluate(job):
    args, phase, n, protocol, value = job
    samples = []
    for repeat in range(args.repeats):
        seed = trial_seed(args.seed, "redraw-" + phase, n, protocol, value, repeat)
        sample = simulate_redraw(
            n,
            protocol,
            value,
            seed=seed,
            warmup=args.warmup,
            events=args.events if phase == "sweep" else args.check_events,
            fixed_width=value if protocol == "fixed" else None,
        )
        samples.append(dict(**sample, repeat=repeat, seed=seed))
    estimates = {k: fmean(t[k] for t in samples) for k in sample}
    estimates["mbps_se"] = stdev(t["mbps"] for t in samples) / sqrt(args.repeats)
    key = dict(n=n, protocol=protocol)
    key["width" if protocol == "fixed" else "r"] = value
    return dict(**key, **estimates), [dict(**key, **t) for t in samples]


def run(args):
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    paper = paper_values()
    with (INPUTS / "table3.csv").open() as fp:
        widths = {int(row["N"]): float(row["CW_fixed"]) for row in csv.DictReader(fp)}
    grid = factor_grid(1, 2.6, 0.02)
    configs = [(n, p) for n in widths for p in PROTOCOLS]
    sweep_jobs = [(args, "sweep", n, p, r) for n, p in configs for r in grid]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        print(
            f"Case 2 sweep of {len(sweep_jobs)} points with {args.repeats} seeds",
            flush=True,
        )
        sweep = []
        for d, _ in pool.map(evaluate, sweep_jobs, chunksize=3):
            sweep.append(d)
            if len(sweep) % (2 * len(grid)) == 0:
                print(f'Completed N={d["n"]}', flush=True)
        write_csv(out / "sweep.csv", sweep)
        candidates = {}
        jobs = []
        for n, p in configs:
            best = max(
                (d for d in sweep if (d["n"], d["protocol"]) == (n, p)),
                key=lambda d: d["mbps"],
            )
            i = grid.index(best["r"])
            model = benchmark(n, p)
            points = dict(
                grid=best["r"],
                control=1.0,
                literal=model["literal_r"],
                revised=model["revised_r"],
                **paper[n, p],
            )
            if i > 0:
                points["below"] = grid[i - 1]
            if i + 1 < len(grid):
                points["above"] = grid[i + 1]
            candidates[n, p] = points
            jobs.extend((args, "check", n, p, r) for r in sorted(set(points.values())))
        print(f"Checking {len(jobs)} factors on fresh seeds", flush=True)
        checked = {}
        raw = []
        for d, trials in pool.map(evaluate, jobs):
            checked[d["n"], d["protocol"], d["r"]] = d
            raw.extend(trials)
        checks = []
        peaks = []
        for (n, p), points in candidates.items():
            model = benchmark(n, p)
            summary = dict(
                n=n,
                protocol=p,
                model_pt=model["revised_pt"],
                model_b=model["revised_b"],
            )
            for name, r in points.items():
                d = checked[n, p, r]
                checks.append(dict(candidate=name, **d))
                if name not in ("below", "above"):
                    for metric in (
                        "r",
                        "mbps",
                        "mbps_se",
                        "mean_draw",
                        "mean_width",
                        "p_global",
                    ):
                        summary[f"{name}_{metric}"] = d[metric]
            peaks.append(summary)
        write_csv(out / "replicates.csv", raw)
        write_csv(out / "checks.csv", checks)
        write_csv(out / "peaks.csv", peaks)
        exact = {
            n: max((fixed_round(n, w) for w in range(2, 161)), key=lambda t: t["mbps"])
            for n in widths
        }
        print("Validating fixed-window round probabilities", flush=True)
        fixed_jobs = [
            (args, "fixed", n, "fixed", w)
            for n in widths
            for w in sorted({16, round(widths[n]), exact[n]["width"]})
        ]
        fixed = []
        fixed_raw = []
        for d, trials in pool.map(evaluate, fixed_jobs):
            n, w = d["n"], d["width"]
            theory = fixed_round(n, w)
            fixed.append(
                dict(
                    n=n,
                    paper_fixed=widths[n],
                    selected=w == exact[n]["width"],
                    **theory,
                    **{
                        f"sim_{k}": d[k]
                        for k in (
                            "mean_draw",
                            "mean_min",
                            "mean_senders",
                            "p_global",
                            "mbps",
                            "mbps_se",
                        )
                    },
                )
            )
            fixed_raw.extend(trials)
        write_csv(out / "fixed.csv", fixed)
        write_csv(out / "fixed_replicates.csv", fixed_raw)
    write_csv(
        out / "settings.csv",
        [
            dict(
                seed=args.seed,
                repeats=args.repeats,
                events=args.events,
                check_events=args.check_events,
                warmup=args.warmup,
                min_r=grid[0],
                max_r=grid[-1],
                step=0.02,
            )
        ],
    )
    print(f"Wrote Case 2 outputs to {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE / "results" / "redraw")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--seed", type=int, default=20261231)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--events", type=int, default=20_000)
    parser.add_argument("--check-events", type=int, default=80_000)
    parser.add_argument("--warmup", type=int, default=2_000)
    args = parser.parse_args()
    if (
        args.repeats < 2
        or min(args.workers, args.events, args.check_events) < 1
        or args.warmup < 0
    ):
        parser.error(
            "Need at least two seeds, positive workers and events and nonnegative warmup"
        )
    run(args)
