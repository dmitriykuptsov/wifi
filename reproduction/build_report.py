"""Recompute the R results, typeset the comparison tables and render the PDF."""

import csv
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "backoff-report.pdf"


def results(name):
    with (HERE / "results" / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def render_tables(tmp):
    def write(name, rows):
        body = []
        for i, cells in enumerate(rows):
            prefix = r"\rowcolor{wash}" if i % 2 == 0 else ""
            body.append(prefix + " & ".join(cells) + r" \\")
        (tmp / (name + ".tex")).write_text("\n".join(body) + "\n")

    def table(name, fields):
        rows = []
        for d in results(name):
            cells = [d["N"]]
            for key, digits, color in fields:
                value = f"{float(d[key]):.{digits}f}"
                if color:
                    value = rf"\textcolor{{{color}}}{{{value}}}"
                cells.append(value)
            rows.append(cells)
        write(name, rows)

    table(
        "table3",
        [
            ("fixed_paper", 2, ""),
            ("fixed_solved", 2, "slate"),
            ("W_paper", 1, ""),
            ("W_292", 2, "sea"),
            ("W_366", 2, "rust"),
            ("penalty_paper", 2, ""),
            ("penalty_292", 4, "sea"),
            ("rollback_paper", 2, ""),
            ("rollback_292", 4, "sea"),
        ],
    )
    table(
        "figures20_21",
        [
            ("penalty_plotted", 3, ""),
            ("penalty_366", 3, "sea"),
            ("penalty_experiment", 1, "rust"),
            ("rollback_plotted", 3, ""),
            ("rollback_345", 3, "slate"),
            ("rollback_366", 3, "sea"),
            ("rollback_experiment", 1, "rust"),
        ],
    )
    metrics = {(r["target"], r["model"]): r for r in results("metrics")}

    def err(target, model, metric="MAE"):
        value = float(metrics[target, model][metric])
        return r"$<$0.0001" if 0 < value < 0.0001 else f"{value:.4f}"

    write(
        "errors",
        [
            [
                label,
                err("T3_penalty", mode),
                err("T3_rollback", mode),
                err("F19_penalty", mode) if mode != "original_R_label" else "---",
                err("F19_rollback", mode) if mode != "original_R_label" else "---",
            ]
            for mode, label in [
                ("original_R_label", "Original R plot labels"),
                ("constant", "Fixed durations"),
                ("plug_in", r"\textbf{Reconstructed timing}"),
            ]
        ],
    )
    sensitivity = [d for d in results("timing_sensitivity") if int(d["N"]) == 12]
    write(
        "sensitivity",
        [
            [label]
            + [
                f"{float(d[key]):.{digits}f}"
                for key, digits in [
                    ("W", 2),
                    ("penalty", 4),
                    ("rollback", 4),
                    ("Mbps_constant", 2),
                    ("Mbps_variable", 2),
                ]
            ]
            for label, d in zip(
                ["Fixed durations", "Reconstructed timing", "Variable durations"],
                sensitivity,
            )
        ],
    )
    # PGFPlots reads whitespace-delimited numeric data with headers.
    for name in ["figure19", "figures20_21"]:
        data = results(name)
        lines = [" ".join(data[0])] + [" ".join(d.values()) for d in data]
        (tmp / (name + ".dat")).write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    subprocess.run(["Rscript", "--vanilla", "reproduce.R"], cwd=HERE, check=True)
    with tempfile.TemporaryDirectory() as temp:
        tmp = Path(temp)
        render_tables(tmp)
        shutil.copy(HERE / "report.tex", tmp)
        for _ in range(2):
            proc = subprocess.run(
                [
                    "pdflatex",
                    "-interaction=nonstopmode",
                    "-halt-on-error",
                    "report.tex",
                ],
                cwd=tmp,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            if proc.returncode:
                print(proc.stdout[-2600:])
                raise SystemExit(proc.returncode)
        for line in proc.stdout.splitlines():
            if "Overfull" in line or "Output written" in line or "Warning" in line:
                print(line)
        shutil.copyfile(tmp / "report.pdf", OUT)
    print(f"Wrote {OUT}")
