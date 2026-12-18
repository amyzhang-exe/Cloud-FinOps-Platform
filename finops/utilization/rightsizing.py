"""Identify potential EC2 downsizing opportunities using sampled utilization."""

from dataclasses import dataclass
from decimal import Decimal
from statistics import mean

from finops.simulation.workload import MONTHLY_HOURS


@dataclass(frozen=True)
class InstanceSize:
    name: str
    vcpu: int
    memory_gib: int
    smaller: str | None = None


# Illustrative same-family configurations for the simulation.
INSTANCE_SIZES = {
    "m5.large": InstanceSize("m5.large", 2, 8),
    "m5.xlarge": InstanceSize("m5.xlarge", 4, 16, "m5.large"),
    "c5.large": InstanceSize("c5.large", 2, 4),
    "c5.xlarge": InstanceSize("c5.xlarge", 4, 8, "c5.large"),
}


# Educational assumptions, not retrieved AWS or Floci rates.
ASSUMED_RATES = {
    "m5.large": Decimal("0.10"),
    "m5.xlarge": Decimal("0.20"),
    "c5.large": Decimal("0.09"),
    "c5.xlarge": Decimal("0.18"),
}


@dataclass(frozen=True)
class UtilizationSample:
    cpu: float
    memory: float
    network: float
    storage: float

    def __post_init__(self):
        for value in (
            self.cpu,
            self.memory,
            self.network,
            self.storage,
        ):
            if not 0 <= value <= 100:
                raise ValueError(
                    "Utilization must be between 0 and 100%."
                )


@dataclass(frozen=True)
class RightsizingResult:
    instance_id: str
    current_type: str
    recommended_type: str
    evaluated_smaller_type: str | None

    average_cpu: float
    peak_cpu: float
    average_memory: float
    peak_memory: float
    peak_network: float
    peak_storage: float

    projected_cpu: float | None
    projected_memory: float | None

    status: str
    reason: str

    current_cost: Decimal | None
    proposed_cost: Decimal | None
    monthly_savings: Decimal | None


def monthly_cost(instance_type, rates):
    """Return None for missing prices rather than treating them as zero."""

    rate = rates.get(instance_type)

    if rate is None:
        return None

    if (
        not isinstance(rate, Decimal)
        or not rate.is_finite()
        or rate < 0
    ):
        raise ValueError("Invalid hourly rate.")

    return rate * MONTHLY_HOURS


def analyze_resource(
    instance_id,
    instance_type,
    samples,
    rates,
    target_peak=70,
    application_allows_resize=True,
):
    """Screen an instance using CPU, memory, I/O and application constraints."""

    samples = tuple(samples)

    if not samples:
        raise ValueError(
            "At least one utilization sample is required."
        )

    if not 50 <= target_peak <= 90:
        raise ValueError(
            "Target peak utilization must be between 50 and 90%."
        )

    current = INSTANCE_SIZES[instance_type]
    candidate = INSTANCE_SIZES.get(current.smaller)

    # Calculate average and peak utilization.
    avg_cpu = mean(s.cpu for s in samples)
    peak_cpu = max(s.cpu for s in samples)

    avg_memory = mean(s.memory for s in samples)
    peak_memory = max(s.memory for s in samples)

    peak_network = max(s.network for s in samples)
    peak_storage = max(s.storage for s in samples)

    current_cost = monthly_cost(instance_type, rates)

    proposed_type = instance_type
    proposed_cost = current_cost

    projected_cpu = None
    projected_memory = None

    status = "Keep current"
    reason = "Utilization does not justify downsizing."

    if candidate is not None:

        # Estimate the same workload on the smaller configuration.
        projected_cpu = (
            peak_cpu * current.vcpu / candidate.vcpu
        )

        projected_memory = (
            peak_memory
            * current.memory_gib
            / candidate.memory_gib
        )

    # Require sufficient observations.
    if len(samples) < 24:

        status = "Review required"

        reason = (
            "Insufficient observations for a downsizing assessment."
        )

    # Identify resources that may already be experiencing high demand.
    elif peak_cpu > target_peak or peak_memory > target_peak:

        status = "Capacity review"

        reason = (
            "Observed CPU or memory peak exceeds the selected target."
        )

    # Low CPU and memory utilization are required.
    elif avg_cpu <= 30 and avg_memory <= 40:

        if candidate is None:

            reason = "No smaller same-family size is modeled."

        elif not application_allows_resize:

            status = "Review required"

            reason = (
                "Application requirements prevent automatic sizing advice."
            )

        elif peak_network > 30 or peak_storage > 30:

            status = "Review required"

            reason = (
                "Network or storage I/O peaks "
                "require further investigation."
            )

        elif max(projected_cpu, projected_memory) > target_peak:

            status = "Review required"

            reason = (
                "Projected CPU or memory peak exceeds the target."
            )

        else:

            candidate_cost = monthly_cost(
                candidate.name,
                rates,
            )

            # A smaller instance must provide a financial benefit.
            if (
                current_cost is not None
                and candidate_cost is not None
                and candidate_cost >= current_cost
            ):

                reason = (
                    "Smaller configuration does not reduce modeled cost."
                )

            else:

                proposed_type = candidate.name
                proposed_cost = candidate_cost

                status = "Rightsizing candidate"

                reason = (
                    "Low CPU and memory usage with projected headroom. "
                    "Validate I/O capacity and application performance first."
                )

    # Low CPU alone does not justify downsizing.
    elif avg_cpu <= 30:

        status = "Review required"

        reason = (
            "CPU is low, but memory utilization "
            "does not support downsizing."
        )

    savings = None

    if current_cost is not None and proposed_cost is not None:

        savings = current_cost - proposed_cost

    return RightsizingResult(
        instance_id=instance_id,
        current_type=instance_type,
        recommended_type=proposed_type,

        evaluated_smaller_type=(
            candidate.name if candidate else None
        ),

        average_cpu=avg_cpu,
        peak_cpu=peak_cpu,

        average_memory=avg_memory,
        peak_memory=peak_memory,

        peak_network=peak_network,
        peak_storage=peak_storage,

        projected_cpu=projected_cpu,
        projected_memory=projected_memory,

        status=status,
        reason=reason,

        current_cost=current_cost,
        proposed_cost=proposed_cost,
        monthly_savings=savings,
    )