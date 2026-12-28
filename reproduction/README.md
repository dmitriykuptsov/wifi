# Wireless backoff reproduction

[Read the four-page comparison](../backoff-report.pdf). The reference is the supplied proof of [Kuptsov et al. (2014)](https://doi.org/10.1016/j.comnet.2014.09.008), Section 6, Tables 2–3, Figures 19–21 and Appendix A.

## Rerun

From the directory containing `backoff-measure.pdf` and `wifi_approximation.R`, run the numerical comparison using base R.

```sh
Rscript --vanilla reproduction/reproduce.R
```

To rebuild the PDF, run the following command. It runs the R comparison again, generates the tables and plots from the CSV files, and uses pdfLaTeX twice in a temporary directory. The output goes to `backoff-report.pdf`. Interpretive text in `report.tex` refers to the supplied paper and settings.

```sh
python3 reproduction/build_report.py
```

The input markers are included. To extract them again from this specific PDF using Poppler, run the following command before rebuilding.

```sh
python3 reproduction/extract_figures.py
```

Tested with R 4.1.0, Python 3.13 (standard library), Poppler's `pdftocairo` and TeX Live 2021. The PDF build uses PGFPlots, Source Sans Pro, Source Serif Pro, Inconsolata, newtxmath and the other LaTeX packages listed at the top of `report.tex`. No network access is needed. The numerical run executes the supplied `wifi_approximation.R` in a temporary directory so its call to `pdf()` leaves the existing plot intact.

## Inputs and comparison

- `inputs/table3.csv` transcribes all 11 rows on page 15, including the entries 82.87 and 1.11. The paper attributes the fixed-window column to prior work.
- `inputs/figures.csv` contains the 98 theoretical markers from Figure 19 and 22 theoretical and 22 experimental markers from Figures 20–21. The extractor transforms SVG marker bounding boxes to page coordinates, excludes legend symbols, calibrates using the horizontal grid lines and assigns observations to integer station counts. Six decimals are retained for diagnostics. Use 0.001 in the factor as a practical plot comparison tolerance. The experimental values are on a 0.1 grid and all match the original R vectors.
- `results/table3.csv`, `results/figure19.csv` and `results/figures20_21.csv` give the pointwise comparisons. Numeric suffixes 292, 345 and 366 are base collision durations in microseconds. Signed differences are computed minus reference.
- `results/original_R.csv` preserves the original R plot labels. The script uses the rollback expression for the series labeled penalty and the penalty expression for the series labeled rollback. The first expression also has a sign error. The plot labels are left as supplied to expose the discrepancy.
- `results/metrics.csv` gives bias, mean absolute error, root mean squared error, maximum absolute error and its station count. The reference is named in the target column. For Table 3 and Figure 19, unsuffixed models use 292 microseconds. Window errors are in slots and factor errors are dimensionless.

## Timing and checks

`results/solutions.csv` contains all roots, probabilities, effective collision durations and numerical diagnostics. The script solves Eq. (8) or its variable-duration counterpart and then inverts the two Appendix A sums. It uses the per-slot collision probability in Eq. (6), seven stages, a minimum window of 16 and a 9 microsecond slot. The packet size scales throughput and drops out of Eq. (8).

| Mode | Treatment of the backoff time B |
| --- | --- |
| constant | Hold Table 2 durations fixed, or use the indicated base collision time alone for the measurement comparison. |
| plug_in | Insert B = 9W/2 microseconds into Eq. (8) with W = 2/p − 1. This inferred rule reproduces Figure 19. |
| derivative | Insert the same variable B in both busy durations before differentiating Eq. (7). This is a sensitivity check. |

`results/timing_sensitivity.csv` evaluates each solution under both throughput formulas at nominal timing. Compare solutions within a given throughput column. `results/implied_timing.csv` recovers the window from each theory marker, rearranges Eq. (8) for the collision time, and subtracts the inferred backoff. Inversion amplifies marker error, especially for large station counts.

The R script checks each root against the printed closed forms and a direct scalar maximization of the success/time ratio. For the plug-in calculation that maximization holds the inferred duration fixed at the solution. It also verifies the original integer window search, measured vectors, Table 3 agreement count and figure tolerances. The results reproduce published numerical outputs. They do not establish which code generated the original plots or reconstruct the raw measurements.
