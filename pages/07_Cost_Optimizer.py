"""Module 7: Rank cost opportunities and compare optimized infrastructure."""

from decimal import Decimal

import pandas as pd
import streamlit as st

from finops.optimization.engine import (
    build_plan,
)

from finops.optimization.scenario import (
    build_demo_scenario,
)


st.set_page_config(
    page_title="Cost Optimizer",
    layout="wide",
)

st.title("Intelligent Cost Optimization Engine")

st.info(
    "Rule-based analysis of a synthetic inventory "
    "using illustrative USD rates. "

    "Recommendations are hypothetical, "
    "not executed or guaranteed savings."
)


# Configure the optimization assumptions.

with st.expander(
    "Simulation assumptions",
    expanded=True,
):

    left, right = st.columns(2)

    with left:

        target = st.slider(
            "Rightsizing target peak (%)",
            50,
            90,
            70,
        )

        scaling_max = st.slider(
            "Auto scaling maximum instances",
            2,
            16,
            8,
        )

        retrieval = st.number_input(
            "Monthly S3 retrieval (GB)",
            0,
            10000,
            10,
        )

    with right:

        st.caption(
            "Assumed checks for this demonstration only"
        )

        idle = st.checkbox(
            "Idle resource verified",
            value=True,
        )

        storage = st.checkbox(
            "Smaller storage volume is suitable",
            value=True,
        )

        archive = st.checkbox(
            "Infrequent-access storage is suitable",
            value=True,
        )

        commitment = st.checkbox(
            "Stable workload suitable for commitment",
            value=True,
        )

        backups = st.checkbox(
            "Backup retention reduction approved",
            value=True,
        )


# Generate the inventory and evaluate optimization rules.

resources, recommendations = build_demo_scenario(

    target_peak=target,

    scaling_max=scaling_max,

    idle_verified=idle,

    storage_eligible=storage,

    archive_eligible=archive,

    commitment_eligible=commitment,

    backup_eligible=backups,

    retrieval_gb=retrieval,
)


# Evaluate all possible recommendations.

preview = build_plan(
    resources,
    recommendations,
)

candidates = [

    row.recommendation.key

    for row in preview.ranked

    if (
        row.savings is not None
        and row.savings > 0
    )
]

labels = {

    row.recommendation.key: (
        f"{row.recommendation.category} – "
        f"{row.recommendation.resource_id}"
    )

    for row in preview.ranked
}


# Allow users to choose which recommendations to include.

selected = st.multiselect(
    "Include recommendations in optimized scenario",

    candidates,

    default=candidates,

    format_func=lambda key: labels[key],

    key="selected_" + "_".join(candidates),
)


# Recalculate costs using only the selected recommendations.

plan = build_plan(
    resources,
    recommendations,
    selected,
)


# Display the overall optimization summary.

st.subheader("Optimization summary")

a, b, c, d = st.columns(4)

a.metric(
    "Original monthly cost",
    f"${plan.original_cost:,.2f}",
)

b.metric(
    "Optimized monthly cost",
    f"${plan.optimized_cost:,.2f}",
)

c.metric(
    "Potential monthly savings",
    f"${plan.monthly_savings:,.2f}",
)

d.metric(
    "Cost reduction",

    (
        f"{plan.savings_percent:.2f}%"

        if plan.savings_percent is not None

        else "N/A"
    ),
)

st.caption(
    f"Annualized potential savings: "
    f"${plan.monthly_savings * 12:,.2f} "

    "| Monthly model: 730 hours"
)


# Compare optimization savings against the organization's target.

st.subheader("Management savings target")

st.caption(
    "Enter the organization's total monthly expenditure "
    "before optimization for the same billing period."
)

budget = Decimal("5000")
target_fraction = Decimal("0.15")

organization_cost = Decimal(str(

    st.number_input(
        "Organization monthly expenditure (USD)",

        min_value=float(plan.original_cost),

        value=max(
            5000.0,
            float(plan.original_cost),
        ),

        step=100.0,

        help=(
            "The default $5,000 expenditure is "
            "a hypothetical scenario, not the budget itself."
        ),
    )
))


# Calculate organization-wide expenditure and savings.

organization_optimized = (
    organization_cost
    - plan.monthly_savings
)

required_savings = (
    organization_cost
    * target_fraction
)

remaining_savings = max(
    Decimal("0"),

    required_savings
    - plan.monthly_savings,
)

organization_reduction = (
    plan.monthly_savings
    / organization_cost
    * 100
)


# Display organization-wide financial metrics.

m1, m2, m3 = st.columns(3)

m1.metric(
    "Organization budget",
    f"${budget:,.2f}",
)

m2.metric(
    "Organization optimized spend",
    f"${organization_optimized:,.2f}",
)

m3.metric(
    "Organization cost reduction",
    f"{organization_reduction:.2f}%",
)


# Determine whether the 15% savings target has been reached.

if remaining_savings == 0:

    st.success(
        "The modeled recommendations meet "
        "the 15% savings target."
    )

else:

    st.warning(
        "Additional monthly savings needed to meet 15%: "
        f"${remaining_savings:,.2f}"
    )


# Determine whether the optimized expenditure is within budget.

budget_difference = (
    budget - organization_optimized
)

st.write(

    f"Remaining budget after optimization: "
    f"${budget_difference:,.2f}"

    if budget_difference >= 0

    else f"Amount over budget after optimization: "
    f"${-budget_difference:,.2f}"
)

st.caption(
    "Illustrative scenario. Only combine savings with "
    "a total that includes these same resources and "
    "no duplicate savings from other modules."
)


# Prepare the management cost summary for export.

summary = pd.DataFrame([{

    "Scenario": "Hypothetical scope-aligned organization",

    "Monthly budget (USD)": float(
        budget
    ),

    "Original organization spend (USD)": float(
        organization_cost
    ),

    "Modeled inventory cost (USD)": float(
        plan.original_cost
    ),

    "Selected potential savings (USD)": float(
        plan.monthly_savings
    ),

    "Optimized organization spend (USD)": float(
        organization_optimized
    ),

    "Savings target (%)": 15,

    "Estimated organization reduction (%)": float(
        organization_reduction
    ),

    "Additional savings required (USD)": float(
        remaining_savings
    ),

    "Budget remaining (USD)": float(
        budget_difference
    ),
}])


# Export the management cost summary as CSV.

st.download_button(
    "Download management cost summary",

    summary.to_csv(
        index=False
    ).encode("utf-8"),

    "management_cost_summary.csv",

    "text/csv",
)


# Display prioritized recommendations.

st.subheader(
    "Prioritized recommendations"
)

rank = 0
rows = []

for row in plan.ranked:

    rec = row.recommendation

    priority = None

    if (
        row.savings is not None
        and row.savings > 0
    ):

        rank += 1
        priority = rank

    rows.append({

        "Rank": priority,

        "Category": rec.category,

        "Resource": (
            rec.resource_id
            or "Inventory-wide"
        ),

        "Issue": rec.issue,

        "Recommendation": rec.action,

        "Original cost (USD)": (
            float(row.current_cost)

            if row.current_cost is not None

            else None
        ),

        "Proposed cost (USD)": (
            float(rec.proposed_cost)

            if rec.proposed_cost is not None

            else None
        ),

        "Potential savings (USD)": (
            float(row.savings)

            if row.savings is not None

            else None
        ),

        "Status": row.status,

        "Required validation": rec.validation,
    })


table = pd.DataFrame(rows)

st.dataframe(
    table,
    hide_index=True,
    use_container_width=True,
)


# Compare original and optimized resource costs.

st.subheader(
    "Original vs. optimized infrastructure"
)

comparison = pd.DataFrame([

    {
        "Resource": row.resource.resource_id,

        "Description": row.resource.description,

        "Original monthly cost (USD)": float(
            row.resource.monthly_cost
        ),

        "Optimized monthly cost (USD)": float(
            row.optimized_cost
        ),
    }

    for row in plan.comparison
])

st.dataframe(
    comparison,
    hide_index=True,
    use_container_width=True,
)

st.bar_chart(
    comparison,

    x="Resource",

    y=[
        "Original monthly cost (USD)",
        "Optimized monthly cost (USD)",
    ],

    stack=False,
)


# Visualize the recommendations included in the optimized scenario.

included = [

    row

    for row in plan.ranked

    if row.status == "Included (hypothetical)"
]

if included:

    st.subheader(
        "Savings by included recommendation"
    )

    savings = pd.DataFrame([

        {
            "Recommendation": labels[
                row.recommendation.key
            ],

            "Monthly savings (USD)": float(
                row.savings
            ),
        }

        for row in included
    ])

    st.bar_chart(
        savings,

        x="Recommendation",

        y="Monthly savings (USD)",
    )


# Export recommendations as CSV.

st.download_button(
    "Download recommendation CSV",

    table.to_csv(
        index=False
    ).encode("utf-8"),

    "optimization_recommendations.csv",

    "text/csv",
)


# Document optimization assumptions and limitations.

with st.expander(
    "Cost model and limitations",
    expanded=True,
):

    st.markdown(
        """
        - The modeled fleets, standalone EC2 instance
          and storage pools are separate resources.

        - At most one recommendation per resource
          is included in the cost comparison.

        - Rightsizing reuses Module 10; auto scaling
          reuses Module 12 and Module 6's capacity
          calculations.

        - Missing or unquantified savings are excluded
          from the total. Recommendations increasing
          cost or failing capacity checks are excluded.

        - The storage-class estimate includes modeled
          retrieval charges and an incremental monthly
          request/transition allowance of $1.

        - Commitment costs assume a 20% effective
          amortized discount. No actual purchasing
          terms or commitments are applied.

        - The management savings target uses a
          $5,000 monthly budget and a 15% cost
          reduction objective.

        - Organization-wide savings are calculated
          using the entered total monthly expenditure
          and the selected optimization recommendations.

        - The model uses illustrative rates; common
          charges, taxes, migration costs, retained
          disks attached to idle compute and unmodeled
          service fees are outside its scope.

        - Backup reductions represent steady-state
          estimates after an approved retention change.

        - No resources are changed by this dashboard.
        """
    )