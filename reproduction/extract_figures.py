"""Read page 15's vector markers in backoff-measure.pdf using Poppler's SVG export."""

import csv
import math
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "backoff-measure.pdf"
# Page-specific axis limits from the printed ticks. The Fig. 19 right border
# corresponds to 51 (one horizontal step past the last observation).
AXES = {19: (51, 3.0, 5), 20: (13, 2.2, 6), 21: (13, 2.0, 5)}


def paths():
    with tempfile.TemporaryDirectory() as tmp:
        svg = Path(tmp) / "p15.svg"
        subprocess.run(
            ["pdftocairo", "-f", "15", "-l", "15", "-svg", str(SOURCE), str(svg)],
            check=True,
        )
        doc = ET.parse(svg)
    for path in doc.iter("{http://www.w3.org/2000/svg}path"):
        style = dict(
            pair.split(":", 1)
            for pair in path.get("style", "").split(";")
            if ":" in pair
        )
        attr = {**path.attrib, **style}
        color = attr.get("stroke", "")
        if not color.startswith("rgb("):
            continue
        rgb = tuple(round(float(v)) for v in re.findall(r"[\d.]+", color))
        kind = {(75, 75, 75): "grid", (0, 0, 55): "blue", (55, 0, 0): "red"}.get(rgb)
        if not kind:
            continue
        # These paths contain absolute coordinates. The extrema of the circle
        # control points coincide with the extrema of the marker bounding box.
        d = attr["d"]
        xy = [float(v) for v in re.sub("[MLCZ,]", " ", d).split()]
        a, b, c, e, dx, dy = map(
            float,
            attr["transform"]
            .removeprefix("matrix(")
            .rstrip(")")
            .replace(",", " ")
            .split(),
        )
        vertices = [
            (a * x + c * y + dx, b * x + e * y + dy) for x, y in zip(xy[::2], xy[1::2])
        ]
        xs, ys = zip(*vertices)
        x, y = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        fig = 21 if x > 300 else 19 if y < 400 else 20
        yield fig, kind, x, y, max(xs) - min(xs), max(ys) - min(ys), d


def extract():
    data = list(paths())
    rows = []
    for fig, (xmax, ymax, ngrid) in AXES.items():
        grid = [
            (x - w / 2, x + w / 2, y)
            for f, kind, x, y, w, h, d in data
            if f == fig and kind == "grid" and w > 140 and h < 0.01
        ]
        assert len(grid) == ngrid, (fig, grid)
        left, right, bottom = max(grid, key=lambda row: row[2])
        # Grid includes both bounds in Fig. 19. The other two use a
        # black top border, with the last gray line one tick below it.
        unit = (bottom - min(row[2] for row in grid)) / (
            (ymax - 1) if fig == 19 else (ymax - 1.2)
        )
        observed = {}
        for f, color, x, y, w, h, d in data:
            if f != fig or color == "grid" or ("Z" not in d and d.count("L") < 4):
                continue
            # Reject larger legend symbols.
            if not (
                2.6 < w < (3.4 if fig == 19 or color == "blue" else 4.1)
                and abs(w - h) < 0.08
            ):
                continue
            n = 1 + (x - left) * (xmax - 1) / (right - left)
            r = 1 + (bottom - y) / unit
            assert abs(n - round(n)) < 0.02 and 1 < r < ymax
            key = (round(n), color)
            assert key not in observed
            observed[key] = r
        assert len(observed) == 2 * (xmax - 2), (fig, len(observed))
        for n in range(2, xmax):
            for color in ("blue", "red"):
                r = observed[n, color]
                protocol = (
                    "penalty"
                    if (fig == 20 or (fig == 19 and color == "blue"))
                    else "rollback"
                )
                series = "experiment" if (color == "red" and fig != 19) else "theory"
                if series == "experiment":
                    assert math.isclose(r, round(r, 1), abs_tol=0.001)
                    r = round(r, 1)
                rows.append([fig, n, protocol, series, round(r, 6)])
    return rows


if __name__ == "__main__":
    out = HERE / "inputs" / "figures.csv"
    rows = extract()
    with out.open("w", newline="") as fp:
        writer = csv.writer(fp, lineterminator="\n")
        writer.writerow(["figure", "N", "protocol", "series", "r"])
        writer.writerows(rows)
    print(f"Extracted {len(rows)} markers to {out}")
