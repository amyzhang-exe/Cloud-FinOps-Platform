"""Module 10: Analyze utilization and estimate rightsizing savings."""

import pandas as pd
import streamlit as st

from finops.simulation.pricing import resolve_ec2_hourly_rate

from finops.utilization.rightsizing import (
    ASSUMED_RATES,
    INSTANCE_SIZES,
    analyze_resource,
)

from finops.utilization.sample_data import (
    PROFILES,
    generate_samples,
)


st.set_page_config(
    page_title="Resource Utilization",
    layout="wide",
)

st.title("Resource Utilization and Rightsizing")

st.info(
    "Utilization is synthetic, not live CloudWatch data. "
    "All recommendations are candidates for investigation."
)


# Analysis configuration.

left, right = st.columns(2)

with left:

    days = st.slider(
        "Observation period (days)",
        7,
        30,
        14,
    )

    target = st.slider(
        "Maximum target CPU/memory peak (%)",
        50,
        90,
        70,
    )

with right:

    region = st.selectbox(
        "Region",
        ["us-east-1", "us-west-2", "eu-west-1"],
    )

    source = st.radio(
        "Pricing source",
        ["Manual assumption", "Floci Pricing API"],
    )


# Resolve prices without silently substituting missing rates.

if source == "Manual assumption":

    rates = ASSUMED_RATES

    st.caption(
        "Illustrative hourly rates in USD, "
        "not live cloud prices."
    )

else:

    @st.cache_data(ttl=300, show_spinner=False)
    def load_rates(selected_region):

        resolved = {}
        unavailable = []

        for instance_type in INSTANCE_SIZES:

            try:

                resolved[instance_type] = resolve_ec2_hourly_rate(
                    instance_type,
                    selected_region,
                )

            except ValueError:

                unavailable.append(instance_type)

        return resolved, unavailable

    with st.spinner("Resolving Floci prices..."):

        rates, missing = load_rates(region)

    if missing:

        st.warning(
            "Floci prices unavailable for "
            + ", ".join(missing)
            + ". Affected cost estimates will "
            "be shown as unavailable."
        )


st.caption(
    f"{region} | Linux, shared tenancy, "
    "On-Demand | 730 hours/month"
)


# Display configuration specifications and prices.

with st.expander(
    "Instance configurations and hourly rates"
):

    configuration_table = pd.DataFrame([
        {
            "Instance type": size.name,
            "vCPU": size.vcpu,
            "Memory (GiB)": size.memory_gib,

            "Hourly rate (USD)": (
                float(rates[size.name])
                if size.name in rates
                else None
            ),
        }
        for size in INSTANCE_SIZES.values()
    ])

    st.dataframe(
        configuration_table,
        hide_index=True,
        use_container_width=True,
    )


# Generate monitoring history for each resource.

history = {
    profile.instance_id: generate_samples(
        profile,
        days,
    )
    for profile in PROFILES
}


# Analyze resources using the rightsizing engine.

results = [
    analyze_resource(
        profile.instance_id,
        profile.instance_type,
        history[profile.instance_id],
        rates,
        target_peak=target,

        application_allows_resize=(
            profile.application_allows_resize
        ),
    )
    for profile in PROFILES
]


# Calculate dashboard metrics.

candidates = [
    item
    for item in results
    if item.status == "Rightsizing candidate"
]

known_savings = sum(
    item.monthly_savings
    for item in candidates
    if item.monthly_savings is not None
)

complete = all(
    item.monthly_savings is not None
    for item in candidates
)

k1, k2, k3 = st.columns(3)

k1.metric(
    "Instances analyzed",
    len(results),
)

k2.metric(
    "Rightsizing candidates",
    len(candidates),
)

k3.metric(
    (
        "Estimated monthly savings"
        if complete
        else "Known monthly savings (partial)"
    ),
    f"${known_savings:,.2f}",
)


# Resource utilization overview.

st.subheader("Resource utilization overview")

table = pd.DataFrame([
    {
        "Instance": item.instance_id,
        "Current type": item.current_type,

        "Avg CPU (%)": round(item.average_cpu, 1),
        "Peak CPU (%)": round(item.peak_cpu, 1),

        "Avg memory (%)": round(item.average_memory, 1),
        "Peak memory (%)": round(item.peak_memory, 1),

        "Peak network (%)": round(item.peak_network, 1),
        "Peak storage I/O (%)": round(item.peak_storage, 1),

        "Status": item.status,
    }
    for item in results
])

st.dataframe(
    table,
    hide_index=True,
    use_container_width=True,
)

st.bar_chart(
    table,
    x="Instance",
    y=["Avg CPU (%)", "Avg memory (%)"],
    stack=False,
)


# Historical utilization visualization.

st.subheader("Historical utilization")

selected = st.selectbox(
    "Select resource",

    [
        profile.instance_id
        for profile in PROFILES
    ],

    format_func=lambda value: next(
        f"{p.instance_id} – {p.name}"
        for p in PROFILES
        if p.instance_id == value
    ),
)

trend = pd.DataFrame([
    {
        "Observation hour": hour + 1,

        "CPU (%)": sample.cpu,
        "Memory (%)": sample.memory,
        "Network (%)": sample.network,
        "Storage I/O (%)": sample.storage,
    }

    for hour, sample in enumerate(
        history[selected]
    )
])

st.line_chart(
    trend,

    x="Observation hour",

    y=[
        "CPU (%)",
        "Memory (%)",
        "Network (%)",
        "Storage I/O (%)",
    ],
)


# Recommended configurations and potential savings.

st.subheader("Rightsizing recommendations")

recommendations = pd.DataFrame([
    {
        "Instance": item.instance_id,

        "Current type": item.current_type,
        "Evaluated smaller type": item.evaluated_smaller_type,
        "Proposed type": item.recommended_type,

        "Smaller-size peak CPU (%)": (
            round(item.projected_cpu, 1)
            if item.projected_cpu is not None
            else None
        ),

        "Smaller-size peak memory (%)": (
            round(item.projected_memory, 1)
            if item.projected_memory is not None
            else None
        ),

        "Current monthly cost (USD)": (
            float(item.current_cost)
            if item.current_cost is not None
            else None
        ),

        "Proposed monthly cost (USD)": (
            float(item.proposed_cost)
            if item.proposed_cost is not None
            else None
        ),

        "Monthly savings (USD)": (
            float(item.monthly_savings)
            if item.monthly_savings is not None
            else None
        ),

        "Status": item.status,
        "Reason": item.reason,
    }

    for item in results
])

st.dataframe(
    recommendations,
    hide_index=True,
    use_container_width=True,
)


# Explain the rules and estimation limitations.

with st.expander(
    "Rules, assumptions and limitations",
    expanded=True,
):

    st.markdown(
        """
        - Synthetic hourly data covers CPU, memory,
          network and storage I/O.

        - Low utilization requires average CPU ≤ 30%
          and memory ≤ 40%.

        - Only smaller same-family configurations
          are considered.

        - Projected peak CPU and memory must remain
          below or at the chosen target.

        - Observed network or storage I/O peaks above
          30% block downsizing.

        - Application constraints and missing observations
          can block recommendations.

        - Monthly savings = (current hourly rate −
          proposed hourly rate) × 730.

        - Missing prices are not counted as zero.
          Costs exclude non-compute charges.

        - CPU/memory projection assumes unchanged demand
          and linear capacity. Network/storage percentages
          are screening signals, not guarantees of the
          smaller instance's network or storage throughput.

        - Verify actual instance specifications,
          application requirements, I/O limits,
          workload peaks, availability and load-test
          before any resize.
        """
    )