"""Module 6: Compare EC2 infrastructure and costs across workloads."""

from decimal import Decimal

import pandas as pd
import streamlit as st

from finops.simulation.pricing import resolve_ec2_hourly_rate
from finops.simulation.workload import simulate_workload


st.set_page_config(
    page_title="Workload Simulator",
    layout="wide",
)

st.title("Cloud Workload Simulator")

st.info(
    "Simulated e-commerce application traffic. "
    "Results estimate EC2 compute costs only "
    "and are not actual AWS bills."
)


with st.form("workload_configuration"):

    st.subheader("Infrastructure configuration")

    left, right = st.columns(2)

    with left:

        instance_type = st.selectbox(
            "EC2 instance type",
            ["t3.micro", "m5.large", "c5.large"],
        )

        region = st.selectbox(
            "Region",
            ["us-east-1", "us-west-2", "eu-west-1"],
        )

        minimum = st.number_input(
            "Minimum instances",
            min_value=1,
            max_value=100,
            value=2,
        )

        capacity = st.number_input(
            "Maximum requests/second per instance",
            min_value=0.1,
            value=5.0,
            step=0.5,
            help=(
                "Enter an assumed or benchmarked "
                "throughput for this instance."
            ),
        )

    with right:

        pricing_source = st.radio(
            "Pricing source",
            ["Floci Pricing API", "Manual assumption"],
            index=1,
        )

        manual_rate = st.number_input(
            "Assumed USD/hour (manual mode only)",
            min_value=0.0,
            value=0.05,
            step=0.001,
            format="%.4f",
        )

        peak_factor = st.number_input(
            "Peak-to-average traffic multiplier",
            min_value=1.0,
            value=4.0,
            step=0.5,
        )

        target = st.slider(
            "Target capacity utilization (%)",
            10,
            100,
            65,
        )

    st.subheader("Monthly workload scenarios")

    low_col, medium_col, high_col = st.columns(3)

    with low_col:

        low = st.number_input(
            "Low requests",
            min_value=0,
            value=1_000_000,
        )

    with medium_col:

        medium = st.number_input(
            "Medium requests",
            min_value=0,
            value=5_000_000,
        )

    with high_col:

        high = st.number_input(
            "High requests",
            min_value=0,
            value=15_000_000,
        )

    submitted = st.form_submit_button(
        "Run simulation",
        type="primary",
    )


if submitted:

    if not low < medium < high:

        st.error(
            "Enter increasing request volumes "
            "for Low, Medium and High."
        )

        st.stop()

    # Do not silently replace an unavailable Floci price with an assumption.
    try:

        if pricing_source == "Floci Pricing API":

            with st.spinner("Resolving EC2 pricing..."):

                rate = resolve_ec2_hourly_rate(
                    instance_type,
                    region,
                )

        else:

            rate = Decimal(str(manual_rate))

        results = [
            simulate_workload(
                name,
                requests,
                Decimal(str(capacity)),
                Decimal(str(peak_factor)),
                Decimal(target) / 100,
                rate,
                minimum,
            )
            for name, requests in (
                ("Low", low),
                ("Medium", medium),
                ("High", high),
            )
        ]

    except ValueError as error:

        st.error(str(error))

        st.caption(
            "If pricing is unavailable, "
            "select Manual assumption and rerun."
        )

        st.stop()

    st.caption(
        f"Pricing: {pricing_source} | "
        f"{region} | {instance_type} | "
        f"Linux, shared tenancy, On-Demand | "
        f"${rate:f}/hour"
    )

    st.subheader("Simulation results")

    for column, result in zip(
        st.columns(3),
        results,
    ):

        column.metric(
            f"{result.name} workload",
            f"${result.monthly_cost:,.2f}/month",
        )

        column.caption(
            f"{result.instances} EC2 instances"
        )

    # Convert results into a table for visualization.
    table = pd.DataFrame([
        {
            "Scenario": item.name,
            "Monthly requests": item.monthly_requests,
            "Peak requests/sec": float(
                item.peak_requests_per_second
            ),
            "EC2 instances": item.instances,
            "Monthly cost (USD)": float(
                item.monthly_cost
            ),
            "Annual cost (USD)": float(
                item.annual_cost
            ),
        }
        for item in results
    ])

    st.dataframe(
        table,
        hide_index=True,
        use_container_width=True,
    )

    st.subheader(
        "Traffic growth vs. monthly expenditure"
    )

    st.line_chart(
        table,
        x="Monthly requests",
        y="Monthly cost (USD)",
    )

    st.subheader(
        "Infrastructure required by workload"
    )

    st.bar_chart(
        table,
        x="Monthly requests",
        y="EC2 instances",
    )

    high_growth = (
        results[-1].monthly_cost
        - results[0].monthly_cost
    )

    st.write(
        "Additional monthly compute cost "
        f"from Low to High: ${high_growth:,.2f}"
    )

    with st.expander(
        "Calculation assumptions and limitations",
        expanded=True,
    ):

        st.markdown(
            """
            - Average requests/sec = monthly requests
              ÷ (730 × 3,600).

            - Peak requests/sec = average requests/sec
              × peak multiplier.

            - Required instances = peak demand
              ÷ usable per-instance capacity,
              rounded up, subject to the minimum
              instance count.

            - Usable capacity = per-instance throughput
              × target utilization.

            - Monthly cost = instances × 730 hours
              × hourly rate.

            - Annual cost = monthly cost × 12,
              with unchanged demand and rates.

            - Throughput and traffic are hypothetical
              inputs, not measured EC2 performance.
              Validate capacity with load tests.

            - Estimates exclude EBS, databases, S3,
              networking, load balancers, taxes,
              discounts, and burst credits.
            """
        )