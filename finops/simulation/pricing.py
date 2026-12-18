"""Reuse Member 2's pricing resolver for simulation and scaling."""

from finops.pricing.models import (
    PricingModel,
    PricingQuery,
    PricingSource,
    ResolutionStatus,
)

from finops.pricing.resolver import PricingResolver


def resolve_ec2_hourly_rate(
    instance_type,
    region,
    resolver=None,
):
    """Return a flat, on-demand EC2 hourly rate from the Floci catalogue."""

    query = PricingQuery(
        service_code="AmazonEC2",
        resource_type="ec2_instance",
        region=region,
        pricing_model=PricingModel.ON_DEMAND,
        cost_component="compute",
        attributes={
            "instanceType": instance_type,
            "operatingSystem": "Linux",
            "tenancy": "Shared",
        },
    )

    resolver = (
        resolver
        if resolver is not None
        else PricingResolver()
    )

    result = resolver.resolve(
        query,
        allow_reference=False,
    )

    if (
        result.status != ResolutionStatus.RESOLVED
        or len(result.records) != 1
    ):
        detail = " ".join(result.diagnostics)

        raise ValueError(
            f"Floci rate {result.status.value}: {detail}"
        )

    record = result.records[0]

    if record.source != PricingSource.FLOCI_PRICING_API:
        raise ValueError(
            "The selected rate is not from Floci."
        )

    # Only accept one flat hourly rate with unlimited usage coverage.
    dimensions = [
        dimension
        for dimension in record.dimensions
        if dimension.unit == "Hrs"
        and dimension.currency == "USD"
        and dimension.cost_component == "compute"
    ]

    if (
        len(dimensions) != 1
        or dimensions[0].begin_range != 0
        or dimensions[0].end_range is not None
    ):
        raise ValueError(
            "No compatible flat EC2 hourly rate is available."
        )

    return dimensions[0].unit_price