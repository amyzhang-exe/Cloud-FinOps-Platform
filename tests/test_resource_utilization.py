"""Verify rightsizing screening, savings and simulated utilization."""

import unittest

from decimal import Decimal

from finops.utilization.rightsizing import (
    ASSUMED_RATES,
    UtilizationSample,
    analyze_resource,
)

from finops.utilization.sample_data import (
    PROFILES,
    generate_samples,
)


class RightsizingTests(unittest.TestCase):

    def analyze(
        self,
        cpu=15,
        memory=20,
        network=10,
        storage=10,
        **kwargs,
    ):

        samples = [
            UtilizationSample(
                cpu,
                memory,
                network,
                storage,
            )
        ] * 24

        rates = kwargs.pop(
            "rates",
            ASSUMED_RATES,
        )

        return analyze_resource(
            "EC2-01",
            "m5.xlarge",
            samples,
            rates,
            **kwargs,
        )

    def test_low_utilization_candidate(self):

        result = self.analyze()

        self.assertEqual(
            result.status,
            "Rightsizing candidate",
        )

        self.assertEqual(
            result.recommended_type,
            "m5.large",
        )

        self.assertEqual(
            result.monthly_savings,
            Decimal("73"),
        )

        self.assertEqual(
            result.projected_cpu,
            30,
        )

    def test_memory_blocks_low_cpu(self):

        result = self.analyze(memory=65)

        self.assertEqual(
            result.status,
            "Review required",
        )

    def test_network_blocks_resize(self):

        result = self.analyze(network=60)

        self.assertEqual(
            result.status,
            "Review required",
        )

    def test_storage_blocks_resize(self):

        result = self.analyze(storage=60)

        self.assertEqual(
            result.status,
            "Review required",
        )

    def test_application_constraint(self):

        result = self.analyze(
            application_allows_resize=False
        )

        self.assertEqual(
            result.status,
            "Review required",
        )

    def test_peak_cpu_blocks_resize(self):

        samples = [
            UtilizationSample(10, 20, 10, 10)
        ] * 23

        samples += [
            UtilizationSample(45, 20, 10, 10)
        ]

        result = analyze_resource(
            "EC2-01",
            "m5.xlarge",
            samples,
            ASSUMED_RATES,
        )

        self.assertEqual(
            result.status,
            "Review required",
        )

        self.assertEqual(
            result.monthly_savings,
            Decimal("0"),
        )

    def test_missing_prices_not_zero(self):

        result = self.analyze(
            rates={
                "m5.xlarge": Decimal("0.20")
            }
        )

        self.assertEqual(
            result.status,
            "Rightsizing candidate",
        )

        self.assertIsNone(result.proposed_cost)
        self.assertIsNone(result.monthly_savings)

    def test_insufficient_observations(self):

        result = analyze_resource(
            "EC2-01",
            "m5.xlarge",
            [UtilizationSample(10, 10, 10, 10)],
            ASSUMED_RATES,
        )

        self.assertEqual(
            result.status,
            "Review required",
        )

    def test_no_savings_when_smaller_costs_more(self):

        result = self.analyze(
            rates={
                "m5.xlarge": Decimal("0.20"),
                "m5.large": Decimal("0.25"),
            }
        )

        self.assertEqual(
            result.recommended_type,
            "m5.xlarge",
        )

        self.assertEqual(
            result.monthly_savings,
            Decimal("0"),
        )

    def test_high_utilization(self):

        result = self.analyze(cpu=85)

        self.assertEqual(
            result.status,
            "Capacity review",
        )

    def test_sample_generation_is_repeatable(self):

        samples = generate_samples(
            PROFILES[0],
            7,
        )

        self.assertEqual(
            len(samples),
            168,
        )

        self.assertEqual(
            samples,

            generate_samples(
                PROFILES[0],
                7,
            ),
        )

    def test_expected_demo_candidates(self):

        results = [
            analyze_resource(
                profile.instance_id,
                profile.instance_type,
                generate_samples(profile),
                ASSUMED_RATES,

                application_allows_resize=(
                    profile.application_allows_resize
                ),
            )
            for profile in PROFILES
        ]

        candidates = [
            result
            for result in results
            if result.status == "Rightsizing candidate"
        ]

        self.assertEqual(
            [
                result.instance_id
                for result in candidates
            ],
            ["EC2-01", "EC2-04"],
        )

        self.assertEqual(
            sum(
                result.monthly_savings
                for result in candidates
            ),
            Decimal("138.70"),
        )


if __name__ == "__main__":
    unittest.main()