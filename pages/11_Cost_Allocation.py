import pandas as pd
import streamlit as st

from finops.cost.allocation import (
    allocate_costs,
    audit_tags,
    load_tagged_resources,
    probe_tagging_api,
    seed_floci_tagged_resources,
)
from finops.cost.dataset import REQUIRED_TAGS

st.set_page_config(page_title="Cost Allocation", layout="wide")
st.title("Cost Allocation & Resource Tagging")

prefer_floci = st.sidebar.checkbox("Query Floci Tagging API first", value=True)
if st.sidebar.button("Seed Sample Resources to Floci", width="stretch"):
    ok, msg = seed_floci_tagged_resources()
    (st.sidebar.success if ok else st.sidebar.warning)(msg)

if "alloc_tag_overrides" not in st.session_state:
    st.session_state["alloc_tag_overrides"] = {}

resources, source_label = load_tagged_resources(prefer_floci=prefer_floci)
for res in resources:
    if res["resource_id"] in st.session_state["alloc_tag_overrides"]:
        res["tags"] = dict(st.session_state["alloc_tag_overrides"][res["resource_id"]])

audit_df = audit_tags(resources)
st.info(f"Tag inventory source: **{source_label}** | Required tags: `{', '.join(REQUIRED_TAGS)}`")

with st.expander("Floci Tagging API Probe"):
    if st.button("Probe Floci Tagging Operations"):
        st.dataframe(pd.DataFrame(probe_tagging_api()), hide_index=True, width="stretch")

total_cost = float(audit_df["monthly_cost"].sum())
compliant = int((audit_df["tag_status"] == "Compliant").sum())
incomplete = int((audit_df["tag_status"] == "Incomplete").sum())
untagged = int((audit_df["tag_status"] == "Untagged").sum())
compliance_pct = round(compliant / len(audit_df) * 100, 1) if len(audit_df) else 0.0

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Tracked Spend", f"${total_cost:,.2f}/mo")
c2.metric("Tag Compliance", f"{compliance_pct}%", f"{compliant}/{len(audit_df)} resources")
c3.metric("Incomplete Tags", str(incomplete))
c4.metric("Untagged Resources", str(untagged))

st.subheader("Expenditure by Department, Project & Environment")
t_dept, t_proj, t_env = st.tabs(["By Department", "By Project", "By Environment"])
for tab, dim in [(t_dept, "Department"), (t_proj, "Project"), (t_env, "Environment")]:
    with tab:
        alloc_df = allocate_costs(audit_df, dim)
        left, right = st.columns(2)
        with left:
            st.bar_chart(alloc_df.set_index(dim)["monthly_cost"])
        with right:
            st.dataframe(alloc_df, hide_index=True, width="stretch")

with st.form("assign_tags_form"):
    st.subheader("Assign Tags to Resource")
    res_ids = [r["resource_id"] for r in resources]
    selected_id = st.selectbox("Select Resource", res_ids)
    current_tags = next((r["tags"] for r in resources if r["resource_id"] == selected_id), {})
    t1, t2, t3, t4, t5 = st.columns(5)
    v_dept = t1.text_input("Department", value=current_tags.get("Department", ""))
    v_proj = t2.text_input("Project", value=current_tags.get("Project", ""))
    v_env = t3.text_input("Environment", value=current_tags.get("Environment", ""))
    v_owner = t4.text_input("Owner", value=current_tags.get("Owner", ""))
    v_cc = t5.text_input("CostCenter", value=current_tags.get("CostCenter", ""))
    if st.form_submit_button("Apply Tags", type="primary"):
        new_tags = {
            k: v.strip()
            for k, v in [
                ("Department", v_dept),
                ("Project", v_proj),
                ("Environment", v_env),
                ("Owner", v_owner),
                ("CostCenter", v_cc),
            ]
            if v.strip()
        }
        st.session_state["alloc_tag_overrides"][selected_id] = new_tags
        st.rerun()

tab1, tab2, tab3 = st.tabs(["Untagged Resources", "Incomplete Tags", "Full Resource Inventory"])
with tab1:
    st.dataframe(audit_df[audit_df["tag_status"] == "Untagged"], hide_index=True, width="stretch")
with tab2:
    st.dataframe(audit_df[audit_df["tag_status"] == "Incomplete"], hide_index=True, width="stretch")
with tab3:
    st.dataframe(audit_df, hide_index=True, width="stretch")

st.download_button(
    "Export Cost Allocation Report (CSV)",
    audit_df.to_csv(index=False).encode("utf-8"),
    file_name="cost_allocation_report.csv",
    mime="text/csv",
)
