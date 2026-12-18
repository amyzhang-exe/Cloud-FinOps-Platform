"""Generate repeatable hourly utilization data for hypothetical EC2 resources."""

from dataclasses import dataclass
from random import Random

from finops.utilization.rightsizing import UtilizationSample


@dataclass(frozen=True)
class ResourceProfile:
    instance_id: str
    name: str
    instance_type: str
    baseline: tuple
    application_allows_resize: bool = True


# Baselines represent CPU, memory, network and storage I/O percentages.
PROFILES = (
    ResourceProfile(
        "EC2-01",
        "Development web",
        "m5.xlarge",
        (12, 18, 8, 7),
    ),

    ResourceProfile(
        "EC2-02",
        "Production API",
        "c5.xlarge",
        (72, 52, 35, 28),
    ),

    ResourceProfile(
        "EC2-03",
        "Analytics worker",
        "m5.xlarge",
        (15, 62, 12, 14),
    ),

    ResourceProfile(
        "EC2-04",
        "Background worker",
        "c5.xlarge",
        (10, 16, 9, 8),
    ),

    ResourceProfile(
        "EC2-05",
        "File processing",
        "m5.xlarge",
        (14, 20, 48, 55),
    ),

    ResourceProfile(
        "EC2-06",
        "Restricted application",
        "m5.xlarge",
        (12, 18, 8, 7),
        False,
    ),
)


def generate_samples(profile, days=14):
    """Generate repeatable hourly observations with daily variation."""

    if type(days) is not int or not 1 <= days <= 90:

        raise ValueError(
            "Observation days must be between 1 and 90."
        )

    # Use a fixed seed so each instance produces repeatable data.
    random = Random(profile.instance_id)

    samples = []

    for hour in range(days * 24):

        # Simulate higher resource activity during business hours.
        daytime = 4 if 9 <= hour % 24 < 18 else 0

        values = [
            round(
                max(
                    0,
                    min(
                        100,
                        base + daytime + random.uniform(-4, 4),
                    ),
                ),
                2,
            )
            for base in profile.baseline
        ]

        samples.append(
            UtilizationSample(*values)
        )

    return tuple(samples)