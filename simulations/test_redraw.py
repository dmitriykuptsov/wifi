"""Checks for Case 2 using deterministic rounds and exhaustive small windows."""

from itertools import product
from statistics import fmean
import unittest

from backoff import equation7
from redraw import fixed_round, simulate_redraw


class RedrawTests(unittest.TestCase):
    def test_residual_discarded_after_success(self):
        # With frozen countdowns the second station would still have 4 slots.
        draws = iter([3, 7, 6, 9])
        result = simulate_redraw(
            2, "rollback", events=2, warmup=0, draw=lambda w: next(draws)
        )
        self.assertEqual(result["idle"], 3 + 6)
        self.assertEqual(result["draw_sum"], 25)
        self.assertEqual(result["successes"], 2)
        self.assertEqual(result["p_global"], 2 / (2 * 11))

    def test_only_senders_change_stage_on_tie(self):
        widths = []
        draws = iter([0, 0, 4, 1, 3, 2, 4, 0, 1])

        def draw(w):
            widths.append(w)
            return next(draws)

        d = simulate_redraw(3, "rollback", 2, events=2, warmup=1, draw=draw)
        self.assertEqual(widths, [1024] * 3 + [512, 512, 1024] + [1024, 512, 1024])
        self.assertEqual(d["width_sum"], sum(widths[3:]))
        self.assertEqual(d["idle"], 1)
        self.assertEqual(d["successes"], 2)
        self.assertEqual(d["attempts"], 2)
        self.assertEqual(d["draw_sum"], 11)

    def test_penalty_survives_other_station_success(self):
        draws = iter([1, 5, 9, 0, 2, 8, 0, 6])
        widths = []

        def draw(w):
            widths.append(w)
            return next(draws)

        simulate_redraw(2, "penalty", 2, events=4, warmup=0, draw=draw)
        self.assertEqual(widths, [16, 16, 1024, 16, 1024, 1024, 16, 1024])

    def test_drops_and_return_to_start(self):
        for protocol in ("rollback", "penalty"):
            d = simulate_redraw(3, protocol, 1.5, warmup=0, events=15, draw=lambda w: 0)
            self.assertEqual(d["drops"], 6)
            self.assertEqual(d["collisions"], 15)
            self.assertEqual(d["p_global"], 1)
            self.assertEqual(d["mbps"], 0)

    def test_exact_statistics_by_enumeration(self):
        for n, w in [(1, 3), (2, 2), (2, 16), (3, 4), (4, 5)]:
            rounds = list(product(range(w), repeat=n))
            m = fmean(min(v) for v in rounds)
            k = fmean(v.count(min(v)) for v in rounds)
            s = fmean(v.count(min(v)) == 1 for v in rounds)
            exact = fixed_round(n, w)
            for key, value in [
                ("mean_min", m),
                ("mean_senders", k),
                ("success_per_round", s),
                ("p_global", k / (n * (1 + m))),
                ("mbps", equation7(m, s, 1 - s)),
            ]:
                self.assertAlmostEqual(exact[key], value)
        self.assertAlmostEqual(fixed_round(2, 16)["p_global"], 1 / 11)
        self.assertAlmostEqual(fixed_round(2, 16)["p_from_draw"], 2 / 17)

    def test_fixed_window_against_exact(self):
        exact = fixed_round(12, 100)
        trial = simulate_redraw(12, "fixed", fixed_width=100, events=60_000, seed=548)
        self.assertEqual(trial["mean_width"], 100)
        self.assertAlmostEqual(trial["mean_draw"], 49.5, delta=0.2)
        self.assertAlmostEqual(trial["p_global"], exact["p_global"], delta=0.0002)
        self.assertAlmostEqual(trial["mbps"], exact["mbps"], delta=0.2)

    def test_equal_width_control(self):
        for n in [2, 7, 12]:
            control = simulate_redraw(n, "fixed", fixed_width=16, events=200, warmup=5)
            for protocol in ("rollback", "penalty"):
                self.assertEqual(
                    simulate_redraw(n, protocol, 1, events=200, warmup=5), control
                )


if __name__ == "__main__":
    unittest.main()
