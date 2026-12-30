"""Protocol, scheduler and objective checks. No network, R or external packages."""

import unittest
from random import Random

from backoff import (
    PROTOCOLS,
    Timing,
    attempt_from_counter,
    equation7,
    persistent_slots,
    rules,
    simulate,
)
from model import appendix_counter, benchmark, optimal_p, probabilities
from run_study import factor_grid, trial_seed


def slow_trace(n, protocol, r, seed, warmup, events):
    """One-slot reference simulation. No deadline arithmetic or transition table."""
    rng = Random(seed)
    retry = [0] * n
    penalized = [False] * n

    def draw(i):
        if protocol == "rollback":
            stage = 6 - retry[i]
        else:
            stage = 6 if penalized[i] else retry[i]
        return rng.randrange(round(16 * r**stage))

    counters = [draw(i) for i in range(n)]
    for length in (warmup, events):
        idle = successes = collisions = attempts = drops = 0
        while successes + collisions < length:
            senders = [i for i, b in enumerate(counters) if b == 0]
            if not senders:
                counters = [x - 1 for x in counters]
                idle += 1
                continue
            attempts += len(senders)
            success = len(senders) == 1
            successes += success
            collisions += not success
            for i in senders:
                if success:
                    penalized[i] = (
                        protocol == "penalty" and retry[i] == 0 and not penalized[i]
                    )
                    retry[i] = 0
                elif retry[i] == 6:
                    drops += 1
                    retry[i] = 0
                    penalized[i] = False
                else:
                    retry[i] += 1
                counters[i] = draw(i)
    return idle, successes, collisions, attempts, drops


class ProtocolTests(unittest.TestCase):
    def test_standard_backoff(self):
        table = rules("standard", 1.0)
        self.assertEqual([s.width for s in table], [16, 32, 64, 128, 256, 512, 1024])
        self.assertTrue(all(s.on_success == 0 for s in table))
        self.assertEqual([s.on_failure for s in table], [1, 2, 3, 4, 5, 6, 0])
        self.assertEqual([s.drop_on_failure for s in table], [False] * 6 + [True])
        # The reference steps through every idle and busy slot with r = 2.
        observed = simulate(12, "standard", seed=23, warmup=55, events=1200)
        self.assertEqual(
            (
                observed.idle,
                observed.successes,
                observed.collisions,
                observed.attempts,
                observed.drops,
            ),
            slow_trace(12, "standard", 2, 23, 55, 1200),
        )

    def test_fixed_window_sweep(self):
        # A constant width of 16 must reproduce the r=1 control path exactly.
        a = simulate(12, "fixed", fixed_width=16, events=1000)
        b = simulate(12, "rollback", 1, events=1000)
        self.assertEqual(a, b)
        c = simulate(2, "fixed", fixed_width=12, events=5000)
        self.assertEqual(c.width_sum, 12 * c.attempts)
        self.assertAlmostEqual(c.metrics()["p_eligible"], 2 / 13, delta=0.005)
        with self.assertRaises(ValueError):
            simulate(2, "fixed", fixed_width=1)

    def test_penalty_packet(self):
        table = rules("penalty", 2)
        self.assertEqual(table[0].on_success, 7)
        self.assertEqual(table[1].on_success, 0)
        self.assertEqual(
            [x.width for x in table[:7]], [16, 32, 64, 128, 256, 512, 1024]
        )
        for state in range(7, 14):
            self.assertEqual(table[state].width, 1024)
            self.assertEqual(table[state].on_success, 0)
            self.assertEqual(table[state].on_failure, (state + 1) % 14)

    def test_rollback(self):
        table = rules("rollback", 2)
        self.assertEqual([x.width for x in table], [1024, 512, 256, 128, 64, 32, 16])
        self.assertTrue(all(t.on_success == 0 for t in table))
        self.assertEqual([t.on_failure for t in table], [1, 2, 3, 4, 5, 6, 0])

    def test_ties_and_immediate_retries(self):
        # Two zero draws collide seven times. The next busy slot sees two new packets.
        for proto in PROTOCOLS:
            c = simulate(2, proto, 1.5, events=8, warmup=0, draw=lambda width: 0)
            self.assertEqual((c.idle, c.collisions, c.attempts, c.drops), (0, 8, 16, 2))
            self.assertEqual(c.state_attempts[:7], (4, 2, 2, 2, 2, 2, 2))

    def test_frozen_counter_and_zero_redraw(self):
        # A succeeds at idle-clock 1 and again after a zero draw. B still
        # needs both of its remaining idle slots. Then A and B tie.
        draws = iter([1, 3, 0, 2, 5, 6])
        c = simulate(
            2, "penalty", 2, events=3, warmup=0, draw=lambda width: next(draws)
        )
        self.assertEqual((c.idle, c.successes, c.collisions, c.attempts), (3, 2, 1, 4))
        self.assertEqual(c.station_successes, (2, 0))
        self.assertEqual(c.counter_sum, 6)
        self.assertEqual(c.width_sum, 3 * 16 + 1024)
        m = c.metrics()
        self.assertAlmostEqual(m["p_global"], 4 / 12)
        self.assertAlmostEqual(m["p_eligible"], 4 / 10)
        self.assertAlmostEqual(m["p_collision_slot"], 1 / 6)
        self.assertAlmostEqual(m["q_collision_attempt"], 2 / 4)
        self.assertAlmostEqual(m["mbps"], 2 * 1540 * 8 / (3 * 9 + 2 * 322 + 292))

    def test_warmup_preserves_state(self):
        c = simulate(1, "penalty", 2, events=1, warmup=1, draw=lambda width: width - 1)
        self.assertEqual((c.idle, c.width_sum, c.attempts), (1023, 1024, 1))

    def test_same_as_slot_by_slot(self):
        for proto in PROTOCOLS:
            for n, r in ((2, 1.0), (7, 1.5), (12, 1.9), (30, 1.0)):
                with self.subTest(protocol=proto, n=n):
                    c = simulate(n, proto, r, seed=23, warmup=55, events=1200)
                    self.assertEqual(
                        (c.idle, c.successes, c.collisions, c.attempts, c.drops),
                        slow_trace(n, proto, r, 23, 55, 1200),
                    )

    def test_fixed_window_control(self):
        a, b = [
            simulate(12, p, 1, events=30000, seed=2026).metrics() for p in PROTOCOLS
        ]
        self.assertEqual(a, b)
        self.assertEqual(a["mean_width"], 16)
        self.assertAlmostEqual(a["mean_counter"], 7.5, delta=0.08)
        self.assertAlmostEqual(a["p_eligible"], 2 / 17, delta=0.002)
        self.assertLess(a["p_global"], a["p_eligible"])
        for proto in PROTOCOLS:
            self.assertAlmostEqual(appendix_counter(proto, 1, 0.3), 7.5)

    def test_no_collisions_single_station(self):
        for proto in PROTOCOLS:
            c = simulate(1, proto, 1.5, events=2000)
            self.assertEqual(c.collisions, 0)
            self.assertEqual(c.attempts, 2000)
            self.assertAlmostEqual(c.metrics()["p_global"], c.metrics()["p_eligible"])


class ObjectiveTests(unittest.TestCase):
    def test_proposed_formula(self):
        self.assertEqual(attempt_from_counter(0), 1)
        self.assertAlmostEqual(attempt_from_counter(7.5), 2 / 17)
        for proto in PROTOCOLS:
            for n in range(2, 13):
                d = benchmark(n, proto)
                self.assertAlmostEqual(d["revised_pt"], min(d["p_target"], 2 / 17))
                self.assertAlmostEqual(d["revised_pt"], 1 / (d["revised_b"] + 1))
                self.assertAlmostEqual(d["revised_b"], max(7.5, 1 / d["p_target"] - 1))
                self.assertLess(d["revised_r"], d["literal_r"])
                self.assertAlmostEqual(
                    d["revised_b"],
                    appendix_counter(
                        proto, d["revised_r"], probabilities(n, d["revised_pt"])[2]
                    ),
                )

    def test_independent_station_attempts(self):
        counts = persistent_slots(12, 49.5, slots=100000, seed=33)
        self.assertEqual(
            counts["idle"] + counts["successes"] + counts["collisions"], 100000
        )
        self.assertAlmostEqual(counts["p_observed"], 1 / 50.5, delta=0.0006)
        expected = probabilities(12, 1 / 50.5)
        for key, prob in zip(("idle", "successes", "collisions"), expected):
            self.assertAlmostEqual(counts[key] / 100000, prob, delta=0.005)
        self.assertAlmostEqual(counts["mbps"], equation7(*expected[:3]), delta=0.3)
        self.assertEqual(persistent_slots(2, 0, slots=10, seed=1)["collisions"], 10)
        self.assertEqual(persistent_slots(1, 0, slots=10, seed=1)["successes"], 10)

    def test_direct_equation7_search(self):
        for timing in (Timing(), Timing(idle_us=15, collision_us=345, success_us=375)):
            for n in (2, 3, 12, 50):

                def throughput(p):
                    return equation7(*probabilities(n, p)[:3], timing)

                p = optimal_p(n, timing)
                self.assertGreaterEqual(
                    throughput(p), max(throughput(j / 10000) for j in range(10001))
                )
                self.assertGreater(throughput(p), throughput(p + 1e-5))
                self.assertGreater(throughput(p), throughput(p - 1e-5))

    def test_inversions_and_boundary(self):
        for protocol in PROTOCOLS:
            self.assertTrue(benchmark(2, protocol)["width_bound"])
            d = benchmark(12, protocol)
            for name, c, target in (
                ("literal", "target_pc_slot", "width_target"),
                ("revised", "target_pc_slot", "counter_target"),
                ("conditional", "target_q_attempt", "counter_target"),
            ):
                self.assertAlmostEqual(
                    appendix_counter(protocol, d[name + "_r"], d[c]), d[target]
                )

    def test_exact_grid_and_seeds(self):
        self.assertEqual(factor_grid(1, 1.1, 0.02), [1.0, 1.02, 1.04, 1.06, 1.08, 1.1])
        self.assertNotEqual(
            trial_seed(42, "sweep", 2, "penalty", 1.0, 0),
            trial_seed(42, "check", 2, "penalty", 1.0, 0),
        )


if __name__ == "__main__":
    unittest.main()
