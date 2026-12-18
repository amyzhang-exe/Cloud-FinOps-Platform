"""Estimate EC2 capacity and cost for hypothetical application workloads."""

from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING


MONTHLY_HOURS = Decimal("730")
SECONDS_PER_MONTH = MONTHLY_HOURS * 3600


@dataclass(frozen=True)
class WorkloadResult:
    """Calculated capacity and compute expenditure for one scenario."""

    name: str
    monthly_requests: int
    peak_requests_per_second: Decimal
    instances: int
    monthly_cost: Decimal
    annual_cost: Decimal


def required_instances(
    peak_rps,
    capacity_rps,
    target_utilization,
    minimum=2,
):
    """Round capacity up to whole instances, preserving utilization headroom."""

    for value in (
        peak_rps,
        capacity_rps,
        target_utilization,
    ):
        if not isinstance(value, Decimal) or not value.is_finite():
            raise ValueError(
                "Capacity inputs must be finite Decimal values."
            )

    if peak_rps < 0 or capacity_rps <= 0:
        raise ValueError(
            "Demand cannot be negative and capacity must be positive."
        )

    if not 0 < target_utilization <= 1:
        raise ValueError(
            "Target utilization must be greater than 0 and at most 1."
        )

    if type(minimum) is not int or minimum < 1:
        raise ValueError(
            "Minimum instance count must be a positive integer."
        )

    usable_capacity = capacity_rps * target_utilization

    count = (peak_rps / usable_capacity).to_integral_value(
        rounding=ROUND_CEILING
    )

    return max(minimum, int(count))


def simulate_workload(
    name,
    monthly_requests,
    capacity_rps,
    peak_factor,
    target_utilization,
    hourly_rate,
    minimum=2,
):
    """Size a fixed EC2 fleet for peak demand over a 730-hour billing month."""

    if type(monthly_requests) is not int or monthly_requests < 0:
        raise ValueError(
            "Monthly requests must be a nonnegative integer."
        )

    if (
        not isinstance(peak_factor, Decimal)
        or not peak_factor.is_finite()
        or peak_factor < 1
    ):
        raise ValueError(
            "Peak factor must be at least 1."
        )

    if (
        not isinstance(hourly_rate, Decimal)
        or not hourly_rate.is_finite()
        or hourly_rate < 0
    ):
        raise ValueError(
            "Hourly rate must be a finite nonnegative Decimal."
        )

    # Estimate peak traffic from monthly average demand.
    average_rps = Decimal(monthly_requests) / SECONDS_PER_MONTH
    peak_rps = average_rps * peak_factor

    instances = required_instances(
        peak_rps,
        capacity_rps,
        target_utilization,
        minimum,
    )

    # Every instance is assumed to run throughout the month.
    monthly_cost = (
        Decimal(instances)
        * MONTHLY_HOURS
        * hourly_rate
    )

    return WorkloadResult(
        name=name,
        monthly_requests=monthly_requests,
        peak_requests_per_second=peak_rps,
        instances=instances,
        monthly_cost=monthly_cost,
        annual_cost=monthly_cost * 12,
    )