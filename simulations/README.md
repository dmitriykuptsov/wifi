# Simulating penalty and rollback backoff

## Web simulator

From the project directory, start the local server with Python 3.10 or newer. It uses only the standard library.

```sh
python3 simulations/web.py
```

Open [WiFi Lab](http://127.0.0.1:8000/). Use `--port 8001` to change the port. Press Ctrl+C in the terminal to stop the server.

The page runs an initial eight-node Penalty trial. Choose **Standard backoff**, **Penalty backoff**, **Rollback backoff** or **Fixed window**, set 2–12 nodes and select **Run simulation**. Every node always has data to send. The diagram shows the selected network. Hover over or tap a node after a run to see its successful transmissions. The moving dots illustrate traffic and do not represent individual measured events.

Each run uses Case 1 frozen counters, a fresh seed, 4,000 warm-up busy slots and 150,000 measured busy slots. A collision counts once regardless of how many nodes transmit together.

**Collision probability per busy slot** appears as a percentage next to each count. The theoretical probability is `p_collision_slot / (p_success + p_collision_slot)`. The simulated probability is `collisions / 150000`. The difference is simulated minus theoretical in percentage points (pp). Only the displayed theoretical count is rounded to a whole number. The CSV includes both probabilities as fractions from 0 to 1.

**Maximum throughput** is the highest predicted aggregate rate on the study grid for the selected node count. Penalty and Rollback search factors 1.00–2.60 in steps of 0.01. Fixed window searches integer widths 2–160. Standard uses binary exponential backoff at a fixed factor of 2, so its result is the predicted saturation rate at the selected node count. Its graph compares node counts. The simulated rate comes from a fresh trial at the displayed setting and can exceed the prediction slightly.

**Run history** keeps previous trials until the page reloads. **Export CSV** saves the displayed run with the unrounded prediction, measured counts, per-node successes and seed. To repeat a trial using `simulate`, pass its seed, node count, protocol, warm-up, busy slot count as `events`, and applicable `r` or `fixed_width`.

## Study and reports

[Simulation report](results/simulation.pdf) · [Windows and mean draws for 2–12 stations](results/windows.csv) · [Fixed-window trials](results/fixed.csv) · [Factors and throughput](results/peaks.csv)

**Case 1 with frozen counters** · [Four-page report](results/case1/case1.pdf) · [Mathematical derivation](CASE1.md) · [Predicted factors and validation](results/case1/peaks.csv)

This Python study maximizes **Equation (7)** in [Kuptsov et al. (2014)](../backoff-measure.pdf), Section 6. It tests the revised rule `p_t = 1/(E[CW] + 1)` with independent attempts and two explicit countdown protocols. In Case 1, waiting stations freeze and resume their countdowns. In Case 2, everyone draws again after each busy slot. Case 2 is a possible simplifying assumption for the analytical model. The study makes no claim that the paper's firmware discarded residual counters.

The report lists both of Table 3's window columns alongside a fixed-window search on page 2. Page 3 gives optimal attempt probabilities. Pages 4 and 5 compare steady-state widths and draws at the revised, simulated and published factors. Pages 6 and 7 compare the factors with theory and testbed measurements. Pages 8–10 give the exact fixed-window calculation for Case 2, simulations for both backoff protocols and a comparison with Case 1.

Pages 11–14 develop the Case 1 model further. They separate eligible and global rates, calculate the stationary retry weights and maximize Equation (7) over r. This is the recommended calculation for frozen counters. The earlier pages retain the independent-attempt benchmark for comparison.

## Run from the project directory

Python 3.10+ and the standard library suffice for simulation and tests. Plotting additionally uses Matplotlib. The included results were produced with Python 3.13.2 and Matplotlib 3.10.0.

```sh
# Quick check of one station count. Use a separate directory to preserve the full run.
python3 simulations/run_study.py --stations 12 --step 0.1 --events 5000 --check-events 15000 --out simulations/quick
python3 simulations/plot_results.py --results simulations/quick

# Reproduce the included study and report.
python3 simulations/run_study.py
python3 simulations/run_study.py --max-r 2.0 --step 0.01 --repeats 10 --events 30000 --check-events 150000 --warmup 4000 --slots 250000 --seed 20261230 --out simulations/results/refined
python3 simulations/fixed_window.py
python3 simulations/redraw.py
python3 simulations/run_frozen.py
python3 simulations/plot_results.py
python3 -m unittest discover -s simulations -v
```

Use `python3 simulations/run_study.py --help` for options. For instance, `--stations 2 6 12 --protocols rollback` runs one protocol at three station counts. The PDF comparison requires both protocols. To explore other airtimes, set `--idle-us`, `--success-us`, `--collision-us` and `--frame-bytes` together as appropriate. Changing bytes alone rescales rates without changing airtimes.

To run one configuration from Python in the project directory, call `simulate` with a protocol and factor or fixed width.

```python
from simulations.backoff import simulate

counts = simulate(12, "penalty", 1.52, events=80_000, warmup=2_000, seed=42)
print(counts.metrics())
print(counts.state_attempts, counts.state_failures)
print(simulate(12, "fixed", fixed_width=100, seed=42).metrics())
```

## What the simulation does

- All N stations always have a frame ready, hear each other and use identical Table 2 durations. The only failure is collision. There is no rate adaptation, capture, hidden-terminal effect, TCP feedback or queue depletion.
- The width at stage i is 16 times r raised to i, rounded to the nearest integer with halves rounded up. The draw is uniform from 0 through width minus one. The maximum stage is 6. A packet is dropped after seven failed attempts including its initial attempt.
- **Standard** starts every frame at stage 0 and advances one stage after each collision. Its factor is always 2. Counter draws range from 0–15 initially to 0–1,023 at stage 6. Call `simulate(8, "standard")` for an eight-node trial. The original paper comparison scripts continue to sweep Penalty and Rollback.
- **Rollback** starts at stage 6, moves down one stage on failure and returns to 6 for each new frame.
- **Penalty** starts at stage 0. Success on the first attempt of a normal frame penalizes the next frame. Every attempt of that penalized frame uses stage 6. Its successor is always normal. Normal retries move up one stage. This follows Figure 2 and Appendix A.
- The scheduler advances a shared clock by the minimum remaining counter. Each tick is an idle slot. All stations at zero transmit together. One transmitter succeeds, and two or more collide. Only transmitters update their retry and penalty states. New zero draws are eligible at the next contention opportunity.
- In Case 1 the other counters freeze throughout a busy slot. Warm-up preserves all states and unfinished countdowns. In Case 2 every station independently samples from its current window at the start of every round. Warm-up preserves protocol states.
- The tests replay a slower, one-slot-at-a-time simulator with the same random draws, check a hand-worked trace, exercise drops and frozen counters, and check Equation (7) against a dense probability grid.

## How the optimum is estimated

For idle, success and collision counts I, S and C, the simulated aggregate frame rate in Mb/s is

```text
F = 8 × 1540 × S / (9 × I + 322 × S + 292 × C).
```

Dividing every count by I + S + C gives the slot probabilities in Equation (7). Backoff time is already present in I. The busy durations exclude countdown time. A collision consumes one busy slot regardless of how many stations transmit.

The default search compares five independent runs of 20,000 busy slots per setting after 2,000 warm-up events. For each protocol and N from 2 through 12, it selects the highest mean F on the grid 1.00 through 2.60 in increments of 0.02. The coarse comparison restricts this grid to the paper's 1.2 through 2.6 in increments of 0.1. At r = 1 every width equals 16, an important control outside the experimental range.

The grid selection, its neighbors, the coarse selection, the three model predictions, and the paper's factors are evaluated on five **fresh** runs of 80,000 busy slots each. Equal factors reuse the same confirmation runs. Standard errors are the sample standard deviation of replicate rates divided by the square root of the replicate count. Neighbors or analytical candidates can exceed a grid choice on fresh trials. Treat the selected r as an estimate at the stated resolution. Each seed depends on the phase, station count, protocol, factor, repeat and master seed. Changing the worker count or running a subset preserves the results.

### Mean draw and equivalent fixed width

For a uniform counter with W possible values, the expected draw at that stage is (W − 1)/2. This is the quantity averaged in the Appendix A derivation of Equation (1). We call its mean per attempt b and interpret the revised E[CW] as b. At a fixed N and r the steady-state expectation can be constant even as individual widths and draws vary. Sampling the residual counters at a random time would answer a different question.

In Case 1 each completed countdown uses its draw in idle slots plus one attempt slot. This gives `p_eligible = 1/(b + 1) = 2/(mean_width + 1)`. The earlier width conversion and the revised rule therefore yield the same target. The global rate also includes frozen slots. Section 6 uses an independent attempt probability in every channel slot, so substituting the eligible rate there remains an approximation.

`model.py` maximizes Equation (7) directly by golden-section search over per-station probability p. Under independent attempts, idle probability is (1 − p)^N, success probability is Np(1 − p)^(N−1), and collision probability is the remainder. The optimum p* is shared by both protocols. Its equivalent width is W* = 2/p* − 1. The three calculations invert the seven-stage Appendix A sums by bisection with continuous widths.

| Label | Target for the Appendix A sum | Retry probability |
| --- | --- | --- |
| literal | 2/p* − 1 | Collision in a channel slot |
| revised | 1/p* − 1 | Collision in a channel slot |
| conditional | 1/p* − 1 | Collision given the station attempts, 1 − (1 − p*)^(N−1) |

At N = 2 the target width is about 12.39, below the minimum 16. The revised and conditional calculations return the feasible boundary r = 1. The revised mean becomes 7.5 and p becomes 2/17. The independent experiment runs five trials of 200,000 global slots per setting at the feasible probability. It checks the calculation under the assumed independence. The separate countdown simulation tests the prediction.

The paper's Table 3 factors and Figures 20–21 peaks come from [the transcribed inputs](../reproduction/inputs/). The printed rule here uses the same fixed airtimes as the revised rule to isolate the numerator change. The paper includes backoff in the duration expressions, and its figures use empirical timings. These choices matter when comparing against the published factors. No solver outputs from the earlier reproduction enter this study.

### Case 1 with frozen counters

The [Case 1 solver](frozen_model.py) counts successes and collisions per idle tick, accounts for immediate zero redraws and solves for the state weights at each r. The exact counting identities are `p_eligible = 1/(b + 1)` and `p_global = p_idle/b`. Independence across stations immediately after an idle tick is exact for a constant width and approximate with adaptive windows. See [CASE1.md](CASE1.md) for the recurrence.

To update Case 1 alone with the included reference runs, execute `python3 simulations/run_frozen.py` followed by `python3 simulations/plot_results.py`. The new solver chooses factors before using any simulation results. It then checks the predictions on new countdown trials and compares with the existing refined sweep.

### Fixed-window search

`fixed_window.py` holds W constant on every retry and searches all integers from 2 through 160 at nominal timings. This covers the two-station fixed width below 16. It also reports the best sampled width subject to W ≥ 16. Five seeds per setting use 2,000 warm-up events followed by 15,000 busy slots for the search, 50,000 for refinement around the initial winner and rounded analytical target, and 120,000 for independent confirmation. The selected width can lose to another candidate on fresh trials when the peak is broad. The paper's fixed widths are rounded to the nearest integer for confirmation.

### Case 2 with a fresh draw for everyone

Let M be the minimum of the N draws in a round and K the number of stations tied at that minimum. Two counters of 3 and 7 consume three idle slots and one success slot. The second station discards the remaining four slots and draws again from its unchanged stage. A tie consumes one collision slot and counts all tied stations as transmitters. Summing counts over stationary rounds gives

```text
per-station attempts per global slot = E[K] / (N × (1 + E[M]))
idle, success, collision fractions   = (E[M], P(K = 1), P(K > 1)) / (1 + E[M])
```

The three fractions enter Equation (7) directly. Independence of the draws at the start of a round does not imply independent transmitters in an arbitrary slot. The elapsed idle slots reveal information about every pending counter. One average draw per station is insufficient to determine these fractions.

For independent uniform draws from a common fixed width W, the sums below follow by conditioning on the minimum. A successful transmitter has a strictly smaller counter than each other station. All ties at the minimum count toward attempts.

```text
E[M]     =       sum((j/W)^N,       j = 1 ... W−1)
P(K = 1) = N/W × sum((j/W)^(N−1),   j = 0 ... W−1)
E[K]     = N/W × sum((j/W)^(N−1),   j = 1 ... W)
```

For N = 2 and W = 16 this gives 1/11 attempts per station per global slot, while 1/(7.5 + 1) gives 2/17. At N = 12 and W = 100 the rates are 1.078% and 1.980%. The best fixed W in the exact Case 2 search over 2–160 is 54 for N = 12. The stage-dependent simulations average actual round outcomes because stations can have different widths.

`redraw.py` uses the same 1.00–2.60 grid, step 0.02, trial sizes and nominal timings as the main sweep, with separate seeds. It checks the fixed-window formula by simulation at the rounded paper width, the exact search winner and W = 16. In the redraw CSVs, `mean_draw` includes every sampled counter, including discarded ones, and `mean_min` counts idle slots per round. Means over completed countdowns in Case 1 and all draws in Case 2 have different sampling rules.

## Reading the data

| File | Contents |
| --- | --- |
| [settings.csv](results/settings.csv) | Model inputs, run lengths, search limits and seed |
| [case1/peaks.csv](results/case1/peaks.csv) and [case1/fixed.csv](results/case1/fixed.csv) | Analytical choices and fresh trials for adaptive and fixed widths |
| [case1/at_revised.csv](results/case1/at_revised.csv) | Earlier independent model, new model and simulation at identical factors |
| [case1/sweep.csv](results/case1/sweep.csv) and [case1/errors.csv](results/case1/errors.csv) | Predictions for all 3,542 settings and errors over the 2,222 points shared with the refined simulation |
| [windows.csv](results/windows.csv) | Paper, analytical and fixed-window results plus both simulated protocols at the paper, revised and grid factors |
| [fixed.csv](results/fixed.csv) and [fixed_trials.csv](results/fixed_trials.csv) | Fixed-window selections, confirmation statistics and all trial means by width and phase |
| [persistent.csv](results/persistent.csv) | Independent station attempts at the revised probability |
| [refined/peaks.csv](results/refined/peaks.csv) | Second sweep with a 0.01 step, ten seeds and 150,000 validation events per trial |
| [redraw/peaks.csv](results/redraw/peaks.csv) and [redraw/checks.csv](results/redraw/checks.csv) | Case 2 selected factors, new trials at model and paper factors and diagnostics |
| [redraw/fixed.csv](results/redraw/fixed.csv) | Exact round probabilities and simulation checks with fixed windows in Case 2 |
| [sweep.csv](results/sweep.csv) | Mean rates, window and attempt diagnostics across the grid |
| [peaks.csv](results/peaks.csv) | One row per station count and protocol, with analytical predictions and confirmation rates |
| [checks.csv](results/checks.csv) | Confirmation results by factor source including the two adjacent grid points where available |
| [replicates.csv](results/replicates.csv) | Counts, diagnostics and individual seeds for each distinct confirmation run |

`mean_width` and `mean_counter` average over actual transmission attempts. A counts every participant in a collision as well as each successful attempt.

- `p_global = A / (N × (I + S + C))` includes stations frozen by someone else's transmission.
- `p_eligible = A / (N × I + A)` counts each station's countdown slots and own attempts. This denominator makes the relationship to the mean counter explicit. By countdown conservation, it approaches 1/(mean counter + 1) for long runs.
- `p_from_width` applies 2/(x + 1) to the measured mean width. `p_from_counter_as_width` applies that formula to the mean draw to isolate the convention.
- `p_collision_slot = C / (I + S + C)` measures collisions per channel slot. `q_collision_attempt = (A − S) / A` measures failed attempts per attempt.
- `appendix_slot` and `appendix_attempt` are predicted mean draws using each measured collision rate in the Appendix A sums. Their agreement with the observed counter tests the constant retry-probability approximation.
- `paper_mbps` and `measured_mbps` are simulated throughput at the published theoretical and experimental factors. They do not represent new testbed measurements.

Across 22 station and protocol combinations in Case 1, changing the numerator from 2 to 1 reduced the mean absolute difference in r from 0.160 to 0.011 against the main countdown grid and from 0.157 to 0.013 against the finer grid. Against the testbed peaks the difference increased from 0.243 to 0.411. The change alone does not explain the testbed measurements.
