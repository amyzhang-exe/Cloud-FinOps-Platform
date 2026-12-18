import pandas as pd
import streamlit as st

from finops.cost.explorer import (
    breakdown,
    compare_periods,
    daily_totals,
    load_cost_data,
    monthly_totals,
    probe_ce_api,
)

st.set_page_config(page_title="Cost Explorer", layout="wide")
st.title("Cloud Cost Explorer")

prefer_floci = st.sidebar.checkbox("Try Floci Cost Explorer API first", value=True)
df, source_label, source_detail = load_cost_data(prefer_floci=prefer_floci)

if source_label.startswith("Floci"):
    st.success(f"{source_label}: {source_detail}")
else:
    st.info(f"{source_label}: {source_detail}")

with st.expander("Floci Cost Explorer API Probe"):
    if st.button("Probe Floci CE Operations"):
        st.dataframe(pd.DataFrame(probe_ce_api()), hide_index=True, width="stretch")

services = sorted(df["service"].unique())
regions = sorted(df["region"].unique())
sel_services = st.sidebar.multiselect("Services", services, default=services)
sel_regions = st.sidebar.multiselect("Regions", regions, default=regions)

filtered = df[df["service"].isin(sel_services) & df["region"].isin(sel_regions)]
if filtered.empty:
    st.warning("No billing records match the selected filters.")
    st.stop()

m_df = monthly_totals(filtered)
d_df = daily_totals(filtered)
svc_df = breakdown(filtered, "service")
reg_df = breakdown(filtered, "region")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Expenditure", f"${filtered['cost'].sum():,.2f}")
c2.metric(f"Latest Month ({m_df['month'].iloc[-1]})", f"${m_df['cost'].iloc[-1]:,.2f}")
c3.metric("Top Expensive Service", str(svc_df["service"].iloc[0]), f"${svc_df['cost'].iloc[0]:,.2f} ({svc_df['share_pct'].iloc[0]}%)")
c4.metric("Most Expensive Region", str(reg_df["region"].iloc[0]), f"${reg_df['cost'].iloc[0]:,.2f} ({reg_df['share_pct'].iloc[0]}%)")

left, right = st.columns(2)
with left:
    st.subheader("Monthly Expenditure")
    st.bar_chart(m_df.set_index("month")["cost"])
with right:
    st.subheader("Daily Cost Trend")
    st.line_chart(d_df.set_index("date")["cost"])

left2, right2 = st.columns(2)
with left2:
    st.subheader("Top Expensive Services & Breakdown")
    st.bar_chart(svc_df.set_index("service")["cost"])
    st.dataframe(svc_df, hide_index=True, width="stretch")
with right2:
    st.subheader("Regional Breakdown")
    st.bar_chart(reg_df.set_index("region")["cost"])
    st.dataframe(reg_df, hide_index=True, width="stretch")

st.subheader("Period Cost Comparison")
months = m_df["month"].tolist()
if len(months) >= 2:
    p1, p2 = st.columns(2)
    period_a = p1.selectbox("Baseline Month", months, index=max(0, len(months) - 2))
    period_b = p2.selectbox("Comparison Month", months, index=len(months) - 1)
    cmp = compare_periods(filtered, period_a, period_b)
    k1, k2, k3 = st.columns(3)
    k1.metric(period_a, f"${cmp['total_a']:,.2f}")
    k2.metric(period_b, f"${cmp['total_b']:,.2f}")
    k3.metric("Change", f"${cmp['delta']:+,.2f}", f"{cmp['delta_pct']:+.1f}%")
    st.dataframe(cmp["by_service"], hide_index=True, width="stretch")

st.download_button(
    "Export Cost Analysis (CSV)",
    filtered.to_csv(index=False).encode("utf-8"),
    file_name="cost_explorer_export.csv",
    mime="text/csv",
)
