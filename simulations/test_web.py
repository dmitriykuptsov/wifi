"""Web results must compare the same saturated system over equal busy slots."""

import unittest

from backoff import equation7
from frozen_model import predict
from run_frozen import CHECK_EVENTS, WARMUP
from web import OPTIONS, run_simulation


class WebSimulationTests(unittest.TestCase):
    def test_protocols_against_model_and_counts(self):
        for protocol in OPTIONS:
            with self.subTest(protocol=protocol):
                result = run_simulation(8, protocol, seed=12345)
                self.assertEqual(result["warmup"], WARMUP)
                self.assertEqual(result["busy_slots"], CHECK_EVENTS)
                successes = result["successes"]
                collisions = result["collisions"]
                self.assertEqual(successes + collisions, CHECK_EVENTS)
                self.assertEqual(len(result["station_successes"]), 8)
                self.assertEqual(sum(result["station_successes"]), successes)
                self.assertAlmostEqual(
                    equation7(result["idle_slots"], successes, collisions),
                    result["simulated_mbps"],
                )

                model = predict(
                    8, protocol, result["factor"] or 1, fixed_width=result["width"]
                )
                self.assertAlmostEqual(result["peak_mbps"], model["mbps"])
                self.assertAlmostEqual(
                    result["theoretical_collision_probability"],
                    model["p_collision_slot"] / (1 - model["p_idle"]),
                )
                self.assertAlmostEqual(
                    result["expected_collisions"],
                    CHECK_EVENTS * result["theoretical_collision_probability"],
                )
                self.assertEqual(
                    result["simulated_collision_probability"],
                    collisions / (successes + collisions),
                )
                self.assertAlmostEqual(
                    result["simulated_mbps"], result["peak_mbps"], delta=0.2
                )
                self.assertAlmostEqual(
                    result["simulated_collision_probability"],
                    result["theoretical_collision_probability"],
                    delta=0.005,
                )

                curve = result["curve"]
                if protocol == "standard":
                    self.assertEqual(result["factor"], 2)
                    self.assertEqual(dict(curve)[8], result["peak_mbps"])
                else:
                    self.assertEqual(
                        max(curve, key=lambda point: point[1]),
                        (result["width"] or result["factor"], result["peak_mbps"]),
                    )

    def test_standard_keeps_selected_count(self):
        for nodes in (2, 12):
            result = run_simulation(nodes, "standard", seed=1)
            self.assertEqual(result["nodes"], nodes)
            self.assertEqual(result["peak_mbps"], predict(nodes, "standard")["mbps"])

    def test_invalid_configuration(self):
        for n in (1, 13, True, 2.5, "5", None):
            with self.assertRaises(ValueError):
                run_simulation(n, "penalty")
        for protocol in ("unknown", None, []):
            with self.assertRaises(ValueError):
                run_simulation(8, protocol)


if __name__ == "__main__":
    unittest.main()
