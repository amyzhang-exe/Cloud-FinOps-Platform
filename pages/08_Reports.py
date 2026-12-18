import streamlit as st

from finops.cost.allocation import load_tagged_resources
from finops.cost.explorer import load_cost_data
from finops.cost.reporting import (
    build_executive_summary,
    export_summary_csv,
    export_summary_pdf,
)

st.set_page_config(page_title="Management Reports", layout="wide")
st.title("Cost Reporting & Visualization")

df, source_label, source_detail = load_cost_data(prefer_floci=False)
resources, _ = load_tagged_resources(prefer_floci=False)
summary = build_executive_summary(df, resources, data_source_label=source_label)

st.info(f"Data source: **{source_label}** — {source_detail}")

k1, k2, k3, k4 = st.columns(4)
k1.metric(f"Total Monthly Spend ({summary['latest_month']})", f"${summary['latest_monthly_spend']:,.2f}")
k2.metric("Annual Expenditure Estimate", f"${summary['annualized_spend']:,.2f}")
k3.metric("Estimated Monthly Savings", f"${summary['total_monthly_savings']:,.2f}/mo", f"{summary['savings_pct']}%")
k4.metric(
    f"Reduction Goal (>= {summary['target_savings_pct']:.0f}%)",
    "Achieved" if summary["meets_target"] else "Below Target",
)

b1, b2 = st.columns(2)
b1.download_button(
    "Download Report (CSV)",
    export_summary_csv(summary),
    file_name=f"finops_report_{summary['latest_month']}.csv",
    mime="text/csv",
)
b2.download_button(
    "Download Report (PDF)",
    export_summary_pdf(summary),
    file_name=f"finops_report_{summary['latest_month']}.pdf",
    mime="application/pdf",
)

st.subheader("Cost Trends")
st.line_chart(summary["monthly_totals"].set_index("month")["cost"])

c_svc, c_reg, c_dept = st.columns(3)
with c_svc:
    st.subheader("Service-Level Breakdown")
    st.dataframe(summary["service_breakdown"], hide_index=True, width="stretch")
with c_reg:
    st.subheader("Regional Expenditure")
    st.dataframe(summary["region_breakdown"], hide_index=True, width="stretch")
with c_dept:
    st.subheader("Department Expenditure")
    st.dataframe(summary["department_breakdown"], hide_index=True, width="stretch")

st.subheader("Budget Utilization")
st.dataframe(summary["budget_table"], hide_index=True, width="stretch")

st.subheader("Optimization Recommendations & Estimated Savings")
st.dataframe(summary["recommendations"], hide_index=True, width="stretch")

with st.expander("Cost Calculation Assumptions & Exclusions"):
    st.markdown(
        "- **Pricing & Billing Source:** Simulated billing records unless live Floci Cost Explorer returns records.\n"
        "- **Region & Billing Period:** Multi-region simulated workloads (`us-east-1`, `us-west-2`, `eu-west-1`), monthly (730 hrs/mo).\n"
        "- **Storage & Backup Rates:** Standard AWS `us-east-1` public reference rates; excludes taxes, support plans, and unmodeled data transfer.\n"
        "- **Caveat:** Optimization savings are hypothetical until workload performance and availability requirements are verified."
    )
