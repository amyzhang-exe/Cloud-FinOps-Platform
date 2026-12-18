"""Compare fixed and dynamically scaled EC2 fleets for the same traffic."""

from dataclasses import dataclass
from decimal import Decimal

from finops.simulation.workload import (
    MONTHLY_HOURS,
    required_instances,
)


@dataclass(frozen=True)
class TrafficPeriod:
    name: str
    hours: int
    peak_rps: Decimal
    load_balancer_units: Decimal


# Four workload levels covering 730 monthly billing hours.
DEFAULT_PERIODS = (
    TrafficPeriod(
        "Low",
        300,
        Decimal("5"),
        Decimal("1"),
    ),

    TrafficPeriod(
        "Medium",
        250,
        Decimal("9"),
        Decimal("2"),
    ),

    TrafficPeriod(
        "High",
        130,
        Decimal("15"),
        Decimal("3"),
    ),

    TrafficPeriod(
        "Very high",
        50,
        Decimal("23"),
        Decimal("4"),
    ),
)


@dataclass(frozen=True)
class ScalingPeriodResult:
    period: TrafficPeriod

    required: int
    fixed: int
    scaled: int

    fixed_compute_cost: Decimal
    scaled_compute_cost: Decimal
    load_balancer_cost: Decimal

    @property
    def fixed_meets_target(self):
        return self.fixed >= self.required

    @property
    def scaled_meets_target(self):
        return self.scaled >= self.required


@dataclass(frozen=True)
class ScalingResult:
    periods: tuple[ScalingPeriodResult, ...]

    fixed_instance_hours: int
    scaled_instance_hours: int

    fixed_compute_cost: Decimal
    scaled_compute_cost: Decimal
    load_balancer_cost: Decimal

    fixed_shortfall_hours: int
    scaled_shortfall_hours: int

    @property
    def fixed_total(self):

        return (
            self.fixed_compute_cost
            + self.load_balancer_cost
        )

    @property
    def scaled_total(self):

        return (
            self.scaled_compute_cost
            + self.load_balancer_cost
        )

    @property
    def monthly_savings(self):

        # Undersized infrastructure is not a valid saving.
        if (
            self.fixed_shortfall_hours
            or self.scaled_shortfall_hours
        ):
            return None

        return self.fixed_total - self.scaled_total

    @property
    def savings_percent(self):

        if (
            self.monthly_savings is None
            or self.fixed_total == 0
        ):
            return None

        return (
            self.monthly_savings
            / self.fixed_total
            * 100
        )


def simulate_scaling(
    periods,
    fixed_instances,
    min_instances,
    max_instances,
    capacity_rps,
    target_utilization,
    hourly_rate,
    lb_hourly_rate,
    lb_unit_rate,
):
    """Calculate instance-hours, load balancer charges and capacity gaps."""

    periods = tuple(periods)

    # Validate infrastructure limits.
    for count in (
        fixed_instances,
        min_instances,
        max_instances,
    ):

        if type(count) is not int or count < 1:

            raise ValueError(
                "Instance counts must be positive integers."
            )

    if min_instances > max_instances:

        raise ValueError(
            "Minimum instances cannot exceed maximum instances."
        )

    # Validate pricing rates.
    for rate in (
        hourly_rate,
        lb_hourly_rate,
        lb_unit_rate,
    ):

        if (
            not isinstance(rate, Decimal)
            or not rate.is_finite()
            or rate < 0
        ):

            raise ValueError(
                "Rates must be finite, nonnegative Decimal values."
            )

    # Workload durations must cover the entire billing month.
    if not periods or any(
        type(p.hours) is not int or p.hours <= 0
        for p in periods
    ):

        raise ValueError(
            "Each workload must have positive whole hours."
        )

    if sum(p.hours for p in periods) != MONTHLY_HOURS:

        raise ValueError(
            "Workload durations must total 730 hours."
        )

    results = []

    for period in periods:

        units = period.load_balancer_units

        if (
            not isinstance(units, Decimal)
            or not units.is_finite()
            or units < 0
        ):

            raise ValueError(
                "Load balancer units must be nonnegative and finite."
            )

        # Reuse the infrastructure sizing calculation from Module 6.
        required = required_instances(
            period.peak_rps,
            capacity_rps,
            target_utilization,
            minimum=1,
        )

        # Apply the minimum and maximum auto scaling limits.
        scaled = min(
            max_instances,
            max(min_instances, required),
        )

        # Both fleets serve identical traffic through one load balancer.
        lb_cost = period.hours * (
            lb_hourly_rate
            + units * lb_unit_rate
        )

        results.append(
            ScalingPeriodResult(
                period=period,

                required=required,
                fixed=fixed_instances,
                scaled=scaled,

                fixed_compute_cost=(
                    period.hours
                    * fixed_instances
                    * hourly_rate
                ),

                scaled_compute_cost=(
                    period.hours
                    * scaled
                    * hourly_rate
                ),

                load_balancer_cost=lb_cost,
            )
        )

    # Aggregate monthly costs, running hours and capacity shortfalls.
    return ScalingResult(

        periods=tuple(results),

        fixed_instance_hours=sum(
            r.period.hours * r.fixed
            for r in results
        ),

        scaled_instance_hours=sum(
            r.period.hours * r.scaled
            for r in results
        ),

        fixed_compute_cost=sum(
            (r.fixed_compute_cost for r in results),
            Decimal(0),
        ),

        scaled_compute_cost=sum(
            (r.scaled_compute_cost for r in results),
            Decimal(0),
        ),

        load_balancer_cost=sum(
            (r.load_balancer_cost for r in results),
            Decimal(0),
        ),

        fixed_shortfall_hours=sum(
            r.period.hours
            for r in results
            if not r.fixed_meets_target
        ),

        scaled_shortfall_hours=sum(
            r.period.hours
            for r in results
            if not r.scaled_meets_target
        ),
    )