"""Case 1 derivation and validation pages shared by the two reports."""

from statistics import fmean

from matplotlib.patches import Rectangle

from report_style import GRAY, INK, LIGHT, ORANGE, TEAL, label, load, page, style, table


def slot_page(pdf, earlier, number, total):
    fig = page("Case 1  /  Frozen backoff counters", number, total)
    label(
        fig,
        0.075,
        0.851,
        "Keep the revised Equation (3) for a station’s eligible slots. For Equations (4)–(6), count channel\n"
        "events between consecutive idle slots. This accounts for the time a station spends frozen.",
        10.3,
    )
    label(
        fig,
        0.075,
        0.786,
        "One idle slot can be followed by several transmissions",
        12,
        TEAL,
        "bold",
    )
    label(
        fig,
        0.075,
        0.755,
        "Three stations start with counters (1, 1, 4). Only idle slots decrement every station’s counter.\n"
        "Here A and B collide, A immediately draws zero and transmits again, and C waits through both events.",
        9.25,
    )
    for i, (name, draws, note, color) in enumerate(
        [
            ("Idle", "0, 0, 3", "All count down", INK),
            ("A and B collide", "0, 5, 3", "A draws zero", ORANGE),
            ("A succeeds", "2, 5, 3", "C still has 3", TEAL),
            ("Next idle", "1, 4, 2", "New interval", GRAY),
        ]
    ):
        x = 0.075 + i * 0.215
        fig.add_artist(
            Rectangle(
                (x, 0.596), 0.205, 0.105, transform=fig.transFigure, color=LIGHT, lw=0
            )
        )
        fig.add_artist(
            Rectangle(
                (x, 0.696), 0.205, 0.005, transform=fig.transFigure, color=color, lw=0
            )
        )
        for y, text, size, weight in [
            (0.684, name, 9.3, "bold"),
            (0.656, draws, 12.5, "bold"),
            (0.622, note, 8.5, "normal"),
        ]:
            label(fig, x + 0.1025, y, text, size, color, weight, ha="center")
    label(
        fig,
        0.075,
        0.583,
        "Numbers show the counters after each slot, in order A, B, C. The first three slots form one interval.",
        8.6,
        GRAY,
    )
    label(
        fig,
        0.075,
        0.537,
        "From the mean counter to channel probabilities",
        12,
        TEAL,
        "bold",
    )
    label(
        fig,
        0.075,
        0.507,
        "Let b be the mean initial counter per attempt, including retries. Call the mean numbers of successes\n"
        "and collisions per idle slot s and c. The mean number of channel slots per interval is D = 1 + s + c.",
        9.35,
    )
    label(
        fig,
        0.075,
        0.455,
        r"$p_{\mathrm{eligible}}=\frac{1}{b+1}\qquad p_{\mathrm{global}}=\frac{1}{bD}\qquad"
        r"(p_n,p_s,p_c)=\frac{(1,s,c)}{D}$",
        13,
    )
    label(
        fig,
        0.075,
        0.393,
        "These are counting identities in steady state. Each attempt consumes b idle slots on average. Global\n"
        "slots also include every busy slot, even when the station waited. The failure probability per attempt\n"
        "is q = 1 − sb/N. A single collision slot can contain several failed attempts.",
        9.25,
    )
    row = next(d for d in earlier if d["n"] == 12 and d["protocol"] == "rollback")
    label(
        fig,
        0.075,
        0.311,
        f"Rollback at 12 stations    /    Holding r fixed at {row['r']:.5f}",
        11.6,
        INK,
        "bold",
    )
    rows = []
    for prefix, name in [("", "Model"), ("sim_", "Simulation")]:
        rows.append(
            [name, f"{row[prefix+'mean_counter']:.3f}"]
            + [
                f"{row[prefix+k]:.3%}"
                for k in (
                    "p_eligible",
                    "p_global",
                    "p_collision_slot",
                    "q_collision_attempt",
                )
            ]
        )
    table(
        fig,
        0.278,
        ["Source", "Mean b", "Eligible p", "Global p", "Slot collision", "Attempt q"],
        rows,
        [0.085, 0.328, 0.466, 0.59, 0.763, 0.91],
    )
    label(
        fig,
        0.075,
        0.175,
        f"The earlier independent-attempt calculation gave {row['original_pt']:.3%} per slot. The new model estimates\n"
        f"{row['frozen_slots_per_attempt']:.2f} frozen slots per attempt. It predicts {row['mbps']:.3f} Mb/s, compared with {row['sim_mbps']:.3f} Mb/s in simulation.",
        9.3,
    )
    label(
        fig,
        0.075,
        0.115,
        "The main approximation is independence across stations just after an idle countdown tick.\n"
        "Retry stages can be correlated because stations collide together.",
        9.2,
        TEAL,
    )
    pdf.savefig(fig)


def balance_page(pdf, controls, paper, number, total):
    fig = page("How the model counts transmissions", number, total)
    label(
        fig,
        0.075,
        0.852,
        "At a given r, let xᵢ be the fraction of attempts in state i, and let Wᵢ be its number of possible draws.\n"
        "A positive draw ends after an idle tick. A zero draw continues the current run of busy slots.",
        9.8,
    )
    label(
        fig,
        0.075,
        0.793,
        r"$b=\sum_i x_i\,\frac{W_i-1}{2}\qquad" r"a_i=\frac{x_i(1-1/W_i)}{b}$",
        13,
    )
    label(
        fig,
        0.075,
        0.731,
        "Here aᵢ is the chance that one station transmits in state i immediately after an idle tick. Start with\n"
        "all attempts in the initial state and repeat the following calculation until the state fractions stabilize.",
        9.3,
    )
    steps = [
        (
            "1",
            "Apply independence only at the start of the interval. A tie causes a collision. A lone station\n"
            "succeeds. Only transmitters can draw zero and transmit again before the next idle tick.",
        ),
        (
            "2",
            "For each additional transmission, follow the success and retry transitions and count zero draws.\n"
            "Use the resulting fractions of visits to update xᵢ. This replaces constant collision weights in Equation (1).",
        ),
        (
            "3",
            "Compute s and c from the resulting counts. For each r, evaluate Equation (7) using the actual\n"
            "durations. With 1,540 bytes per success, F = 8 × 1,540 × s / (9 + 322s + 292c) Mb/s.",
        ),
    ]
    for j, (i, note) in enumerate(steps):
        top = 0.675 - 0.057 * j
        label(fig, 0.075, top, i, 11.5, TEAL, "bold")
        label(fig, 0.11, top, note, 9)
    label(fig, 0.075, 0.492, "Exact check with one common width", 11.8, TEAL, "bold")
    label(
        fig,
        0.075,
        0.463,
        "With fixed W, station countdowns evolve independently in idle ticks. We maximized throughput for\n"
        "integers 2–160 and ran new simulations at each selected W. Paper W is the fixed column in Table 3.",
        9.15,
    )
    refs = {d["n"]: d["paper_fixed"] for d in paper}
    table(
        fig,
        0.413,
        [
            "N",
            "Paper W",
            "Best W",
            "Mean b",
            "Eligible p",
            "Global p",
            "Mb/s",
            "Sim Mb/s",
        ],
        [
            [
                f"{d['n']:g}",
                f"{refs[d['n']]:.2f}",
                f"{d['width']:g}",
                f"{d['mean_counter']:.1f}",
                f"{d['p_eligible']:.3%}",
                f"{d['p_global']:.3%}",
                f"{d['mbps']:.3f}",
                f"{d['sim_mbps']:.3f}",
            ]
            for d in controls
        ],
        [0.085, 0.22, 0.326, 0.434, 0.566, 0.69, 0.786, 0.91],
        pitch=0.025,
    )
    label(
        fig,
        0.075,
        0.097,
        "The fixed-width control allows W below 16. The adaptive protocols always use W ≥ 16.",
        8.9,
        GRAY,
    )
    pdf.savefig(fig)


def choices_page(pdf, choices, settings, number, total):
    fig = page("Optimal factors with frozen counters", number, total)
    label(
        fig,
        0.075,
        0.854,
        f"The model maximizes Equation (7) over r = {settings['min_r']:.2f} to {settings['max_r']:.2f} in steps of {settings['step']:.2f}. Grid r comes from a separate\n"
        "simulation sweep. The means, rates and both throughputs use the factor chosen by the model.",
        9.8,
    )
    for j, p in enumerate(("rollback", "penalty")):
        top = 0.796 - 0.343 * j
        label(fig, 0.075, top, p.title(), 12, TEAL, "bold")
        rows = []
        for d in choices:
            if d["protocol"] == p:
                rows.append(
                    [
                        f"{d['n']:g}",
                        f"{d['r']:.2f}",
                        f"{d['grid_r']:.2f}",
                        f"{d['mean_counter']:.2f}",
                        f"{d['p_eligible']:.3%}",
                        f"{d['p_global']:.3%}",
                        f"{d['mbps']:.3f}",
                        f"{d['sim_mbps']:.3f}",
                    ]
                )
        table(
            fig,
            top - 0.026,
            [
                "N",
                "Model r",
                "Grid r",
                "Mean b",
                "Eligible p",
                "Global p",
                "Mb/s",
                "Sim Mb/s",
            ],
            rows,
            [0.085, 0.207, 0.303, 0.412, 0.55, 0.684, 0.785, 0.91],
            pitch=0.025,
        )
    label(
        fig,
        0.075,
        0.116,
        f"Each confirmation used {settings['repeats']:g} new seeds, {settings['warmup']:,.0f} warm-up events and {settings['check_events']:,.0f} busy slots per seed.\n"
        "A broad peak and integer window rounding can change the winning grid point across trials.",
        9,
        GRAY,
    )
    pdf.savefig(fig)


def validation_page(pdf, choices, earlier, errors, predictions, trials, number, total):
    fig = page("Checking the frozen-counter model", number, total)
    label(
        fig,
        0.075,
        0.853,
        "At 12 stations the predicted and simulated curves are close near the peak. The models use the\n"
        "same saturation, retry rules and airtimes. No simulation statistics entered the calculation of r.",
        9.9,
    )
    for j, p in enumerate(("rollback", "penalty")):
        ax = fig.add_axes([0.127 + 0.447 * j, 0.589, 0.34, 0.146])
        style(ax)
        chosen = next(d for d in choices if d["n"] == 12 and d["protocol"] == p)
        for group, title, kw in [
            (predictions, "Model", dict(color=TEAL, lw=1.9)),
            (
                trials,
                "Countdown simulation",
                dict(ls="none", marker="o", mfc="none", ms=4, color=INK),
            ),
        ]:
            curve = [
                d
                for d in group
                if d["protocol"] == p
                and d["n"] == 12
                and abs(d["r"] - chosen["r"]) < 0.115
            ]
            ax.plot(
                [d["r"] for d in curve], [d["mbps"] for d in curve], label=title, **kw
            )
        ax.axvline(chosen["r"], color=ORANGE, ls="--", lw=1, label="Model optimum")
        ax.set_title(
            p.title() + "  /  Mb/s", fontsize=10.8, weight="bold", loc="left", pad=7
        )
        ax.set_xticks([round(chosen["r"] + i * 0.05, 2) for i in range(-2, 3)])
        ax.set_xlabel("Backoff factor, r")
    fig.legend(
        *fig.axes[0].get_legend_handles_labels(),
        loc="upper center",
        bbox_to_anchor=(0.5, 0.81),
        ncol=3,
        frameon=False,
    )
    label(
        fig,
        0.075,
        0.518,
        "How much does the timing of attempts matter?",
        11.5,
        TEAL,
        "bold",
    )

    def mae(data, key, ref):
        return fmean(abs(d[key] - d[ref]) for d in data)

    label(
        fig,
        0.075,
        0.488,
        "For a direct comparison, hold r at the earlier optimum obtained with the revised Equation (3) and\n"
        "independent attempts. Mean absolute errors in throughput across the 22 settings are shown below.",
        9.3,
    )
    table(
        fig,
        0.438,
        ["At the same r", "Rollback", "Penalty", "Combined"],
        [
            [title]
            + [
                f"{mae([d for d in earlier if p is None or d['protocol']==p],key,'sim_mbps'):.4f}"
                for p in ("rollback", "penalty", None)
            ]
            for title, key in [
                ("Independent attempts, Mb/s", "original_mbps"),
                ("Frozen counters, Mb/s", "mbps"),
            ]
        ],
        [0.085, 0.592, 0.748, 0.91],
    )
    label(fig, 0.075, 0.333, "Validation across station counts", 11.5, INK, "bold")
    points = sum(d["points"] for d in errors)
    avg = sum(d["mae_mbps"] * d["points"] for d in errors) / points
    label(
        fig,
        0.075,
        0.302,
        f"Across all {points:,.0f} shared sweep points, the frozen model’s mean absolute throughput error was {avg:.3f} Mb/s.\n"
        f"At its own choices it was {mae(choices,'mbps','sim_mbps'):.3f} Mb/s on fresh seeds. The mean absolute difference in r from the\n"
        f"simulation grid was {mae(choices,'r','grid_r'):.3f}. Differences this small can reflect sampling variation near a broad peak.",
        9.25,
    )
    label(fig, 0.075, 0.221, "What the comparison can establish", 11.5, INK, "bold")
    sample = next(d for d in choices if d["n"] == 12 and d["protocol"] == "rollback")
    label(
        fig,
        0.075,
        0.19,
        f"At 12 stations the rollback model selects r = {sample['r']:.2f}. Table 3 reports {sample['table3_r']:.2f} and the testbed peak in Figure 21\n"
        f"is {sample['measured_r']:.2f}. Across both protocols the mean absolute difference from testbed peaks is {mae(choices,'r','measured_r'):.3f}. Frozen counters\n"
        "alone do not explain the testbed. The trials assume continuously backlogged queues and fixed timings.",
        9.2,
    )
    label(
        fig,
        0.075,
        0.105,
        "Implementation and derivation    /    simulations/frozen_model.py    •    simulations/CASE1.md",
        8.9,
        TEAL,
        "bold",
    )
    pdf.savefig(fig)


def case1_pages(folder, pdf, first, total):
    sub = folder / "case1"
    earlier = load(sub, "at_revised")
    peaks = load(sub, "peaks")
    slot_page(pdf, earlier, first, total)
    balance_page(pdf, load(sub, "fixed"), load(folder, "fixed"), first + 1, total)
    choices_page(pdf, peaks, load(sub, "settings")[0], first + 2, total)
    validation_page(
        pdf,
        peaks,
        earlier,
        load(sub, "errors"),
        load(sub, "sweep"),
        load(folder / "refined", "sweep"),
        first + 3,
        total,
    )
