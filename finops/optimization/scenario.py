"""Generate a synthetic inventory and evaluate cost optimization rules."""

from decimal import Decimal

from finops.optimization.engine import (
    Recommendation,
    ResourceCost,
)

from finops.simulation.scaling import (
    DEFAULT_PERIODS,
    simulate_scaling,
)

from finops.simulation.workload import (
    MONTHLY_HOURS,
)

from finops.utilization.rightsizing import (
    ASSUMED_RATES,
    analyze_resource,
)

from finops.utilization.sample_data import (
    PROFILES,
    generate_samples,
)


D = Decimal


def build_demo_scenario(
    target_peak=70,
    scaling_max=8,
    idle_verified=True,
    storage_eligible=True,
    archive_eligible=True,
    commitment_eligible=True,
    backup_eligible=True,
    retrieval_gb=10,
):
    """Model separate cost pools to prevent overlapping recommendations."""

    if (
        type(retrieval_gb) is not int
        or retrieval_gb < 0
    ):

        raise ValueError(
            "Retrieval volume must be a nonnegative integer."
        )

    resources = []
    recommendations = []

    def add_rule(
        key,
        resource_id,
        description,
        baseline,
        category,
        issue,
        action,
        proposed,
        validation,
    ):
        """Add a resource and its optimization recommendation."""

        resources.append(
            ResourceCost(
                resource_id,
                description,
                baseline,
            )
        )

        recommendations.append(
            Recommendation(
                key,
                resource_id,
                category,
                issue,
                action,
                proposed,
                validation,
            )
        )


    # Rule 1: Reuse Module 10's EC2 rightsizing analysis.

    for profile in PROFILES:

        result = analyze_resource(
            profile.instance_id,
            profile.instance_type,

            generate_samples(profile),

            ASSUMED_RATES,

            target_peak=target_peak,

            application_allows_resize=(
                profile.application_allows_resize
            ),
        )

        candidate = (
            result.status == "Rightsizing candidate"
        )

        add_rule(
            "resize-" + profile.instance_id,

            profile.instance_id,

            profile.name,

            result.current_cost,

            "Rightsizing",

            result.reason,

            (
                f"Evaluate {result.current_type} "
                f"→ {result.recommended_type}"

                if candidate

                else "Retain size and review utilization"
            ),

            (
                result.proposed_cost
                if candidate
                else None
            ),

            "Validate peak demand, application constraints, "
            "I/O and availability.",
        )


    # Rule 2: Reuse Module 12 on a separate application fleet.

    scaling = simulate_scaling(
        DEFAULT_PERIODS,

        8,
        2,
        scaling_max,

        D("5"),
        D("0.65"),

        D("0.05"),
        D("0.025"),
        D("0.01"),
    )

    add_rule(
        "scaling",

        "WEB-FLEET",

        "Separate e-commerce fleet",

        scaling.fixed_total,

        "Auto scaling",

        (
            "Fixed capacity runs throughout low-demand periods."

            if scaling.monthly_savings is not None

            else "At least one fleet misses the modeled capacity target."
        ),

        "Evaluate dynamic scaling with adequate capacity.",

        (
            scaling.scaled_total

            if scaling.monthly_savings is not None

            else None
        ),

        "Test startup delays, cooldown, workload peaks "
        "and service availability.",
    )


    # Rule 3: Identify a separate unused EC2 instance.

    idle_cost = (
        MONTHLY_HOURS
        * D("0.05")
    )

    add_rule(
        "idle",

        "IDLE-01",

        "Unused test instance (compute only)",

        idle_cost,

        "Idle EC2",

        "Synthetic inventory: no workload for 14 days.",

        "Stop the instance after confirming it is unused.",

        D("0") if idle_verified else None,

        "Confirm ownership, dependencies, scheduled jobs "
        "and data retention.",
    )


    # Rule 4: Identify excessive provisioned block storage.

    add_rule(
        "storage",

        "EBS-01",

        "Provisioned block storage",

        D("500") * D("0.08"),

        "Excess storage",

        "500 GB allocated; 200 GB used.",

        "Evaluate migration to a 300 GB volume.",

        (
            D("300") * D("0.08")
            if storage_eligible
            else None
        ),

        "Validate growth, IOPS, throughput, backups "
        "and migration downtime.",
    )


    # Rule 5: Evaluate infrequently accessed object storage.
    # Include retrieval and assumed incremental request/transition costs.

    archive_cost = (
        D("500") * D("0.0125")
        + D(retrieval_gb) * D("0.01")
        + D("1")
    )

    add_rule(
        "archive",

        "S3-01",

        "Infrequently accessed object storage",

        D("500") * D("0.023"),

        "Storage class",

        "500 GB of infrequently accessed objects.",

        "Evaluate a lower-cost, infrequent-access storage class.",

        (
            archive_cost
            if archive_eligible
            else None
        ),

        "Check object size, retention, retrieval charges "
        "and access requirements.",
    )


    # Rule 6: Evaluate commitment pricing for a separate stable fleet.

    stable_cost = (
        3
        * MONTHLY_HOURS
        * D("0.10")
    )

    add_rule(
        "commitment",

        "STABLE-FLEET",

        "Three continuously running instances",

        stable_cost,

        "Commitment pricing",

        "Synthetic workload runs continuously "
        "and is assumed predictable.",

        "Evaluate fully amortized commitment pricing "
        "with a modeled 20% discount.",

        (
            stable_cost * D("0.80")

            if commitment_eligible

            else None
        ),

        "Verify actual commitment terms, coverage, "
        "utilization and break-even.",
    )


    # Rule 7: Evaluate unnecessary backup storage.

    add_rule(
        "backups",

        "BACKUP-01",

        "Backup storage",

        D("400") * D("0.05"),

        "Backup retention",

        "400 GB of retained backups; "
        "200 GB modeled after policy review.",

        "Review the retention policy and remove only eligible backups.",

        (
            D("200") * D("0.05")
            if backup_eligible
            else None
        ),

        "Confirm restore requirements, compliance, "
        "dependencies and approvals.",
    )


    # Rule 8: Recommend resource tagging.
    # Tagging has no directly quantified financial savings.

    recommendations.append(

        Recommendation(
            "tagging",

            None,

            "Cost allocation",

            "Synthetic inventory includes resources "
            "missing owner and project tags.",

            "Add a consistent owner, project "
            "and environment tagging policy.",

            None,

            "Confirm tag ownership and cost allocation "
            "reporting requirements.",
        )
    )

    return (
        tuple(resources),
        tuple(recommendations),
    )