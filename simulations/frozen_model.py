"""Case 1 analytical model in units of one idle slot and its following busy slots.

For a fixed common width the station processes are independent on the idle
clock. For adaptive windows we approximate independence only at the start of
each epoch. Within an epoch the shared successes and collisions are explicit.
"""

from math import expm1, log1p

from backoff import NOMINAL, attempt_from_counter, equation7, rules


def _epoch(n, transitions, starts):
    """Expected outcomes given per-station probabilities of starting in each state.

    active includes all actual senders. potential follows a hypothetical path
    of failures and zero redraws, even if there would be a lone winner. Two or
    more potential senders at depth j imply a tie at every depth through j.
    After a lone success, only that station can continue in the same epoch.
    """
    active = potential = starts
    size = len(starts)
    incoming = [0.0] * size
    failed = [0.0] * size
    collisions = 0.0
    while sum(active) > 1e-16:
        v = sum(potential)
        if v >= 1:
            q = float(n > 1)
            collisions += q
        else:
            q = -expm1((n - 1) * log1p(-v))
            # Binomial tail for at least two potential senders.
            collisions += max(0.0, -expm1(n * log1p(-v)) - n * v * (1 - q))
        following = [0.0] * size
        paths = [0.0] * size
        for i, rule in enumerate(transitions):
            if active[i] == potential[i] == 0:
                continue
            loss = potential[i] * q
            win = active[i] - loss
            if win < -1e-14:
                raise ArithmeticError("Collision mass exceeds active attempts")
            failed[i] += loss
            following[rule.on_failure] += loss
            following[rule.on_success] += max(0.0, win)
            paths[rule.on_failure] += potential[i]
        for j, rule in enumerate(transitions):
            incoming[j] += following[j]
            following[j] /= rule.width
            paths[j] /= rule.width
        active, potential = following, paths
    return incoming, failed, collisions


def predict(n, protocol, r=1.0, *, fixed_width=None, timing=NOMINAL):
    """Solve for stationary attempt weights and global probabilities at a given r.

    The only inputs are the protocol, N, r and timings. No simulation rates or
    empirical retry probabilities are used. All widths match the integer rules.
    """
    if n < 1:
        raise ValueError("Need at least one station")
    states = rules(protocol, r, fixed_width)
    x = [1.0] + [0.0] * (len(states) - 1)
    for iteration in range(1, 501):
        b = sum(w * (s.width - 1) / 2 for w, s in zip(x, states))
        # Each attempt consumes b idle slots on average. Only draws above
        # zero start an epoch. Zero draws continue the preceding busy streak.
        starts = [w * (1 - 1 / s.width) / b for w, s in zip(x, states)]
        incoming, failed, collisions = _epoch(n, states, starts)
        total = sum(incoming)
        new = [a / total for a in incoming]
        residual = sum(abs(a - c) for a, c in zip(new, x))
        if residual < 1e-12:
            break
        # Damping avoids oscillation between normal and penalized packets.
        x = [0.5 * (a + c) for a, c in zip(new, x)]
    else:
        raise ArithmeticError(f"No convergence at {n=}, {protocol=}, {r=}")
    if abs(total * b - 1) > 1e-9:
        raise ArithmeticError("Countdown balance failed")
    successes = n * (total - sum(failed))
    duration = 1 + successes + collisions
    return dict(
        mean_counter=b,
        mean_width=2 * b + 1,
        p_eligible=attempt_from_counter(b),
        p_global=total / duration,
        p_idle=1 / duration,
        p_success=successes / duration,
        p_collision_slot=collisions / duration,
        q_collision_attempt=sum(failed) / total,
        frozen_slots_per_attempt=(duration - 1 - total) / total,
        mbps=equation7(1, successes, collisions, timing),
        iterations=iteration,
        residual=residual,
    )
