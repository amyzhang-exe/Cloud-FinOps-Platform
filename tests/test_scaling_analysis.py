"""Check scaling capacity, time-weighted billing and fair cost comparisons."""

import unittest

from dataclasses import replace
from decimal import Decimal

from finops.simulation.scaling import (
    DEFAULT_PERIODS,
    simulate_scaling,
)


D = Decimal


class ScalingTests(unittest.TestCase):

    def simulate(self, **overrides):

        inputs = {
            "periods": DEFAULT_PERIODS,

            "fixed_instances": 8,
            "min_instances": 2,
            "max_instances": 8,

            "capacity_rps": D("5"),
            "target_utilization": D("0.65"),

            "hourly_rate": D("0.05"),

            "lb_hourly_rate": D("0.025"),
            "lb_unit_rate": D("0.01"),
        }

        inputs.update(overrides)

        return simulate_scaling(**inputs)

    def test_required_instances_match_assignment(self):

        result = self.simulate()

        self.assertEqual(
            [
                r.required
                for r in result.periods
            ],
            [2, 3, 5, 8],
        )

    def test_default_instance_hours(self):

        result = self.simulate()

        self.assertEqual(
            result.fixed_instance_hours,
            5840,
        )

        self.assertEqual(
            result.scaled_instance_hours,
            2400,
        )

    def test_default_costs_and_savings(self):

        result = self.simulate()

        self.assertEqual(
            result.fixed_compute_cost,
            D("292"),
        )

        self.assertEqual(
            result.scaled_compute_cost,
            D("120"),
        )

        self.assertEqual(
            result.load_balancer_cost,
            D("32.15"),
        )

        self.assertEqual(
            result.fixed_total,
            D("324.15"),
        )

        self.assertEqual(
            result.scaled_total,
            D("152.15"),
        )

        self.assertEqual(
            result.monthly_savings,
            D("172"),
        )

        self.assertEqual(
            result.savings_percent.quantize(
                D("0.01")
            ),
            D("53.06"),
        )

    def test_auto_scaling_maximum_blocks_savings(self):

        result = self.simulate(
            max_instances=5,
        )

        self.assertEqual(
            result.periods[-1].scaled,
            5,
        )

        self.assertEqual(
            result.scaled_shortfall_hours,
            50,
        )

        self.assertIsNone(result.monthly_savings)
        self.assertIsNone(result.savings_percent)

    def test_fixed_capacity_shortfall(self):

        result = self.simulate(
            fixed_instances=3,
        )

        self.assertEqual(
            result.fixed_shortfall_hours,
            180,
        )

        self.assertIsNone(
            result.monthly_savings
        )

    def test_minimum_instances(self):

        result = self.simulate(
            min_instances=4,
        )

        self.assertEqual(
            [
                r.scaled
                for r in result.periods
            ],
            [4, 4, 5, 8],
        )

    def test_equal_cost_at_fixed_scaling(self):

        result = self.simulate(
            min_instances=8,
            max_instances=8,
        )

        self.assertEqual(
            result.monthly_savings,
            D("0"),
        )

    def test_invalid_duration(self):

        periods = (
            replace(
                DEFAULT_PERIODS[0],
                hours=299,
            ),

            *DEFAULT_PERIODS[1:],
        )

        with self.assertRaises(ValueError):

            self.simulate(
                periods=periods,
            )

    def test_invalid_limits(self):

        with self.assertRaises(ValueError):

            self.simulate(
                min_instances=9,
                max_instances=8,
            )

    def test_negative_price(self):

        with self.assertRaises(ValueError):

            self.simulate(
                hourly_rate=D("-0.05"),
            )

    def test_zero_price_percent_unavailable(self):

        result = self.simulate(
            hourly_rate=D("0"),
            lb_hourly_rate=D("0"),
            lb_unit_rate=D("0"),
        )

        self.assertEqual(
            result.monthly_savings,
            D("0"),
        )

        self.assertIsNone(
            result.savings_percent
        )

    def test_auto_scaling_can_cost_more(self):

        result = self.simulate(
            min_instances=9,
            max_instances=10,
        )

        self.assertLess(
            result.monthly_savings,
            D("0"),
        )


if __name__ == "__main__":
    unittest.main()