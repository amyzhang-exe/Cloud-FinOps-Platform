"""Verify workload sizing, cost arithmetic and input validation."""

import unittest

from decimal import Decimal

from finops.simulation.workload import (
    required_instances,
    simulate_workload,
)


D = Decimal


class WorkloadSimulatorTests(unittest.TestCase):

    def test_default_workload_scenarios(self):

        results = [
            simulate_workload(
                name,
                requests,
                D("5"),
                D("4"),
                D("0.65"),
                D("0.05"),
            )
            for name, requests in (
                ("Low", 1_000_000),
                ("Medium", 5_000_000),
                ("High", 15_000_000),
            )
        ]

        self.assertEqual(
            [item.instances for item in results],
            [2, 3, 8],
        )

        self.assertEqual(
            results[0].monthly_cost,
            D("73"),
        )

        self.assertEqual(
            results[2].monthly_cost,
            D("292"),
        )

        self.assertEqual(
            results[2].annual_cost,
            D("3504"),
        )

    def test_capacity_rounds_up(self):

        result = required_instances(
            D("11"),
            D("10"),
            D("0.5"),
            1,
        )

        self.assertEqual(result, 3)

    def test_zero_requests_preserves_minimum(self):

        result = required_instances(
            D("0"),
            D("5"),
            D("0.65"),
            2,
        )

        self.assertEqual(result, 2)

    def test_invalid_capacity(self):

        with self.assertRaises(ValueError):

            required_instances(
                D("10"),
                D("0"),
                D("0.65"),
            )

    def test_invalid_utilization(self):

        with self.assertRaises(ValueError):

            required_instances(
                D("10"),
                D("5"),
                D("1.1"),
            )

    def test_invalid_hourly_rate(self):

        with self.assertRaises(ValueError):

            simulate_workload(
                "Low",
                100,
                D("5"),
                D("4"),
                D("0.65"),
                D("-1"),
            )


if __name__ == "__main__":
    unittest.main()