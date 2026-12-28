"""Independent probability, state-flow and countdown checks for Case 1."""

from collections import defaultdict
from itertools import product
from math import prod
import unittest

from backoff import Rule, simulate
from frozen_model import _epoch, predict


def enumerate_epoch(n, rules, starts):
    """Enumerate every sender set and all zero-redraw branches, for small N."""
    possible = range(-1, len(rules))
    initial = starts + [1 - sum(starts)]  # -1 denotes an inactive station
    paths = {
        state: prod(initial[s] for s in state) for state in product(possible, repeat=n)
    }
    collisions = 0
    incoming = [0.0] * len(rules)
    failed = [0.0] * len(rules)
    while sum(paths.values()) > 1e-15:
        new = defaultdict(float)
        for senders, prob in paths.items():
            k = sum(i != -1 for i in senders)
            if k == 0:
                continue
            if k > 1:
                collisions += prob
            redraws = []
            for i in senders:
                if i == -1:
                    redraws.append([(-1, 1)])
                    continue
                if k > 1:
                    failed[i] += prob / n
                j = rules[i].on_success if k == 1 else rules[i].on_failure
                incoming[j] += prob / n
                z = 1 / rules[j].width
                redraws.append([(j, z), (-1, 1 - z)])
            for branch in product(*redraws):
                new[tuple(s for s, _ in branch)] += prob * prod(p for _, p in branch)
        paths = new
    return incoming, failed, collisions


class FrozenModelTests(unittest.TestCase):
    def test_repeated_zero_redraws_by_exhaustion(self):
        # Different success and failure widths make the path after a lone win
        # distinct from an uninterrupted sequence of hypothetical collisions.
        rules = [Rule(0, 2, 0, 1, False), Rule(1, 4, 0, 0, True)]
        for n in (1, 2, 3):
            starts = [0.29, 0.12]
            e, f, c = enumerate_epoch(n, rules, starts)
            x, y, z = _epoch(n, rules, starts)
            for a, b in zip(e + f + [c], x + y + [z]):
                self.assertAlmostEqual(a, b, places=12)

    def test_fixed_width_independent_renewals(self):
        # At busy depth j the chance a station is still active is
        # (2/W) * (1/W)^j, irrespective of its success or collision history.
        for n, w in [(1, 2), (2, 2), (2, 16), (7, 57), (12, 100)]:
            d = predict(n, "fixed", fixed_width=w)
            prob = [(2 / w) * w ** (-j) for j in range(90)]
            successes = sum(n * p * (1 - p) ** (n - 1) for p in prob)
            busy = sum(1 - (1 - p) ** n for p in prob)
            self.assertAlmostEqual(d["p_idle"], 1 / (1 + busy), places=12)
            self.assertAlmostEqual(d["p_success"], successes / (1 + busy), places=12)
            self.assertAlmostEqual(d["p_global"], 2 / (w - 1) / (1 + busy), places=12)
            self.assertAlmostEqual(d["p_eligible"], 2 / (w + 1), places=12)

    def test_one_station_successor_rules(self):
        for proto, b in [("rollback", 511.5), ("penalty", (7.5 + 511.5) / 2)]:
            d = predict(1, proto, 2)
            self.assertAlmostEqual(d["mean_counter"], b)
            self.assertAlmostEqual(d["p_eligible"], d["p_global"])
            self.assertAlmostEqual(d["q_collision_attempt"], 0)
            self.assertAlmostEqual(d["frozen_slots_per_attempt"], 0)

    def test_conservation(self):
        for n, r in [(2, 1), (4, 1.11), (12, 1.37), (12, 2.6)]:
            for proto in ("rollback", "penalty"):
                d = predict(n, proto, r)
                self.assertLess(d["residual"], 1e-12)
                pg = d["p_global"]
                b = d["mean_counter"]
                self.assertAlmostEqual(
                    d["p_idle"] + d["p_success"] + d["p_collision_slot"], 1
                )
                self.assertAlmostEqual(b * pg, d["p_idle"])
                self.assertAlmostEqual(
                    d["p_success"], n * pg * (1 - d["q_collision_attempt"])
                )
                self.assertAlmostEqual(
                    1 / pg, 1 + b + d["frozen_slots_per_attempt"], places=7
                )

    def test_control_and_simulation(self):
        for p, r in [("rollback", 1.37), ("penalty", 1.52)]:
            self.assertAlmostEqual(
                predict(12, p, 1)["mbps"], predict(12, "fixed", fixed_width=16)["mbps"]
            )
            estimate = predict(12, p, r)
            observed = simulate(
                12, p, r, events=120000, warmup=4000, seed=832
            ).metrics()
            self.assertAlmostEqual(
                estimate["p_global"], observed["p_global"], delta=0.0003
            )
            self.assertAlmostEqual(estimate["mbps"], observed["mbps"], delta=0.25)
            self.assertAlmostEqual(
                estimate["mean_counter"], observed["mean_counter"], delta=0.7
            )


if __name__ == "__main__":
    unittest.main()
