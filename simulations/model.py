"""Independent-attempt benchmark. The stochastic simulation never calls this code."""

from backoff import (
    MIN_WIDTH,
    NOMINAL,
    PROTOCOLS,
    STAGES,
    attempt_from_counter,
    equation7,
)


def probabilities(n, p):
    idle = (1 - p) ** n
    success = n * p * (1 - p) ** (n - 1)
    collision = 1 - idle - success
    q = 1 - (1 - p) ** (n - 1)
    return idle, success, collision, q


def optimal_p(n, timing=NOMINAL):
    """Maximize Equation (7) itself by golden-section search over p in [0,1]."""
    if n < 1:
        raise ValueError("Need at least one station")
    if n == 1:
        return 1.0

    def objective(p):
        return equation7(*probabilities(n, p)[:3], timing)

    lo, hi = 0.0, 1.0
    fraction = (5**0.5 - 1) / 2
    x, y = hi - fraction, lo + fraction
    fx, fy = objective(x), objective(y)
    while hi - lo > 1e-12:
        if fx < fy:
            lo, x, fx = x, y, fy
            y = lo + fraction * (hi - lo)
            fy = objective(y)
        else:
            hi, y, fy = y, x, fx
            x = hi - fraction * (hi - lo)
            fx = objective(x)
    return (lo + hi) / 2


def appendix_counter(protocol, r, c):
    """Mean draw in Appendix A with continuous widths and retry probability c."""
    weights = [c**i for i in range(STAGES)]
    means = [(MIN_WIDTH * r**i - 1) / 2 for i in range(STAGES)]
    if protocol not in PROTOCOLS:
        raise ValueError(protocol)
    if protocol == "rollback":
        means.reverse()
    avg = sum(w * b for w, b in zip(weights, means)) / sum(weights)
    if protocol == "rollback":
        return avg
    return (avg + (1 - c) * means[-1]) / (2 - c)


def invert(protocol, c, target):
    """Match the target counter, returning a boundary flag if r >= 1 binds."""
    lo, hi = 1.0, 2.0
    if target <= appendix_counter(protocol, lo, c):
        return lo, target < appendix_counter(protocol, lo, c)
    while appendix_counter(protocol, hi, c) < target:
        hi *= 2
    for _ in range(50):
        mid = (lo + hi) / 2
        if appendix_counter(protocol, mid, c) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2, False


def benchmark(n, protocol, timing=NOMINAL):
    """Separate the effects of the window convention and collision definition."""
    pt = optimal_p(n, timing)
    idle, success, pc, q = probabilities(n, pt)
    width = 2 / pt - 1
    # Change only the numerator in the conversion from the Appendix A mean.
    # Keep the paper's per-slot collision probability for this comparison.
    counter = 1 / pt - 1
    literal, literal_bound = invert(protocol, pc, width)
    revised, bound = invert(protocol, pc, counter)
    # At the r=1 boundary every stage has the same mean, independent of pc.
    revised_b = appendix_counter(protocol, revised, pc)
    revised_pt = attempt_from_counter(revised_b)
    revised_probs = probabilities(n, revised_pt)
    # Check consistency at the achievable probability, including the boundary.
    assert abs(appendix_counter(protocol, revised, revised_probs[2]) - revised_b) < 1e-8
    # Optional sensitivity check with a different retry probability.
    by_attempt, _ = invert(protocol, q, counter)
    return dict(
        p_target=pt,
        width_target=width,
        counter_target=counter,
        model_mbps=equation7(idle, success, pc, timing),
        target_pc_slot=pc,
        target_q_attempt=q,
        literal_r=literal,
        revised_r=revised,
        revised_b=revised_b,
        revised_pt=revised_pt,
        revised_model_mbps=equation7(*revised_probs[:3], timing),
        conditional_r=by_attempt,
        literal_bound=literal_bound,
        width_bound=bound,
    )
