# Section 6 and Appendix A of Kuptsov et al., DOI 10.1016/j.comnet.2014.09.008.
# Run with Rscript --vanilla reproduction/reproduce.R. Requires only base R.
script <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE))
here <- dirname(normalizePath(script))
input <- function(name) read.csv(file.path(here, "inputs", paste0(name, ".csv")))
dir.create(file.path(here, "results"), showWarnings = FALSE)
save_csv <- function(x, name) {
  write.csv(x, file.path(here, "results", paste0(name, ".csv")), row.names = FALSE)
}

# Microseconds, bytes and slots. W is the symbol E[CW] in Eqs. (1)-(3).
tn <- 9
CWmin <- 16
k <- 7
stages <- 0:(k - 1)
root <- function(f, a, b) {
  uniroot(f, c(a, b), tol = 1e-14, check.conv = TRUE)$root
}

# Use the weighted sums from Appendix A to avoid removable singularities in
# (1) and (2). Collision probability is per slot as in (6).
mean_window <- function(r, pc, protocol) {
  weights <- pc^stages
  weights <- weights / sum(weights)
  counters <- (CWmin * r^stages - 1) / 2
  if (protocol == "rollback") return(sum(weights * rev(counters)))
  stopifnot(protocol == "penalty")
  (sum(weights * counters) + (1 - pc) * counters[k]) / (2 - pc)
}

# Independent evaluation of the printed forms in the range of the solutions.
printed_window <- function(r, c, protocol) {
  if (protocol == "rollback") {
    return(CWmin/2 * (1-c)/(1-c^k) * (c^k-r^k)/(c-r) - 0.5)
  }
  ((1-c)/(1-c^k) * (CWmin * ((c*r)^k-1)/(c*r-1) -
      (r^(k-1)*CWmin-1)*(c^k-1)) - 1) / (2*(2-c))
}

# All rates are for the nominal timing only. S (bytes) * 8 / time (us) = Mb/s.
throughput <- function(p, N, bo_us) {
  pn <- (1-p)^N
  ps <- N*p*(1-p)^(N-1)
  pc <- 1-pn-ps
  1540*8*ps/(ps*(322+bo_us) + pc*(292+bo_us) + pn*tn)
}

# Three separate questions:
# constant   : Eq. (8) with the base collision duration alone
# plug_in    : Eq. (8) with BO = tn * W/2 inserted after differentiation
# derivative : differentiate Eq. (7) with that BO varying in both durations
solve_case <- function(N, base_us, mode) {
  stopifnot(mode %in% c("constant", "plug_in", "derivative"))
  bo <- function(p) if (mode == "constant") 0 else tn*(1/p-0.5)
  equation <- function(p) {
    if (p == 0) return(if (mode == "derivative") -tn*(N+1) else -tn)
    qNm1 <- expm1(N*log1p(-p))
    value <- (base_us+bo(p))*(N*p+qNm1) - tn*(1+qNm1)
    if (mode == "derivative") value <- value + tn*(1-p)*qNm1/p
    value
  }
  pt <- root(equation, 0, 1)
  W <- 2/pt-1
  pn <- (1-pt)^N
  ps <- N*pt*(1-pt)^(N-1)
  pc <- 1-pn-ps
  stopifnot(min(pn, ps, pc) > 0, W >= (CWmin-1)/2)
  solve_r <- function(protocol) {
    root(function(r) mean_window(r, pc, protocol) - W, 1, 4)
  }
  penalty <- solve_r("penalty")
  rollback <- solve_r("rollback")
  err_r <- max(abs(c(printed_window(penalty, pc, "penalty"),
                     printed_window(rollback, pc, "rollback")) - W))
  tc <- base_us+bo(pt)
  err_p <- (N*pt-1)/(1-pt)^N - (tn-tc)/tc
  if (mode == "derivative") {
    err_p <- err_p - tn*(1-pt)*(1-pn)/(pt*tc*pn)
  }
  # Check Eq. (7) directly, holding BO fixed for the plug-in calculation.
  # Maximizing the success/time ratio is independent of S and ts0-tc0.
  direct <- function(p) {
    b <- if (mode == "derivative") bo(p) else bo(pt)
    s <- N*p*(1-p)^(N-1)
    idle <- (1-p)^N
    s / ((1-idle)*(base_us+b)+tn*idle)
  }
  peak <- optimize(direct, c(1e-8, 1-1e-8), maximum = TRUE, tol = 1e-13)$maximum
  stopifnot(err_r < 1e-8, abs(err_p) < 1e-10, abs(pt-peak) < 1e-7)
  data.frame(N, base_us, mode, pt, pn, ps, pc, W, bo_us = bo(pt), tc_us = tc,
             penalty, rollback, window_error = err_r, equation_error = abs(err_p),
             direct_pt_error = abs(pt-peak))
}

run <- function(counts, base, mode) {
  do.call(rbind, lapply(counts, solve_case, base_us = base, mode = mode))
}
constant <- run(2:50, 292, "constant")
nominal <- run(2:50, 292, "plug_in")
variable <- run(2:50, 292, "derivative")
pen <- run(2:12, 366, "plug_in")
rb <- run(2:12, 345, "plug_in")
solutions <- rbind(constant, nominal, variable, pen, rb,
                   run(2:12, 366, "constant"), run(2:12, 345, "constant"))
save_csv(solutions, "solutions")

# Re-run the supplied baseline unmodified. It overwrites or_rollback.pdf
# in its working directory, so use a private temporary directory.
run_original <- function() {
  source_path <- normalizePath(file.path(here, "..", "wifi_approximation.R"))
  original <- new.env()
  tmp <- tempfile("baseline-")
  dir.create(tmp)
  old <- setwd(tmp)
  on.exit({setwd(old); unlink(tmp, recursive = TRUE)})
  invisible(capture.output(sys.source(source_path, envir = original)))
  expts <- grep("^experimental", readLines(source_path), value = TRUE)
  observed <- lapply(expts, function(line) eval(parse(text = line), envir = original))
  data.frame(N = original$N, integer_W = original$OECW,
             labeled_penalty = original$or, labeled_rollback = original$orp,
             experiment_penalty = observed[[1]], experiment_rollback = observed[[2]])
}
legacy <- run_original()
stopifnot(all(legacy$N == 2:12))
for (i in seq_len(nrow(legacy))) {
  grid <- 3:300
  best <- grid[which.max(throughput(2/(grid+1), legacy$N[i], 0))]
  stopifnot(legacy$integer_W[i] == best)
}

tab <- input("table3")
fig <- input("figures")
read_series <- function(id, protocol_name, type = "theory") {
  d <- fig[fig$figure == id & fig$protocol == protocol_name & fig$series == type, ]
  stopifnot(identical(d$N, if (id == 19) 2:50 else 2:12))
  d$r
}
stopifnot(identical(tab$N, 2:12),
          all(legacy$experiment_penalty == read_series(20, "penalty", "experiment")),
          all(legacy$experiment_rollback == read_series(21, "rollback", "experiment")))
j <- seq_len(nrow(tab))
table3 <- data.frame(
  N = tab$N, fixed_paper = tab$CW_fixed, fixed_solved = constant$W[j],
  fixed_delta = constant$W[j]-tab$CW_fixed, W_paper = tab$E_CW,
  W_292 = nominal$W[j], W_366 = pen$W, W_366_delta = pen$W-tab$E_CW,
  penalty_paper = tab$penalty, penalty_292 = nominal$penalty[j],
  penalty_delta = nominal$penalty[j]-tab$penalty, rollback_paper = tab$rollback,
  rollback_292 = nominal$rollback[j], rollback_delta = nominal$rollback[j]-tab$rollback)
save_csv(table3, "table3")
save_csv(legacy, "original_R")
fig19 <- data.frame(N = nominal$N)
for (protocol in c("penalty", "rollback")) {
  plotted <- read_series(19, protocol)
  fig19[[paste0(protocol, "_plotted")]] <- plotted
  fig19[[paste0(protocol, "_292")]] <- nominal[[protocol]]
  fig19[[paste0(protocol, "_delta")]] <- nominal[[protocol]] - plotted
  fig19[[paste0(protocol, "_constant")]] <- constant[[protocol]]
}
save_csv(fig19, "figure19")
figs <- data.frame(
  N = tab$N, penalty_plotted = read_series(20, "penalty"),
  penalty_366 = pen$penalty, penalty_experiment = legacy$experiment_penalty,
  rollback_plotted = read_series(21, "rollback"), rollback_345 = rb$rollback,
  rollback_366 = pen$rollback, rollback_experiment = legacy$experiment_rollback)
save_csv(figs, "figures20_21")

# Invert the plotted points without choosing a base duration. First recover W
# from the plotted factor, then rearrange Eq. (8) and subtract the assumed BO.
infer_base <- function(N, W) {
  p <- 2/(W+1)
  tn*(1-p)^N/(N*p-1+(1-p)^N) - tn*W/2
}
invert_marker <- function(N, r, protocol) {
  gap <- function(W) {
    p <- 2/(W+1)
    pc <- 1-(1-p)^N-N*p*(1-p)^(N-1)
    mean_window(r, pc, protocol)-W
  }
  root(gap, (CWmin-1)/2, 1e4)
}
implied <- subset(fig, series == "theory", select = -series)
implied$W <- with(implied, mapply(invert_marker, N, r, protocol))
implied$base_us <- with(implied, infer_base(N, W))
save_csv(implied, "implied_timing")

# Compare identical timing functions when checking optimality.
sensitivity <- do.call(rbind, lapply(list(constant, nominal, variable), function(s) {
  data.frame(N = s$N, mode = s$mode, W = s$W, penalty = s$penalty,
             rollback = s$rollback, Mbps_constant = throughput(s$pt, s$N, 0),
             Mbps_variable = throughput(s$pt, s$N, tn*s$W/2))
}))
save_csv(sensitivity, "timing_sensitivity")

compare <- function(target, model, x, reference) {
  stopifnot(length(x) == length(reference), all(is.finite(x-reference)))
  d <- x-reference
  data.frame(target, model, count = length(d), bias = mean(d), MAE = mean(abs(d)),
             RMSE = sqrt(mean(d^2)), max_abs = max(abs(d)), N_at_max = which.max(abs(d))+1)
}
metrics <- rbind(
  compare("T3_fixed", "constant_292", constant$W[j], tab$CW_fixed),
  compare("T3_expected", "plug_in_292", nominal$W[j], tab$E_CW),
  compare("T3_expected", "plug_in_366", pen$W, tab$E_CW),
  compare("F20_theory", "plug_in_366", pen$penalty, figs$penalty_plotted),
  compare("F21_theory", "plug_in_345", rb$rollback, figs$rollback_plotted),
  compare("F21_theory", "plug_in_366", pen$rollback, figs$rollback_plotted),
  compare("F20_experiment", "plug_in_366", pen$penalty, figs$penalty_experiment),
  compare("F21_experiment", "plug_in_345", rb$rollback, figs$rollback_experiment),
  compare("F21_experiment", "plug_in_366", pen$rollback, figs$rollback_experiment))
for (protocol in c("penalty", "rollback")) {
  for (s in list(nominal, constant)) {
    metrics <- rbind(metrics,
      compare(paste0("T3_",protocol), s$mode[1], s[[protocol]][j], tab[[protocol]]),
      compare(paste0("F19_",protocol), s$mode[1], s[[protocol]], read_series(19,protocol)))
  }
  metrics <- rbind(metrics,
    compare(paste0("T3_",protocol), "original_R_label",
            legacy[[paste0("labeled_",protocol)]], tab[[protocol]]))
}
save_csv(metrics, "metrics")
matches <- sum(round(nominal$penalty[j], 2) == tab$penalty) +
           sum(round(nominal$rollback[j], 2) == tab$rollback)
stopifnot(matches == 21, max(abs(fig19$penalty_delta), abs(fig19$rollback_delta)) < .001,
          max(abs(pen$penalty-figs$penalty_plotted), abs(pen$rollback-figs$rollback_plotted)) < .001)
cat("Table 3 factors matching to two decimals:", matches, "of 22\n")
print(metrics, digits = 5, row.names = FALSE)
print(sapply(solutions[c("window_error","equation_error","direct_pt_error")], max))
