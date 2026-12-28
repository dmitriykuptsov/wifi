"""Typography, tables and CSV loading shared by both simulation reports."""

import csv

import matplotlib as mpl
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

INK, GRAY, TEAL, ORANGE = "#132f41", "#435c70", "#006f65", "#b44a23"
LIGHT, RULE = "#edf5f4", "#cddcde"
mpl.rcParams.update(
    {
        "pdf.fonttype": 42,
        "text.color": INK,
        "axes.labelcolor": GRAY,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": RULE,
        "xtick.color": GRAY,
        "ytick.color": GRAY,
        "font.size": 9,
        "axes.axisbelow": True,
    }
)


def load(folder, name):
    def number(v):
        try:
            return float(v)
        except ValueError:
            return v

    with (folder / f"{name}.csv").open() as fp:
        return [{k: number(v) for k, v in row.items()} for row in csv.DictReader(fp)]


def label(fig, x, y, s, size=10, color=INK, weight="normal", **kwargs):
    fig.text(
        x,
        y,
        s,
        fontsize=size,
        color=color,
        weight=weight,
        va="top",
        linespacing=1.42,
        **kwargs,
    )


def page(title, number, total):
    fig = Figure(figsize=(8.5, 11))
    label(
        fig, 0.075, 0.957, "IEEE 802.11g     /     SATURATED BACKOFF", 9, TEAL, "bold"
    )
    label(
        fig,
        0.925,
        0.957,
        "Simulation study     /     Equation (7)",
        9,
        GRAY,
        ha="right",
    )
    for y in (0.931, 0.064):
        fig.add_artist(
            Line2D(
                [0.075, 0.925], [y, y], transform=fig.transFigure, lw=0.8, color=RULE
            )
        )
    label(fig, 0.075, 0.907, title, 23, INK, "bold", fontfamily="DejaVu Serif")
    label(
        fig,
        0.075,
        0.048,
        "Kuptsov et al. (2014)    /    Sections 2, 3 and 6, Appendix A     •     doi.org/10.1016/j.comnet.2014.09.008",
        8,
        GRAY,
    )
    label(fig, 0.925, 0.048, f"{number}  /  {total}", 8, TEAL, "bold", ha="right")
    return fig


def table(fig, y, header, rows, cols, pitch=0.029):
    for i, row in enumerate([header] + rows):
        top = y - i * pitch
        if i % 2:
            fig.add_artist(
                Rectangle(
                    (0.075, top - pitch + 0.002),
                    0.85,
                    pitch,
                    color=LIGHT,
                    transform=fig.transFigure,
                    zorder=0,
                )
            )
        for j, (x, value) in enumerate(zip(cols, row)):
            label(
                fig,
                x,
                top - 0.005,
                value,
                8.8 if not i else 9.3,
                TEAL if not i else INK,
                "bold" if not i else "normal",
                ha="left" if j == 0 else "right",
            )


def style(ax):
    ax.grid(axis="y", color=RULE, lw=0.55)
    ax.tick_params(length=0, pad=5)
