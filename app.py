from pathlib import Path

import streamlit as st

from finops.cost.allocation import load_tagged_resources
from finops.cost.explorer import load_cost_data
from finops.cost.reporting import build_executive_summary
from start_floci import FLOCI_URL, ping_floci


def _home():
    st.set_page_config(page_title="Cloud FinOps Platform", layout="wide")
    st.title("Cloud FinOps Platform")

    is_up, _ = ping_floci()
    with st.sidebar:
        if is_up:
            st.success(f"Floci Online ({FLOCI_URL})")
        else:
            st.warning(f"Floci Offline ({FLOCI_URL})")
        if st.button("Ping Floci"):
            st.rerun()

    df, source_label, source_detail = load_cost_data(prefer_floci=is_up)
    resources, _ = load_tagged_resources(prefer_floci=False)
    summary = build_executive_summary(df, resources, data_source_label=source_label)

    st.caption(f"Data source: **{source_label}** — {source_detail}")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric(f"Monthly Spend ({summary['latest_month']})", f"${summary['latest_monthly_spend']:,.2f}")
    c2.metric("Annualized Estimate", f"${summary['annualized_spend']:,.2f}")
    c3.metric("Demo Org Budget", f"${summary['org_demo_budget']:,.2f}")
    c4.metric(
        "Potential Savings",
        f"${summary['total_monthly_savings']:,.2f}/mo",
        f"{summary['savings_pct']}% vs {summary['target_savings_pct']:.0f}% goal",
    )

    left, right = st.columns(2)
    with left:
        st.subheader("Monthly Expenditure Trend")
        st.line_chart(summary["monthly_totals"].set_index("month")["cost"])
    with right:
        st.subheader("Top Services (Latest Month)")
        st.bar_chart(summary["service_breakdown"].set_index("service")["cost"])

    st.subheader("Department Budget Status")
    st.dataframe(summary["budget_table"], hide_index=True, width="stretch")


pages = [st.Page(_home, title="Home", url_path="home", default=True)]
for page_file in sorted((Path(__file__).resolve().parent / "pages").glob("*.py")):
    pages.append(st.Page(str(page_file)))

st.navigation(pages, expanded=True).run()
