"""Module 12: Compare fixed infrastructure with simulated auto scaling."""

from decimal import Decimal

import pandas as pd
import streamlit as st

from finops.simulation.pricing import (
    resolve_ec2_hourly_rate,
)

from finops.simulation.scaling import (
    DEFAULT_PERIODS,
    TrafficPeriod,
    simulate_scaling,
)


st.set_page_config(
    page_title="Scaling Analysis",
    layout="wide",
)

st.title("Infrastructure Scaling and Auto Scaling")

st.info(
    "Hypothetical EC2 fleets serving identical traffic. "
    "No real infrastructure is provisioned or modified."
)


# Infrastructure and workload configuration.

with st.form("scaling_configuration"):

    st.subheader("Infrastructure configuration")

    left, middle, right = st.columns(3)

    with left:

        instance_type = st.selectbox(
            "EC2 instance type",
            ["t3.micro", "m5.large", "c5.large"],
        )

        region = st.selectbox(
            "Region",
            ["us-east-1", "us-west-2", "eu-west-1"],
        )

        capacity = st.number_input(
            "Per-instance capacity (requests/sec)",
            min_value=0.1,
            value=5.0,
            step=0.5,
        )

        target = st.slider(
            "Target utilization (%)",
            10,
            100,
            65,
        )

    with middle:

        fixed = st.number_input(
            "Fixed instance count",
            1,
            100,
            8,
        )

        minimum = st.number_input(
            "Minimum auto scaling instances",
            1,
            100,
            2,
        )

        maximum = st.number_input(
            "Maximum auto scaling instances",
            1,
            100,
            8,
        )

    with right:

        source = st.radio(
            "EC2 pricing source",
            [
                "Manual assumption",
                "Floci Pricing API",
            ],
        )

        manual_rate = st.number_input(
            "Assumed EC2 USD/hour (manual mode)",
            min_value=0.0,
            value=0.05,
            step=0.001,
            format="%.4f",
        )

        lb_rate = st.number_input(
            "Assumed load balancer USD/hour",
            min_value=0.0,
            value=0.025,
            step=0.001,
            format="%.4f",
        )

        unit_rate = st.number_input(
            "Assumed load balancer USD/unit-hour",
            min_value=0.0,
            value=0.01,
            step=0.001,
            format="%.4f",
        )

    st.subheader("Monthly traffic distribution")

    st.caption(
        "Distribute all 730 monthly hours "
        "across four traffic levels."
    )

    periods = []

    # Dynamically create workload inputs using the default periods.
    for column, default in zip(
        st.columns(4),
        DEFAULT_PERIODS,
    ):

        with column:

            st.markdown(
                f"**{default.name} workload**"
            )

            hours = st.number_input(
                "Hours",

                min_value=1,
                max_value=730,
                value=default.hours,

                key=f"hours_{default.name}",
            )

            demand = st.number_input(
                "Peak requests/sec",

                min_value=0.0,
                value=float(default.peak_rps),

                key=f"demand_{default.name}",
            )

            units = st.number_input(
                "Avg load balancer capacity units",

                min_value=0.0,
                value=float(default.load_balancer_units),

                key=f"units_{default.name}",
            )

            periods.append(
                TrafficPeriod(
                    default.name,
                    hours,
                    Decimal(str(demand)),
                    Decimal(str(units)),
                )
            )

    submitted = st.form_submit_button(
        "Compare scaling strategies",
        type="primary",
    )


# Run the analysis when the form is submitted.

if submitted:

    try:

        if source == "Floci Pricing API":

            with st.spinner("Resolving EC2 price..."):

                rate = resolve_ec2_hourly_rate(
                    instance_type,
                    region,
                )

        else:

            rate = Decimal(str(manual_rate))

        result = simulate_scaling(
            periods,
            fixed,
            minimum,
            maximum,

            Decimal(str(capacity)),
            Decimal(target) / 100,

            rate,
            Decimal(str(lb_rate)),
            Decimal(str(unit_rate)),
        )

    except ValueError as error:

        st.error(str(error))
        st.stop()

    st.caption(
        f"EC2 pricing: {source} | "
        f"{instance_type} | {region} | "
        f"${rate:f}/hour | "
        "Linux, shared tenancy, On-Demand. "
        "Load balancer rates are manual assumptions."
    )


    # Display monthly cost metrics.

    st.subheader("Monthly cost comparison")

    a, b, c = st.columns(3)

    a.metric(
        "Fixed infrastructure",
        f"${result.fixed_total:,.2f}",
    )

    b.metric(
        "Auto scaling",
        f"${result.scaled_total:,.2f}",
    )

    # Prevent misleading savings when either fleet is undersized.
    if result.monthly_savings is None:

        c.metric(
            "Comparable savings",
            "Unavailable",
        )

        st.warning(
            "At least one fleet misses its target capacity. "

            f"Fixed: {result.fixed_shortfall_hours} hours; "

            f"Auto scaling: "
            f"{result.scaled_shortfall_hours} hours. "

            "Adjust fleet counts before interpreting "
            "cost differences as savings."
        )

    elif result.monthly_savings >= 0:

        c.metric(
            "Potential monthly savings",
            f"${result.monthly_savings:,.2f}",
        )

    else:

        c.metric(
            "Additional auto scaling cost",
            f"${-result.monthly_savings:,.2f}",
        )

    if result.savings_percent is not None:

        st.write(
            "Cost reduction relative to fixed infrastructure: "
            f"{result.savings_percent:.2f}%"
        )

    st.write(
        f"Fixed: **{result.fixed_instance_hours:,} instance-hours** | "

        f"Auto scaling: "
        f"**{result.scaled_instance_hours:,} instance-hours**"
    )


    # Compare compute and load balancer expenditures.

    costs = pd.DataFrame([
        {
            "Strategy": "Fixed",

            "EC2 compute (USD)": float(
                result.fixed_compute_cost
            ),

            "Load balancer (USD)": float(
                result.load_balancer_cost
            ),

            "Total (USD)": float(
                result.fixed_total
            ),
        },

        {
            "Strategy": "Auto scaling",

            "EC2 compute (USD)": float(
                result.scaled_compute_cost
            ),

            "Load balancer (USD)": float(
                result.load_balancer_cost
            ),

            "Total (USD)": float(
                result.scaled_total
            ),
        },
    ])

    st.dataframe(
        costs,
        hide_index=True,
        use_container_width=True,
    )

    st.bar_chart(
        costs,
        x="Strategy",

        y=[
            "EC2 compute (USD)",
            "Load balancer (USD)",
        ],
    )


    # Compare infrastructure requirements at each workload level.

    st.subheader(
        "Infrastructure capacity by workload"
    )

    table = pd.DataFrame([
        {
            "Workload": r.period.name,

            "Hours": r.period.hours,

            "Peak requests/sec": float(
                r.period.peak_rps
            ),

            "Required instances": r.required,
            "Fixed instances": r.fixed,
            "Scaled instances": r.scaled,

            "Fixed target met": r.fixed_meets_target,
            "Scaling target met": r.scaled_meets_target,

            "Fixed total (USD)": float(
                r.fixed_compute_cost
                + r.load_balancer_cost
            ),

            "Scaled total (USD)": float(
                r.scaled_compute_cost
                + r.load_balancer_cost
            ),
        }

        for r in result.periods
    ])

    st.dataframe(
        table,
        hide_index=True,
        use_container_width=True,
    )

    st.bar_chart(
        table,

        x="Workload",

        y=[
            "Required instances",
            "Fixed instances",
            "Scaled instances",
        ],

        stack=False,
    )


    # Explain the calculation model and assumptions.

    with st.expander(
        "Calculation assumptions and limitations",
        expanded=True,
    ):

        st.markdown(
            """
            - Required instances = peak requests/sec ÷
              usable instance capacity, rounded up
              (minimum one).

            - Usable capacity = per-instance throughput
              × target utilization.

            - Fixed instances run continuously
              for 730 hours.

            - Auto scaling adjusts to the required
              instance count, bounded by the minimum
              and maximum settings.

            - Compute cost = instance count
              × workload hours × hourly rate.

            - Both strategies use one load balancer.
              Its cost is the base hourly charge plus
              estimated capacity-unit hours.

            - Load balancer usage and prices are user
              assumptions, not measured traffic
              or retrieved cloud prices.

            - Scaling is instantaneous in this model.
              Startup delays, cooldown, minimum billing
              increments, traffic spikes within a period,
              availability constraints, taxes and other
              services are excluded.

            - Capacity target compliance is a model result,
              not a performance SLA.
            """
        )