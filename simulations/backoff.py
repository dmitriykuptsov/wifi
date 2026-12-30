"""Saturated IEEE 802.11g contention with independent, frozen station counters.

Time during busy slots is accounted for by Equation (7). The scheduler's clock
counts only idle backoff slots. No analytic attempt or collision rate is assumed.
"""

from dataclasses import dataclass
from heapq import heapify, heappop, heappush
from math import floor, isfinite
from random import Random

STAGES = 7
MIN_WIDTH = 16
# Only the two study protocols sweep r. Standard DCF always doubles the width.
PROTOCOLS = ("penalty", "rollback")
STANDARD_FACTOR = 2


@dataclass(frozen=True)
class Timing:
    """Table 2, microseconds excluding countdown time, and bytes per success."""

    idle_us: float = 9
    success_us: float = 322
    collision_us: float = 292
    frame_bytes: int = 1540

    def __post_init__(self):
        if not all(isfinite(x) and x > 0 for x in vars(self).values()):
            raise ValueError("Timings and frame size must be positive and finite")


NOMINAL = Timing()


def attempt_from_counter(mean_draw):
    """E[CW] in the proposed rule is the mean counter drawn per attempt."""
    if not isfinite(mean_draw) or mean_draw < 0:
        raise ValueError("The mean draw must be nonnegative and finite")
    return 1 / (mean_draw + 1)


def equation7(idle, success, collision, timing=NOMINAL):
    """Aggregate Mb/s. Slot probabilities and raw slot counts give the same ratio."""
    duration = (
        idle * timing.idle_us
        + success * timing.success_us
        + collision * timing.collision_us
    )
    return 8 * timing.frame_bytes * success / duration


def persistent_slots(n, mean_draw, *, slots, seed, timing=NOMINAL):
    """Bernoulli attempts in every global slot, using p_t = 1/(E[CW]+1).

    This separate experiment implements the independent-attempt model.
    The frozen-counter simulation below does not draw Bernoulli attempts.
    """
    if n < 1 or slots < 1:
        raise ValueError("Need at least one station and one slot")
    pt = attempt_from_counter(mean_draw)
    random = Random(seed).random
    stations = range(n)
    attempts = idle = successes = 0
    for _ in range(slots):
        senders = sum(random() < pt for _ in stations)
        attempts += senders
        idle += senders == 0
        successes += senders == 1
    collisions = slots - idle - successes
    return dict(
        p_set=pt,
        p_observed=attempts / (n * slots),
        attempts=attempts,
        idle=idle,
        successes=successes,
        collisions=collisions,
        mbps=equation7(idle, successes, collisions, timing),
    )


@dataclass(frozen=True)
class Rule:
    stage: int
    width: int
    on_success: int
    on_failure: int
    drop_on_failure: bool


def rules(protocol, r, fixed_width=None):
    """States 0..6 are retry indices. 7..13 are retries of a penalized packet."""
    if protocol == "fixed":
        if not isinstance(fixed_width, int) or fixed_width < 2:
            raise ValueError("Fixed backoff needs a window of at least two choices")
        return [
            Rule(0, fixed_width, 0, (i + 1) % STAGES, i == STAGES - 1)
            for i in range(STAGES)
        ]
    if fixed_width is not None:
        raise ValueError("Only fixed backoff uses fixed_width")
    if protocol == "standard":
        r = STANDARD_FACTOR
    elif protocol not in PROTOCOLS or not isfinite(r) or r < 1:
        raise ValueError("Expected penalty or rollback and finite r >= 1")
    widths = [floor(MIN_WIDTH * r**i + 0.5) for i in range(STAGES)]
    result = []
    for state in range(STAGES * (2 if protocol == "penalty" else 1)):
        retry = state % STAGES
        if protocol == "rollback":
            stage = STAGES - 1 - retry
        else:
            stage = STAGES - 1 if state >= STAGES else retry
        # Only first-try success of a normal packet earns a penalty.
        after_success = STAGES if protocol == "penalty" and state == 0 else 0
        drop = retry == STAGES - 1
        result.append(
            Rule(stage, widths[stage], after_success, 0 if drop else state + 1, drop)
        )
    return result


@dataclass(frozen=True)
class Counts:
    n: int
    idle: int
    successes: int
    collisions: int
    attempts: int
    drops: int
    width_sum: int
    counter_sum: int
    state_attempts: tuple
    state_failures: tuple
    station_successes: tuple

    @property
    def slots(self):
        return self.idle + self.successes + self.collisions

    def metrics(self, timing=NOMINAL):
        """Probabilities are ratios of observed counts within one replication."""
        a = self.attempts
        w = self.width_sum / a
        b = self.counter_sum / a
        return dict(
            mbps=equation7(self.idle, self.successes, self.collisions, timing),
            mean_width=w,
            mean_counter=b,
            p_idle=self.idle / self.slots,
            p_success=self.successes / self.slots,
            p_collision_slot=self.collisions / self.slots,
            q_collision_attempt=(a - self.successes) / a,
            p_global=a / (self.n * self.slots),
            p_eligible=a / (self.n * self.idle + a),
            p_from_counter=attempt_from_counter(b),
            p_from_width=2 / (w + 1),
            p_from_counter_as_width=2 / (b + 1),
            drop_fraction=(
                self.drops / (self.drops + self.successes)
                if self.drops + self.successes
                else float("nan")
            ),
        )


def simulate(
    n,
    protocol,
    r=1.0,
    *,
    events=20_000,
    warmup=2_000,
    seed=1,
    draw=None,
    fixed_width=None,
):
    """Simulate exactly 'events' busy slots after 'warmup' discarded busy slots.

    Each heap entry is (deadline in cumulative idle slots, station). All stations
    due together transmit before ANY new counter can cause the next event.
    'draw(width)' may be supplied to replay deterministic traces for tests.
    """
    if n < 1 or events < 1 or warmup < 0:
        raise ValueError("Need n >= 1, events >= 1 and warmup >= 0")
    transitions = rules(protocol, r, fixed_width)
    if draw is None:
        draw = Random(seed).randrange
    state = [0] * n
    counters = [draw(transitions[0].width) for _ in range(n)]
    queue = [(v, i) for i, v in enumerate(counters)]
    heapify(queue)
    now = 0
    # Discard the warm-up statistics but keep states, counters and deadlines.
    for length in (warmup, events):
        start = now
        initial_residual = sum(t - now for t, _ in queue)
        attempts_by_state = [0] * len(transitions)
        failures_by_state = [0] * len(transitions)
        delivered = [0] * n
        collisions = drops = counter_sum = width_sum = drawn = 0
        for _ in range(length):
            now, first = heappop(queue)
            contenders = [first]
            while queue and queue[0][0] == now:
                contenders.append(heappop(queue)[1])
            collided = len(contenders) > 1
            collisions += collided
            for i in contenders:
                old = state[i]
                rule = transitions[old]
                attempts_by_state[old] += 1
                # Sample the window and original draw of the attempt just made.
                width_sum += rule.width
                counter_sum += counters[i]
                if collided:
                    failures_by_state[old] += 1
                    drops += rule.drop_on_failure
                    new = rule.on_failure
                else:
                    delivered[i] += 1
                    new = rule.on_success
                state[i] = new
                counter = draw(transitions[new].width)
                counters[i] = counter
                drawn += counter
                heappush(queue, (now + counter, i))
        # Every idle slot spends one unit of every station's countdown.
        residual = sum(t - now for t, _ in queue)
        assert initial_residual + drawn == n * (now - start) + residual
    successes = sum(delivered)
    attempts = sum(attempts_by_state)
    assert successes + collisions == events
    assert successes + sum(failures_by_state) == attempts
    return Counts(
        n,
        now - start,
        successes,
        collisions,
        attempts,
        drops,
        width_sum,
        counter_sum,
        tuple(attempts_by_state),
        tuple(failures_by_state),
        tuple(delivered),
    )
