"""Rank optimization opportunities and build non-overlapping cost estimates."""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class ResourceCost:
    resource_id: str
    description: str
    monthly_cost: Decimal


@dataclass(frozen=True)
class Recommendation:
    key: str
    resource_id: str | None
    category: str
    issue: str
    action: str
    proposed_cost: Decimal | None
    validation: str


@dataclass(frozen=True)
class RankedRecommendation:
    recommendation: Recommendation
    current_cost: Decimal | None
    savings: Decimal | None
    status: str


@dataclass(frozen=True)
class CostComparison:
    resource: ResourceCost
    optimized_cost: Decimal


@dataclass(frozen=True)
class OptimizationPlan:
    ranked: tuple[RankedRecommendation, ...]
    comparison: tuple[CostComparison, ...]

    @property
    def original_cost(self):

        return sum(
            (
                r.resource.monthly_cost
                for r in self.comparison
            ),
            Decimal(0),
        )

    @property
    def optimized_cost(self):

        return sum(
            (
                r.optimized_cost
                for r in self.comparison
            ),
            Decimal(0),
        )

    @property
    def monthly_savings(self):

        return (
            self.original_cost
            - self.optimized_cost
        )

    @property
    def savings_percent(self):

        if self.original_cost == 0:
            return None

        return (
            self.monthly_savings
            / self.original_cost
            * 100
        )


def validate_cost(cost):
    """Ensure costs are valid financial values."""

    if (
        not isinstance(cost, Decimal)
        or not cost.is_finite()
        or cost < 0
    ):

        raise ValueError(
            "Costs must be finite nonnegative Decimal values."
        )


def build_plan(
    resources,
    recommendations,
    selected=None,
):
    """Rank positive savings and include at most one change per resource."""

    resources = tuple(resources)
    recommendations = tuple(recommendations)

    inventory = {}

    # Construct the original infrastructure cost inventory.
    for resource in resources:

        validate_cost(
            resource.monthly_cost
        )

        if resource.resource_id in inventory:

            raise ValueError(
                "Duplicate resource identifier."
            )

        inventory[resource.resource_id] = resource

    keys = {
        r.key
        for r in recommendations
    }

    if len(keys) != len(recommendations):

        raise ValueError(
            "Duplicate recommendation identifier."
        )

    selected = (
        keys
        if selected is None
        else set(selected)
    )

    if not selected <= keys:

        raise ValueError(
            "Unknown selected recommendation."
        )

    evaluated = []

    # Calculate the potential savings for each recommendation.
    for rec in recommendations:

        resource = None

        if rec.resource_id is not None:

            if rec.resource_id not in inventory:

                raise ValueError(
                    "Recommendation references an unknown resource."
                )

            resource = inventory[rec.resource_id]

        current = (
            resource.monthly_cost
            if resource
            else None
        )

        savings = None

        if rec.proposed_cost is not None:

            validate_cost(
                rec.proposed_cost
            )

            if current is None:

                raise ValueError(
                    "Costed recommendations require a baseline resource."
                )

            savings = current - rec.proposed_cost

        evaluated.append(
            (rec, current, savings)
        )

    # Highest savings first; unquantified recommendations last.
    evaluated.sort(

        key=lambda item: (
            item[2] is not None,

            item[2]
            if item[2] is not None
            else Decimal(0),
        ),

        reverse=True,
    )

    ranked = []
    chosen = {}

    # Include only valid, selected and non-overlapping opportunities.
    for rec, current, savings in evaluated:

        if savings is None:

            status = "Review required"

        elif savings <= 0:

            status = "No cost reduction"

        elif rec.key not in selected:

            status = "Not selected"

        elif rec.resource_id in chosen:

            status = "Overlapping option"

        else:

            status = "Included (hypothetical)"

            chosen[rec.resource_id] = rec.proposed_cost

        ranked.append(
            RankedRecommendation(
                rec,
                current,
                savings,
                status,
            )
        )

    # Preserve original costs for resources without selected changes.
    comparison = tuple(

        CostComparison(
            resource,

            chosen.get(
                resource.resource_id,
                resource.monthly_cost,
            ),
        )

        for resource in resources
    )

    return OptimizationPlan(
        tuple(ranked),
        comparison,
    )