import pandas as pd
import streamlit as st

from finops.cost.budgets import (
    create_floci_budget,
    evaluate_budgets,
    fetch_floci_budgets,
    probe_budgets_api,
)
from finops.cost.dataset import DEFAULT_BUDGETS, DEMO_BUDGETS
from finops.cost.explorer import load_cost_data, monthly_totals

st.set_page_config(page_title="Budget Management", layout="wide")
st.title("Cloud Budget Management")

BUDGET_SETS = {
    "Module 9 Departmental Budgets ($7,000)": DEFAULT_BUDGETS,
    "Final Demo Budget ($5,000)": DEMO_BUDGETS,
}
BASE_DEPTS = list(DEFAULT_BUDGETS.keys())


def _fill_budget_inputs(budgets: dict[str, float]) -> None:
    for dept in BASE_DEPTS:
        st.session_state[f"bud_limit_{dept}"] = float(budgets[dept])


if "bud_applied" not in st.session_state:
    _fill_budget_inputs(DEFAULT_BUDGETS)
    st.session_state["bud_warn_pct"] = 80.0
    st.session_state["bud_applied"] = dict(DEFAULT_BUDGETS)
    st.session_state["bud_source"] = "Module 9 Departmental Budgets ($7,000)"

with st.sidebar:
    chosen_set = st.selectbox("Budget Baseline", list(BUDGET_SETS.keys()))
    if st.button("Auto-Fill Budget Inputs", width="stretch"):
        _fill_budget_inputs(BUDGET_SETS[chosen_set])
        st.session_state["bud_pending"] = chosen_set
        st.rerun()
    if st.button("Load Budgets from Floci API", width="stretch"):
        loaded, src = fetch_floci_budgets()
        st.session_state["bud_applied"] = loaded
        st.session_state["bud_source"] = src

pending_slot = st.empty()
if st.session_state.get("bud_pending"):
    pending_slot.warning(f"Loaded **{st.session_state['bud_pending']}** into inputs below. Click **Apply Budgets** to evaluate.")

with st.form("budgets_form"):
    st.subheader("Department Monthly Budgets & Warning Threshold")
    warn_pct = st.slider("Warning Threshold (%)", 50.0, 95.0, step=5.0, key="bud_warn_pct")
    cols = st.columns(len(BASE_DEPTS))
    draft = {
        dept: col.number_input(f"{dept} ($)", min_value=50.0, step=50.0, key=f"bud_limit_{dept}")
        for col, dept in zip(cols, BASE_DEPTS)
    }
    if st.form_submit_button("Apply Budgets", type="primary"):
        updated = dict(st.session_state["bud_applied"])
        updated.update({k: float(v) for k, v in draft.items()})
        st.session_state["bud_applied"] = updated
        st.session_state["bud_source"] = st.session_state.pop("bud_pending", None) or "Custom Budgets"
        pending_slot.empty()

with st.form("create_budget_form"):
    st.subheader("Create / Update Budget (Optional Floci Sync)")
    s1, s2, s3 = st.columns([2, 1, 1], vertical_alignment="bottom")
    new_dept = s1.text_input("Department Name", value="E-commerce")
    new_limit = s2.number_input("Monthly Budget ($)", min_value=50.0, value=3000.0, step=100.0)
    push_floci = s3.checkbox("Create in Floci Budgets API", value=False)
    if st.form_submit_button("Save Budget"):
        dept_clean = new_dept.strip()
        if dept_clean:
            st.session_state["bud_applied"][dept_clean] = float(new_limit)
            if push_floci:
                ok, msg = create_floci_budget(dept_clean, float(new_limit))
                (st.success if ok else st.warning)(msg)
            else:
                st.success(f"Saved budget for '{dept_clean}' (${new_limit:,.2f}/mo).")

st.info(f"Budget source: **{st.session_state['bud_source']}** | Spend source: **Simulated Billing Dataset**")

with st.expander("Floci AWS Budgets API Probe"):
    if st.button("Probe Floci Budgets API"):
        st.dataframe(pd.DataFrame(probe_budgets_api()), hide_index=True, width="stretch")

df, _, _ = load_cost_data(prefer_floci=False)
latest_month = str(monthly_totals(df)["month"].iloc[-1])
latest_spend = df[df["month"] == latest_month].groupby("department")["cost"].sum().to_dict()
result_df = evaluate_budgets(st.session_state["bud_applied"], latest_spend, warn_pct=float(st.session_state["bud_warn_pct"]))

total_budget = float(result_df["monthly_budget"].sum())
total_spend = float(result_df["actual_spend"].sum())
overall_util = round((total_spend / total_budget * 100), 1) if total_budget > 0 else 0.0
over_count = int((result_df["utilization_pct"] > 100.0).sum())

k1, k2, k3, k4 = st.columns(4)
k1.metric("Allocated Budget", f"${total_budget:,.2f}")
k2.metric(f"Expenditure ({latest_month})", f"${total_spend:,.2f}")
k3.metric("Remaining Budget", f"${total_budget - total_spend:,.2f}", f"{overall_util}% used")
k4.metric("Exceeding Budget", str(over_count))

for _, row in result_df.iterrows():
    if row["status"] == "Budget exceeded":
        st.error(f"**{row['department']}** exceeded budget: ${row['actual_spend']:,.2f} / ${row['monthly_budget']:,.2f} ({row['utilization_pct']}%)")
    elif row["status"] == "Budget reached":
        st.warning(f"**{row['department']}** reached 100% of budget: ${row['actual_spend']:,.2f} / ${row['monthly_budget']:,.2f}")
    elif row["status"] == "Warning":
        st.warning(f"**{row['department']}** warning (>= {st.session_state['bud_warn_pct']:.0f}%): ${row['actual_spend']:,.2f} / ${row['monthly_budget']:,.2f} ({row['utilization_pct']}%)")

st.subheader("Budget vs. Actual Expenditure")
st.bar_chart(result_df.set_index("department")[["monthly_budget", "actual_spend"]])

st.subheader("Department Budget Performance")
st.dataframe(result_df, hide_index=True, width="stretch")
st.caption(f"Thresholds: 50% Normal benchmark · {st.session_state['bud_warn_pct']:.0f}% Warning · 100% Budget reached · >100% Budget exceeded.")
