"""Render the two-protocol comparison using only the study CSVs and Matplotlib."""

import argparse
import csv
from pathlib import Path
from statistics import fmean

import matplotlib as mpl
from matplotlib.backends.backend_pdf import PdfPages
from report_style import INK, TEAL, GRAY, ORANGE, load, label, page, table, style
from case1_report import case1_pages

HERE = Path(__file__).resolve().parent
PROTOCOLS = ("penalty", "rollback")


def probability_page(pdf, targets, checks, number, total):
    """Show the shared Equation (7) target and separate simulation estimates."""
    observed = {
        (row["n"], row["protocol"]): row
        for row in checks
        if row["candidate"] == "revised"
    }
    counts = sorted(targets)
    fig = page("Optimal attempt probability", number, total)
    label(
        fig,
        0.075,
        0.852,
        r"For each station count, $p_t^*$ maximizes Equation (7) under independent attempts. Both protocols"
        "\nshare this target. The markers show how often stations attempted transmission in eligible slots.",
        10.3,
    )
    ax = fig.add_axes([0.15, 0.595, 0.75, 0.153])
    style(ax)
    ax.plot(
        counts,
        [targets[n]["p_target"] for n in counts],
        color=INK,
        lw=1.8,
        marker=".",
        ms=6,
        label=r"Equation (7)  $p_t^*$",
    )
    for proto, color, marker in zip(PROTOCOLS, (TEAL, ORANGE), ("o", "x")):
        ax.plot(
            counts,
            [observed[n, proto]["p_eligible"] for n in counts],
            color=color,
            marker=marker,
            ms=7 if marker == "o" else 4.5,
            mfc="none",
            mew=1.4,
            ls="none",
            label=proto.title() + " simulation",
        )
    ax.set_xticks(counts)
    ax.yaxis.set_major_formatter(mpl.ticker.PercentFormatter(xmax=1, decimals=1))
    ax.set_ylim(bottom=0)
    ax.set(xlabel="Stations, N", ylabel="Attempt probability")
    ax.legend(frameon=False, ncol=3, loc="lower left", bbox_to_anchor=(-0.04, 1.015))
    label(
        fig,
        0.075,
        0.518,
        "Equation (7) optimum and simulated eligible rates",
        12,
        INK,
        "bold",
    )
    rows = []
    for n in counts:
        row = targets[n]
        rows.append(
            [
                str(int(n)),
                f"{row['p_target']:.5f}",
                f"{row['p_target']:.3%}",
                f"{row['revised_pt']:.3%}",
                f"{row['counter_target']:.2f}",
                f"{row['model_mbps']:.3f}",
                *[f"{observed[n,proto]['p_eligible']:.3%}" for proto in PROTOCOLS],
            ]
        )
    table(
        fig,
        0.485,
        [
            "N",
            r"$p_t^*$",
            r"$p_t^*$ (%)",
            "Set p",
            "Draw b*",
            "Peak Mb/s",
            "Penalty",
            "Rollback",
        ],
        rows,
        [0.085, 0.18, 0.297, 0.41, 0.525, 0.65, 0.774, 0.91],
    )
    label(
        fig,
        0.075,
        0.127,
        "Set p applies the revised rule after enforcing r ≥ 1. Draw b* and peak Mb/s use the unconstrained optimum.\n"
        "Penalty and rollback give attempts per eligible slot in fresh countdown trials at the revised factors.",
        9,
        GRAY,
    )
    if 2 in targets and targets[2]["width_bound"] == "True":
        label(
            fig,
            0.075,
            0.086,
            f"At N = 2, W* = {targets[2]['width_target']:.2f} is below the minimum width of 16. At width 16, the expected rate is 2/17 ≈ 11.76%.",
            8.6,
            TEAL,
            "bold",
        )
    pdf.savefig(fig)


def gap(rows, source, reference, metric="r"):
    return fmean(
        abs(d[source + "_" + metric] - d[reference + "_" + metric]) for d in rows
    )


def fixed_page(pdf, data, number, total):
    fig = page("Optimal fixed windows and mean draws", number, total)
    label(
        fig,
        0.075,
        0.854,
        "A width W offers counter values 0 through W − 1. The mean draw is b = (W − 1)/2 slots.\n"
        "At the Equation (7) optimum, b* = 1/p* − 1 and the equivalent fixed width is W* = 2b* + 1.",
        10.1,
    )
    counts = [d["n"] for d in data]
    for j, (title, model, sim) in enumerate(
        [
            ("Window width  /  choices", "width_target", "grid_width"),
            ("Mean draw  /  slots", "counter_target", "grid_mean_counter"),
        ]
    ):
        ax = fig.add_axes([0.127 + j * 0.447, 0.611, 0.34, 0.137])
        style(ax)
        ax.set_title(title, fontsize=10.8, weight="bold", loc="left", pad=7)
        ax.plot(
            counts, [row[model] for row in data], color=TEAL, lw=2, label="Equation (7)"
        )
        ax.plot(
            counts,
            [row[sim] for row in data],
            marker="o",
            ls="none",
            color=ORANGE,
            ms=5,
            mfc="none",
            mew=1.3,
            label="Fixed-window simulation",
        )
        ax.set_xticks(counts)
        ax.set_xlabel("Stations, N")
        ax.set_ylim(bottom=0)
    fig.legend(
        *fig.axes[0].get_legend_handles_labels(),
        loc="upper center",
        bbox_to_anchor=(0.5, 0.811),
        ncol=2,
        frameon=False,
    )
    label(
        fig,
        0.075,
        0.543,
        "Table 3 compared with a constant window on every attempt",
        11.5,
        INK,
        "bold",
    )
    label(
        fig,
        0.075,
        0.517,
        "The first two columns after N reproduce the paper. The last three use fresh trials at the selected integer W.",
        8.8,
        GRAY,
    )
    rows = [
        [
            f"{d['n']:g}",
            f"{d['paper_fixed']:.2f}",
            f"{d['paper_ecw']:.1f}",
            f"{d['width_target']:.2f}",
            f"{d['counter_target']:.2f}",
            f"{d['grid_width']:g}",
            f"{d['grid_mean_counter']:.2f}",
            f"{d['grid_mbps']:.3f}",
        ]
        for d in data
    ]
    table(
        fig,
        0.489,
        ["N", "CW fixed", "E[CW]", "W*", "b*", "Sim W", "Sim b", "Mb/s"],
        rows,
        [0.085, 0.23, 0.353, 0.46, 0.565, 0.673, 0.79, 0.91],
        pitch=0.026,
    )
    label(
        fig,
        0.075,
        0.163,
        "Table 3 credits its fixed widths to Ref. [3]. Its separate E[CW] column is reproduced as printed.\n"
        "The revised E[CW] target is b*. Sim b is the mean of the actual draws at the selected width, Sim W.",
        8.9,
        GRAY,
    )
    last = data[-1]
    label(
        fig,
        0.075,
        0.116,
        f"At N = {last['n']:g}, the search selected W = {last['grid_width']:g} ({last['grid_mbps']:.3f} Mb/s). The rounded paper width of "
        f"{last['paper_integer']:g} gave {last['paper_mbps']:.3f} Mb/s.\n"
        "We tested W = 2 to 160. Five fresh runs of 120,000 busy slots per candidate can still leave near ties.",
        8.8,
        TEAL,
    )
    pdf.savefig(fig)


def mean_page(pdf, targets, checks, number, total):
    fig = page("Steady-state counters by protocol", number, total)
    label(
        fig,
        0.075,
        0.854,
        "For each N, the model treats b = E[CW] as a constant. The simulator averages each draw and its\n"
        "window width across attempts, including retries. It excludes time spent waiting with a frozen counter.",
        9.8,
    )
    observed = {(d["n"], d["protocol"], d["candidate"]): d for d in checks}
    for idx, proto in enumerate(("rollback", "penalty")):
        top = 0.796 - idx * 0.343
        label(fig, 0.075, top, proto.title(), 12, TEAL, "bold")
        rows = []
        for n in sorted(targets):
            pred, grid = [observed[n, proto, key] for key in ("revised", "grid")]
            rows.append(
                [
                    f"{n:g}",
                    f"{targets[n]['revised_b']:.2f}",
                    f"{pred['r']:.3f}",
                    f"{pred['mean_width']:.2f}",
                    f"{pred['mean_counter']:.2f}",
                    f"{grid['r']:.3f}",
                    f"{grid['mean_width']:.2f}",
                    f"{grid['mean_counter']:.2f}",
                ]
            )
        table(
            fig,
            top - 0.026,
            [
                "N",
                "Model b",
                "Revised r",
                "Mean W",
                "Mean b",
                "Grid r",
                "Mean W",
                "Mean b",
            ],
            rows,
            [0.085, 0.225, 0.351, 0.469, 0.58, 0.68, 0.798, 0.91],
            pitch=0.025,
        )
    label(
        fig,
        0.075,
        0.115,
        "The first pair of means comes from trials at the revised r. The second pair uses the simulation grid peak.\n"
        "Model b includes the minimum width of 16. At r = 1 this forces b = 7.50, even when the target is smaller.",
        8.85,
        GRAY,
    )
    pdf.savefig(fig)


def window_comparison(folder, fixed, checks):
    """Join each protocol at the paper's r, the revised r and the grid selection."""
    index = {(d["n"], d["protocol"], d["candidate"]): d for d in checks}
    rows = []
    for d in fixed:
        n = int(d["n"])
        row = dict(
            n=n,
            paper_fixed=d["paper_fixed"],
            paper_ecw=d["paper_ecw"],
            p_target=d["pt_target"],
            width_target=d["width_target"],
            counter_target=d["counter_target"],
            fixed_width=int(d["grid_width"]),
            fixed_b=d["grid_mean_counter"],
        )
        for protocol in ("rollback", "penalty"):
            for candidate in ("paper", "revised", "grid"):
                observed = index[n, protocol, candidate]
                for key in ("r", "mean_width", "mean_counter"):
                    row[f"{protocol}_{candidate}_{key}"] = observed[key]
        rows.append(row)
    with (folder / "windows.csv").open("w", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return rows


def paper_page(pdf, data, number, total):
    fig = page("Mean draws at the paper’s factors", number, total)
    label(
        fig,
        0.075,
        0.853,
        "How much of the difference comes from changing r? Each trial below uses the factor printed in\n"
        "Table 3. We keep the same countdown rules and slot durations as in the revised simulations.",
        10,
    )
    counts = [d["n"] for d in data]
    ax = fig.add_axes([0.15, 0.584, 0.75, 0.16])
    style(ax)
    for field, name, style_args in [
        ("paper_ecw", "Table 3 E[CW]", dict(color=INK, lw=1.7)),
        (
            "rollback_paper_mean_counter",
            "Rollback",
            dict(color=TEAL, marker="o", mfc="none", ms=6, lw=1.5),
        ),
        (
            "penalty_paper_mean_counter",
            "Penalty",
            dict(color=ORANGE, marker="x", ms=5, lw=1.2, ls="--"),
        ),
        ("counter_target", "Revised target b*", dict(color=GRAY, ls=":", lw=2)),
    ]:
        ax.plot(counts, [d[field] for d in data], label=name, **style_args)
    ax.set_xticks(counts)
    ax.set_ylim(bottom=0)
    ax.set(xlabel="Stations, N", ylabel="Counter slots")
    ax.legend(frameon=False, ncol=4, loc="lower left", bbox_to_anchor=(-0.07, 1.04))
    label(
        fig,
        0.075,
        0.512,
        "Published E[CW] and simulated counter draws at the same r",
        11.5,
        INK,
        "bold",
    )
    rows = [
        [
            f"{d['n']}",
            f"{d['paper_ecw']:.1f}",
            f"{d['rollback_paper_r']:.2f}",
            f"{d['rollback_paper_mean_counter']:.2f}",
            f"{d['penalty_paper_r']:.2f}",
            f"{d['penalty_paper_mean_counter']:.2f}",
            f"{d['counter_target']:.2f}",
        ]
        for d in data
    ]
    table(
        fig,
        0.479,
        ["N", "E[CW]", "Rollback r", "Sim b", "Penalty r", "Sim b", "Target b*"],
        rows,
        [0.085, 0.218, 0.381, 0.5, 0.65, 0.762, 0.91],
        pitch=0.025,
    )
    label(
        fig,
        0.075,
        0.164,
        "We interpret E[CW] as a mean draw because each stage contributes (W − 1)/2 in the derivation of Equation (1).\n"
        "The last column gives the new optimum before enforcing the 16-choice minimum. It uses a different r.",
        8.85,
        GRAY,
    )
    last = data[-1]
    label(
        fig,
        0.075,
        0.114,
        f"At N = {last['n']}, rollback averaged {last['rollback_paper_mean_counter']:.2f} slots at the paper’s r and "
        f"{last['rollback_revised_mean_counter']:.2f} at the revised r.\n"
        "This change in operating point explains why the two mean draws can be far apart.",
        9,
        TEAL,
    )
    pdf.savefig(fig)


def factor_page(pdf, targets, peaks, refined, number, total):
    fig = page("Backoff factors in the paper and trials", number, total)
    label(
        fig,
        0.075,
        0.854,
        "Table 3 and the figures give the published factors. Printed and revised apply the two probability rules\n"
        "to the same slot durations. Grid and fine give the best sampled r in separate countdown sweeps.",
        9.7,
    )
    for idx, (proto, figure) in enumerate([("rollback", 21), ("penalty", 20)]):
        top = 0.796 - idx * 0.343
        label(
            fig,
            0.075,
            top,
            f"{proto.title()}    /    Figure {figure}",
            12,
            TEAL,
            "bold",
        )
        data = sorted(
            (r for r in peaks if r["protocol"] == proto and r["n"] in targets),
            key=lambda d: d["n"],
        )
        rows = []
        for d in data:
            fine = refined.get((d["n"], proto), {}).get("grid_r", "")
            rows.append(
                [f"{d['n']:g}"]
                + [
                    f"{val:.3f}" if val != "" else "—"
                    for val in (
                        d["paper_r"],
                        d["figure_r"],
                        d["measured_r"],
                        d["literal_r"],
                        d["revised_r"],
                        d["grid_r"],
                        fine,
                    )
                ]
            )
        table(
            fig,
            top - 0.026,
            [
                "N",
                "Table 3",
                "Fig. theory",
                "Measured",
                "Printed",
                "Revised",
                "Grid",
                "Fine",
            ],
            rows,
            [0.085, 0.214, 0.352, 0.487, 0.604, 0.718, 0.813, 0.91],
            pitch=0.025,
        )
    label(
        fig,
        0.075,
        0.115,
        "Measured peaks use the paper’s 0.1 grid. The figure models used empirical timings and roughly 1,000 bytes.\n"
        "The fixed timings here produce different factors even with the printed rule. A dash marks unavailable data.",
        8.85,
        GRAY,
    )
    pdf.savefig(fig)


def accuracy_page(pdf, peaks, config, n, case, refinement, number, total):
    fig = page("How closely do the predictions agree?", number, total)
    measured = all(d["measured_r"] != "" for d in peaks)
    label(
        fig,
        0.075,
        0.854,
        "The revised rule counts the idle slots needed to run down a counter plus one attempt slot.\n"
        "The countdown simulation tests the rule independently. Each station draws its own random counters.",
        9.8,
    )
    series = [
        ("literal", "Printed", dict(color=ORANGE, ls="--", lw=1.6)),
        ("revised", "Revised", dict(color=TEAL, lw=2)),
        (
            "grid",
            "Simulation grid",
            dict(marker="o", mec=INK, mfc="white", ms=4, ls="none"),
        ),
    ]
    if measured:
        series.append(
            ("measured", "Testbed peak", dict(color=GRAY, ls=":", marker="x", ms=4))
        )
    for idx, proto in enumerate(("rollback", "penalty")):
        ax = fig.add_axes([0.127 + idx * 0.447, 0.605, 0.34, 0.137])
        style(ax)
        data = [d for d in peaks if d["protocol"] == proto]
        for key, name, kwargs in series:
            ax.plot(
                [d["n"] for d in data],
                [d[key + "_r"] for d in data],
                label=name,
                **kwargs,
            )
        ax.xaxis.set_major_locator(mpl.ticker.MaxNLocator(integer=True, nbins=6))
        ax.set_ylim(
            0.93, max(d[key + "_r"] for d in peaks for key, _, _ in series) + 0.07
        )
        ax.set_xlabel("Stations, N")
        ax.set_title(
            proto.title() + "  /  factor r",
            loc="left",
            fontsize=10.8,
            weight="bold",
            pad=7,
        )
    fig.legend(
        *fig.axes[0].get_legend_handles_labels(),
        loc="upper center",
        bbox_to_anchor=(0.5, 0.81),
        ncol=4,
        frameon=False,
    )
    label(
        fig,
        0.075,
        0.543,
        "Mean absolute differences in r across station counts",
        11.5,
        INK,
        "bold",
    )
    rows = []
    for title, results, target in [
        ("Countdown grid", peaks, "grid"),
        ("Finer grid", refinement[1] if refinement else [], "grid"),
        ("Paper, Table 3", peaks, "paper"),
        ("Testbed, Figs. 20–21", peaks, "measured"),
    ]:
        if not results or any(d[target + "_r"] == "" for d in results):
            continue
        rows.append(
            [title]
            + [
                f"{gap([d for d in results if d['protocol']==p],key,target):.4f}"
                for p in ("rollback", "penalty")
                for key in ("literal", "revised")
            ]
        )
    table(
        fig,
        0.511,
        ["Reference", "Roll. printed", "Roll. revised", "Pen. printed", "Pen. revised"],
        rows,
        [0.085, 0.444, 0.595, 0.753, 0.91],
        pitch=0.025,
    )
    label(
        fig,
        0.075,
        0.376,
        "Equation (7) counts each idle slot once. For I idle slots, S successes and C collisions, we compute\n"
        f"F = 8 × {config['frame_bytes']:g} × S / ({config['idle_us']:g} I + {config['success_us']:g} S + {config['collision_us']:g} C) Mb/s. Saturated queues and fixed airtimes limit comparisons with TCP.",
        8.9,
        GRAY,
    )
    label(
        fig,
        0.075,
        0.323,
        f"Attempt rates by slot definition    /    N = {n}",
        11.5,
        INK,
        "bold",
    )
    rows = []
    for p in ("rollback", "penalty"):
        test = case[p, "revised"]
        d = next(d for d in peaks if d["n"] == n and d["protocol"] == p)
        rows.append(
            [
                p.title(),
                f"{d['revised_pt']:.3%}",
                f"{d['persistent_pt']:.3%}",
                f"{test['p_from_counter']:.3%}",
                f"{test['p_eligible']:.3%}",
                f"{test['p_global']:.3%}",
            ]
        )
    table(
        fig,
        0.295,
        ["Protocol", "Set p", "Independent", "From draw", "Eligible", "Global"],
        rows,
        [0.085, 0.325, 0.496, 0.655, 0.79, 0.91],
        pitch=0.026,
    )
    label(
        fig,
        0.075,
        0.207,
        "Independent trials use the set probability in every slot and check the calculation. In the countdown trials,\n"
        "1/(mean draw + 1) tracks attempts per eligible slot. Global rates also count slots frozen by other stations.\n"
        "This difference limits how literally the independent probability can describe channel activity.",
        8.9,
        GRAY,
    )
    label(fig, 0.075, 0.145, "Trial sizes per setting", 10.8, TEAL, "bold")

    def details(name, c):
        return (
            f"{name}   {c['repeats']:g} seeds, r step {c['step']:g}, {int(c['events']):,} busy slots for selection, "
            f"{int(c['check_events']):,} for validation."
        )

    lines = [details("Grid", config)]
    if refinement:
        lines.append(details("Fine", refinement[0]))
    label(fig, 0.075, 0.118, "\n".join(lines), 8.9)
    pdf.savefig(fig)


def redraw_fixed_page(pdf, fixed, settings, number, total):
    fig = page("When every station draws again", number, total)
    label(
        fig,
        0.075,
        0.853,
        "Case 2 tests a possible simplifying assumption. After each success or collision, every station draws\n"
        "again from its current window. Only transmitters update their stage. All other stations discard the\n"
        "unused part of their countdown. This is a separate hypothesis about the model in the paper.",
        9.8,
    )
    label(
        fig,
        0.075,
        0.777,
        "Count attempts and slots over whole contention rounds",
        11.8,
        TEAL,
        "bold",
    )
    label(
        fig,
        0.075,
        0.748,
        "Let M be the smallest draw and K the number of stations tied at that minimum. Each round lasts M idle\n"
        "slots and one busy slot. All K stations attempt. Only K = 1 delivers a frame. In steady state this gives",
        9.2,
    )
    label(
        fig,
        0.075,
        0.696,
        r"$p_{\rm global}=\frac{E[K]}{N(1+E[M])}$"
        r"$\qquad F=\frac{8\,S\,P(K=1)}{t_n\,E[M]+t_s\,P(K=1)+t_c\,P(K>1)}$",
        13.0,
    )
    label(
        fig,
        0.075,
        0.636,
        "Here S is bytes per success. The throughput formula applies Equation (7) per round. For independent\n"
        "uniform draws from 0 to W − 1, summing over all possible minima gives the exact rates below.",
        9.1,
        GRAY,
    )
    label(
        fig, 0.075, 0.58, "Fixed windows with all stations redrawing", 11.5, INK, "bold"
    )
    label(
        fig,
        0.075,
        0.551,
        "The first three rates use the rounded Table 3 fixed width. The last three columns use the best integer W\n"
        "from 2 through 160 under Case 2. The revised rule uses 1/(b + 1) with b = (W − 1)/2.",
        9.1,
    )
    opts = {d["n"]: d for d in fixed if d["selected"] == "True"}
    paper = {d["n"]: d for d in fixed if d["width"] == round(d["paper_fixed"])}
    rows = []
    for n in sorted(opts):
        a, b = paper[n], opts[n]
        rows.append(
            [
                f"{n:g}",
                f"{a['width']:g}",
                f"{a['p_from_draw']:.3%}",
                f"{a['p_global']:.3%}",
                f"{a['sim_p_global']:.3%}",
                f"{b['width']:g}",
                f"{b['mean_draw']:.1f}",
                f"{b['mbps']:.3f}",
            ]
        )
    table(
        fig,
        0.50,
        ["N", "Paper W", "Revised p", "Exact p", "Sim p", "Best W", "Best b", "Mb/s"],
        rows,
        [0.085, 0.212, 0.346, 0.471, 0.58, 0.693, 0.795, 0.91],
        pitch=0.026,
    )
    label(
        fig,
        0.075,
        0.17,
        f"Sim p averages {settings['repeats']:g} runs of {settings['check_events']:,.0f} rounds. The largest absolute difference from the exact rate\n"
        f"at the rounded paper widths is {max(abs(d['sim_p_global']-d['p_global']) for d in paper.values())*100:.3f} percentage points. Throughputs use the exact round probabilities.",
        8.95,
        GRAY,
    )
    label(
        fig,
        0.075,
        0.116,
        "A counter of 7 can be discarded after only 3 idle slots. A stable mean draw still exists, but it cannot\n"
        "tell us how many slots each attempt actually consumed. The minimum and ties determine that rate.",
        9.1,
        TEAL,
    )
    pdf.savefig(fig)


def redraw_stage_page(pdf, data, original, number, total):
    fig = page("Backoff with a redraw after every round", number, total)
    label(
        fig,
        0.075,
        0.854,
        "We varied r and maximized Equation (7) for each protocol. Freeze and Redraw give the grid peaks\n"
        "under Cases 1 and 2. The last four columns come from fresh Case 2 trials at the Redraw factor.",
        9.8,
    )
    for j, protocol in enumerate(("rollback", "penalty")):
        top = 0.796 - j * 0.343
        label(fig, 0.075, top, protocol.title(), 12, TEAL, "bold")
        rows = []
        for d in data:
            if d["protocol"] != protocol:
                continue
            n = d["n"]
            rows.append(
                [
                    f"{n:g}",
                    f"{d['revised_r']:.3f}",
                    f"{original[n,protocol]['grid_r']:.2f}",
                    f"{d['grid_r']:.2f}",
                    f"{d['grid_mean_width']:.2f}",
                    f"{d['grid_mean_draw']:.2f}",
                    f"{d['grid_p_global']:.3%}",
                    f"{d['grid_mbps']:.3f}",
                ]
            )
        table(
            fig,
            top - 0.026,
            [
                "N",
                "Revised r",
                "Freeze r",
                "Redraw r",
                "Mean W",
                "Mean b",
                "Global p",
                "Mb/s",
            ],
            rows,
            [0.085, 0.215, 0.335, 0.47, 0.583, 0.686, 0.805, 0.91],
            pitch=0.025,
        )
    label(
        fig,
        0.075,
        0.115,
        "Revised r uses the independent-attempt model. Here the means include all draws, even discarded ones.\n"
        "The Case 1 tables average completed countdowns. The selection grid has step 0.02 and peaks can be broad.",
        8.9,
        GRAY,
    )
    pdf.savefig(fig)


def redraw_comparison_page(pdf, data, original, settings, n, number, total):
    fig = page("Does the revised rule predict Case 2?", number, total)
    label(
        fig,
        0.075,
        0.854,
        "The two simulations use the same retry rules, minimum width, airtimes and offered load. The change\n"
        "is what a waiting station does with an unfinished countdown after another station transmits.",
        9.9,
    )
    for j, protocol in enumerate(("rollback", "penalty")):
        group = [d for d in data if d["protocol"] == protocol]
        counts = [d["n"] for d in group]
        ax = fig.add_axes([0.127 + j * 0.447, 0.589, 0.34, 0.15])
        style(ax)
        ax.plot(
            counts,
            [d["revised_r"] for d in group],
            color=INK,
            lw=1.5,
            label="Revised rule",
        )
        ax.plot(
            counts,
            [original[m, protocol]["grid_r"] for m in counts],
            color=TEAL,
            marker="o",
            mfc="none",
            ms=5,
            lw=0,
            label="Freeze",
        )
        ax.plot(
            counts,
            [d["grid_r"] for d in group],
            color=ORANGE,
            marker=".",
            lw=1.8,
            label="Redraw",
        )
        ax.plot(
            counts,
            [d["measured_r"] for d in group],
            color=GRAY,
            marker="x",
            ls=":",
            ms=4,
            label="Paper’s testbed",
        )
        ax.set_xticks(counts)
        ax.set_ylim(0.94, 2.08)
        ax.set_xlabel("Stations, N")
        ax.set_title(
            protocol.title() + "  /  factor r",
            loc="left",
            fontsize=10.8,
            weight="bold",
            pad=7,
        )
    fig.legend(
        *fig.axes[0].get_legend_handles_labels(),
        loc="upper center",
        bbox_to_anchor=(0.5, 0.81),
        ncol=4,
        frameon=False,
    )
    label(
        fig,
        0.075,
        0.521,
        "Mean absolute difference in r from the revised prediction",
        11.1,
        INK,
        "bold",
    )
    rows = []
    for p in ("rollback", "penalty"):
        group = [d for d in data if d["protocol"] == p]
        base = [original[d["n"], p] for d in group]
        rows.append(
            [
                p.title(),
                f"{gap(base,'revised','grid'):.3f}",
                f"{gap(group,'revised','grid'):.3f}",
                f"{gap(group,'revised','measured'):.3f}",
            ]
        )
    table(
        fig,
        0.49,
        ["Protocol", "vs. freeze r", "vs. redraw r", "vs. measured r"],
        rows,
        [0.085, 0.461, 0.678, 0.91],
    )
    label(
        fig,
        0.075,
        0.38,
        f"Case 2 at the revised factor    /    N = {n}",
        11.6,
        INK,
        "bold",
    )
    rows = []
    for p in ("rollback", "penalty"):
        d = next(d for d in data if d["protocol"] == p and d["n"] == n)
        rows.append(
            [
                p.title(),
                f"{d['revised_r']:.3f}",
                f"{d['model_pt']:.3%}",
                f"{d['revised_p_global']:.3%}",
                f"{d['revised_mbps']:.3f}",
                f"{d['grid_mbps']:.3f}",
            ]
        )
    table(
        fig,
        0.35,
        ["Protocol", "Revised r", "Model p", "Global p", "Mb/s at r", "At grid peak"],
        rows,
        [0.085, 0.335, 0.464, 0.594, 0.753, 0.91],
    )
    label(
        fig,
        0.075,
        0.247,
        "Model p is the independent-attempt prediction. Global p counts actual attempts per station per slot.\n"
        "The last two columns compare simulated Mb/s at the revised and grid factors under the redraw rule.",
        9,
        GRAY,
    )
    label(fig, 0.075, 0.188, "How to use Equation (7) under Case 2", 11.5, TEAL, "bold")
    label(
        fig,
        0.075,
        0.157,
        "Estimate the minimum draw and the probability of a unique minimum at each r. These quantities give\n"
        "throughput directly. For changing windows they depend on the stations’ joint retry states. A mean\n"
        "window alone leaves this information out.",
        9.25,
    )
    label(
        fig,
        0.075,
        0.09,
        f"Redraw trials per setting    /    {settings['repeats']:g} seeds    •    {settings['warmup']:,.0f} warm-up rounds    •    "
        f"{settings['events']:,.0f} search    •    {settings['check_events']:,.0f} validation",
        8.7,
        GRAY,
    )
    pdf.savefig(fig)


def render(folder, selected):
    peaks = load(folder, "peaks")
    sweep = load(folder, "sweep")
    checks = load(folder, "checks")
    config = load(folder, "settings")[0]
    n = selected or int(max(row["n"] for row in peaks))
    if {row["protocol"] for row in peaks if row["n"] == n} != set(PROTOCOLS):
        raise ValueError(
            "Run the sweep for both protocols and the selected station count"
        )
    case = {(row["protocol"], row["candidate"]): row for row in checks if row["n"] == n}

    def lookup(key, metric, places=3):
        return [
            f"{case[p,key][metric]:.{places}f}" if (p, key) in case else "—"
            for p in PROTOCOLS
        ]

    # The benchmark is independent of protocol. Use one row per station count.
    targets = {row["n"]: row for row in peaks if row["protocol"] == "penalty"}
    counts = sorted(targets)
    if any(
        {row["n"] for row in peaks if row["protocol"] == p} != set(counts)
        for p in PROTOCOLS
    ):
        raise ValueError("Use the same station counts for both protocols")
    fixed = []
    timing = ("idle_us", "success_us", "collision_us", "frame_bytes")
    if (folder / "fixed.csv").exists() and tuple(config[k] for k in timing) == (
        9,
        322,
        292,
        1540,
    ):
        fixed = [row for row in load(folder, "fixed") if row["n"] in targets]
    refinement = None
    refined = {}
    sub = folder / "refined"
    if (sub / "settings.csv").exists():
        fine_config = load(sub, "settings")[0]
        fine = load(sub, "peaks")
        if all(fine_config[k] == config[k] for k in (*timing, "stations", "protocols")):
            refinement = (fine_config, fine)
            refined = {(row["n"], row["protocol"]): row for row in fine}
    total = 2 + 2 * bool(fixed) + 3 * ((len(counts) + 10) // 11)
    redraw = folder / "redraw"
    compare_redraw = False
    if (redraw / "settings.csv").exists() and counts == list(range(2, 13)):
        redraw_settings = load(redraw, "settings")[0]
        compare_redraw = tuple(config[k] for k in timing) == (
            9,
            322,
            292,
            1540,
        ) and all(redraw_settings[k] == config[k] for k in ("min_r", "max_r", "step"))
    if compare_redraw:
        total += 3
    first_case1 = total + 1
    include_case1 = (
        (folder / "case1" / "settings.csv").exists()
        and refinement is not None
        and len(fixed) == 11
    )
    if include_case1:
        total += 4
    out = folder / "simulation.pdf"
    with PdfPages(out, metadata={"Title": "IEEE 802.11g backoff simulation"}) as pdf:
        fig = page("Revising the attempt probability", 1, total)
        label(
            fig,
            0.075,
            0.853,
            r"In Case 1, $1/(E[CW]+1)$ gives attempts per eligible slot when $E[CW]$ is the mean draw $b$."
            + (
                (
                    f"\nPages {first_case1}–{total} model frozen counters directly. Pages {first_case1-3}–{first_case1-1} test redrawing after every busy slot."
                    if include_case1
                    else f"\nWaiting stations freeze their counters. Pages {first_case1-3}–{first_case1-1} test Case 2, where everyone draws again."
                )
                if compare_redraw
                else "\nWaiting stations freeze their counters and resume after the busy slot."
            ),
            10.0,
        )
        label(
            fig,
            0.075,
            0.798,
            f"Case 1    /    {n} stations with frozen counters",
            11.5,
            TEAL,
            "bold",
        )
        ax = fig.add_axes([0.15, 0.531, 0.75, 0.19])
        style(ax)
        for proto, col in zip(PROTOCOLS, (TEAL, ORANGE)):
            data = [row for row in sweep if row["protocol"] == proto and row["n"] == n]
            ax.plot(
                [d["r"] for d in data],
                [d["mbps"] for d in data],
                color=col,
                lw=2.2,
                label=proto.title(),
            )
            best = max(data, key=lambda d: d["mbps"])
            ax.scatter(
                best["r"],
                best["mbps"],
                s=42,
                facecolor="white",
                edgecolor=col,
                lw=1.8,
                zorder=3,
            )
        ax.set(xlabel="Backoff factor, r", ylabel="Aggregate throughput (Mb/s)")
        ax.legend(
            frameon=False, ncol=2, loc="lower left", bbox_to_anchor=(-0.02, 1.015)
        )
        label(
            fig,
            0.9,
            0.75,
            "Circles mark the highest sweep means",
            8.5,
            GRAY,
            ha="right",
        )
        label(
            fig,
            0.075,
            0.454,
            f"Fresh simulation trials at {n} stations",
            13,
            INK,
            "bold",
        )
        rows = []
        for key, name in (
            ("grid", "Grid selection"),
            ("literal", "Printed rule   2 / (b + 1)"),
            ("revised", "Revised rule   1 / (b + 1)"),
            ("conditional", "Revised with conditional collisions"),
            ("paper", "Published Table 3 factor"),
            ("measured", "Measured peak factor"),
        ):
            ra, rb = lookup(key, "r")
            fa, fb = lookup(key, "mbps", 2)
            rows.append([name, ra, fa, rb, fb])
        table(
            fig,
            0.421,
            ["Factor source", "Penalty r", "Mb/s", "Rollback r", "Mb/s"],
            rows,
            [0.085, 0.54, 0.645, 0.807, 0.91],
        )
        label(
            fig,
            0.075,
            0.210,
            "All rates use fresh countdown simulations, including the rates at the paper’s factors. The printed and\n"
            "revised rules both use the slot collision probability. Only the conditional row changes it to the risk\n"
            "of collision given an attempt. The paper’s measured factors come from Figures 20 and 21.",
            9,
            GRAY,
        )
        label(fig, 0.075, 0.141, "What the comparison shows", 11.5, TEAL, "bold")
        literal, revised = [gap(peaks, key, "grid") for key in ("literal", "revised")]
        summary = f"The mean absolute gap in r against the simulation grid is {literal:.3f} with the printed rule and {revised:.3f} with the revision."
        if all(row["measured_r"] != "" for row in peaks):
            old, new = (gap(peaks, key, "measured") for key in ("literal", "revised"))
            summary += (
                f"\nAgainst the testbed peaks the gaps are {old:.3f} and {new:.3f}."
            )
            if revised < literal and new > old:
                summary += " Only the simulation fit improves."
        label(fig, 0.075, 0.116, summary, 9)
        pdf.savefig(fig)

        number = 2
        if fixed:
            fixed_page(pdf, fixed, number, total)
            number += 1
        for offset in range(0, len(counts), 11):
            batch = {n: targets[n] for n in counts[offset : offset + 11]}
            probability_page(pdf, batch, checks, number, total)
            mean_page(pdf, batch, checks, number + 1, total)
            number += 2
            if fixed and offset == 0:
                paper_page(pdf, window_comparison(folder, fixed, checks), number, total)
                number += 1
            factor_page(pdf, batch, peaks, refined, number, total)
            number += 1
        accuracy_page(pdf, peaks, config, n, case, refinement, number, total)
        if compare_redraw:
            redraw_peaks = load(redraw, "peaks")
            original = {(d["n"], d["protocol"]): d for d in peaks}
            redraw_fixed_page(
                pdf, load(redraw, "fixed"), redraw_settings, number + 1, total
            )
            redraw_stage_page(pdf, redraw_peaks, original, number + 2, total)
            redraw_comparison_page(
                pdf, redraw_peaks, original, redraw_settings, n, number + 3, total
            )
        if include_case1:
            case1_pages(folder, pdf, first_case1, total)
    if include_case1:
        with PdfPages(
            folder / "case1" / "case1.pdf",
            metadata={"Title": "Case 1 | Frozen backoff counters"},
        ) as pdf:
            case1_pages(folder, pdf, 1, 4)
    print(f"Wrote {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results", type=Path, default=HERE / "results")
    ap.add_argument(
        "--stations",
        type=int,
        help="Station count to highlight, defaults to the largest",
    )
    args = ap.parse_args()
    render(args.results, args.stations)
