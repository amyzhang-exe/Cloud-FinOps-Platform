"""Test optimization ranking, cost reconciliation and exclusion rules."""

import unittest

from decimal import Decimal

from finops.optimization.engine import (
    Recommendation,
    ResourceCost,
    build_plan,
)

from finops.optimization.scenario import (
    build_demo_scenario,
)


D = Decimal


class OptimizerTests(unittest.TestCase):

    def demo(self, **kwargs):

        return build_plan(
            *build_demo_scenario(**kwargs)
        )

    def test_default_inventory_and_savings(self):

        plan = self.demo()

        self.assertEqual(
            plan.original_cost,
            D("1497.95"),
        )

        self.assertEqual(
            plan.monthly_savings,
            D("421.15"),
        )

        self.assertEqual(
            plan.optimized_cost,
            D("1076.80"),
        )

    def test_at_least_five_positive_recommendations(self):

        plan = self.demo()

        included = [

            r

            for r in plan.ranked

            if r.status == "Included (hypothetical)"
        ]

        self.assertEqual(
            len(included),
            8,
        )

    def test_ranked_by_savings(self):

        plan = self.demo()

        values = [

            r.savings

            for r in plan.ranked

            if r.savings is not None
        ]

        self.assertEqual(
            values,

            sorted(
                values,
                reverse=True,
            ),
        )

        self.assertEqual(
            plan.ranked[0].recommendation.key,
            "scaling",
        )

    def test_shortfall_excludes_scaling_savings(self):

        plan = self.demo(
            scaling_max=5
        )

        row = next(

            r

            for r in plan.ranked

            if r.recommendation.key == "scaling"
        )

        self.assertIsNone(
            row.savings
        )

        self.assertEqual(
            plan.monthly_savings,
            D("249.15"),
        )

    def test_idle_check_excludes_savings(self):

        plan = self.demo(
            idle_verified=False
        )

        self.assertEqual(
            plan.monthly_savings,
            D("384.65"),
        )

    def test_backup_check_excludes_savings(self):

        plan = self.demo(
            backup_eligible=False
        )

        self.assertEqual(
            plan.monthly_savings,
            D("411.15"),
        )

    def test_high_retrieval_can_remove_savings(self):

        plan = self.demo(
            retrieval_gb=1000
        )

        row = next(

            r

            for r in plan.ranked

            if r.recommendation.key == "archive"
        )

        self.assertEqual(
            row.status,
            "No cost reduction",
        )

    def test_none_selected_retains_baseline(self):

        plan = build_plan(
            *build_demo_scenario(),
            selected=[],
        )

        self.assertEqual(
            plan.monthly_savings,
            D("0"),
        )

        self.assertEqual(
            plan.original_cost,
            plan.optimized_cost,
        )

    def test_overlapping_recommendations_not_double_counted(self):

        resources = [

            ResourceCost(
                "R1",
                "Test",
                D("100"),
            ),
        ]

        recommendations = [

            Recommendation(
                "a",
                "R1",
                "Test",
                "Issue",
                "Action",
                D("60"),
                "Review",
            ),

            Recommendation(
                "b",
                "R1",
                "Test",
                "Issue",
                "Action",
                D("70"),
                "Review",
            ),
        ]

        plan = build_plan(
            resources,
            recommendations,
        )

        self.assertEqual(
            plan.monthly_savings,
            D("40"),
        )

        self.assertEqual(
            plan.ranked[1].status,
            "Overlapping option",
        )

    def test_unpriced_tagging_not_counted(self):

        row = next(

            r

            for r in self.demo().ranked

            if r.recommendation.key == "tagging"
        )

        self.assertIsNone(
            row.savings
        )

        self.assertEqual(
            row.status,
            "Review required",
        )

    def test_duplicate_resources_rejected(self):

        resource = ResourceCost(
            "R1",
            "Test",
            D("100"),
        )

        with self.assertRaises(ValueError):

            build_plan(
                [resource, resource],
                [],
            )

    def test_unknown_resource_rejected(self):

        rec = Recommendation(
            "x",
            "missing",
            "Test",
            "Issue",
            "Action",
            D("1"),
            "Review",
        )

        with self.assertRaises(ValueError):

            build_plan(
                [],
                [rec],
            )


if __name__ == "__main__":
    unittest.main()