import pandas as pd
import streamlit as st

from finops.cost.storage_backup import (
    DEFAULT_BACKUP_INVENTORY,
    DEFAULT_STORAGE_INVENTORY,
    STORAGE_CLASSES,
    STORAGE_SCENARIOS,
    compare_retention_periods,
    compare_storage_classes,
    evaluate_backup_retention,
    evaluate_storage_lifecycle,
    group_storage_by_access,
    probe_storage_backup_api,
)

st.set_page_config(page_title="Storage & Backup Optimization", layout="wide")
st.title("Storage Lifecycle & Backup Cost Optimization")

DEFAULT_SCENARIO = "Balanced Lifecycle (Recommended)"
CLASS_NAMES = list(STORAGE_CLASSES.keys())


def _fill_scenario(scenario: dict) -> None:
    st.session_state["sb_cold_after"] = int(scenario["cold_after_days"])
    for cat, cls in scenario["storage_targets"].items():
        st.session_state[f"sb_cls_{cat}"] = cls
    for b_name, days in scenario["backup_days"].items():
        st.session_state[f"sb_ret_{b_name}"] = int(days)


if "sb_applied" not in st.session_state:
    _fill_scenario(STORAGE_SCENARIOS[DEFAULT_SCENARIO])
    st.session_state["sb_applied"] = {
        "name": DEFAULT_SCENARIO,
        **STORAGE_SCENARIOS[DEFAULT_SCENARIO],
    }

with st.sidebar:
    chosen = st.selectbox("Storage Optimization Scenario", list(STORAGE_SCENARIOS.keys()))
    if st.button("Auto-Fill Policy Inputs", width="stretch"):
        _fill_scenario(STORAGE_SCENARIOS[chosen])
        st.session_state["sb_pending"] = chosen
        st.rerun()

st.info("Data source: **Simulated Storage & Backup Inventory** using standard `us-east-1` S3 and AWS Backup reference rates.")

with st.expander("Floci S3 & AWS Backup API Probe"):
    if st.button("Probe Floci Storage & Backup APIs"):
        st.dataframe(pd.DataFrame(probe_storage_backup_api()), hide_index=True, width="stretch")

left_ov, right_ov = st.columns(2)
with left_ov:
    st.subheader("Storage Grouped by Access Pattern & Age")
    st.dataframe(group_storage_by_access(DEFAULT_STORAGE_INVENTORY), hide_index=True, width="stretch")
with right_ov:
    st.subheader("S3 Storage Class Comparison (All 1,500 GB)")
    total_gb = sum(item["size_gb"] for item in DEFAULT_STORAGE_INVENTORY)
    st.dataframe(compare_storage_classes(total_gb), hide_index=True, width="stretch")

pending_slot = st.empty()
if st.session_state.get("sb_pending"):
    pending_slot.warning(f"Policy **{st.session_state['sb_pending']}** auto-filled below. Click **Calculate Savings** to apply.")

with st.form("storage_backup_form"):
    st.subheader("1. Object Storage Lifecycle Policy")
    cols = st.columns(len(DEFAULT_STORAGE_INVENTORY), vertical_alignment="bottom")
    draft_classes = {
        item["category"]: col.selectbox(
            f"{item['category']} ({item['size_gb']} GB · {item['access_pattern']})",
            CLASS_NAMES,
            key=f"sb_cls_{item['category']}",
        )
        for col, item in zip(cols, DEFAULT_STORAGE_INVENTORY)
    }

    st.subheader("2. Backup Retention & Cold-Tier Policy")
    cold_after = st.slider("Transition backups to Cold Storage after (days; 365 = warm only)", 7, 365, key="sb_cold_after")
    b_cols = st.columns(len(DEFAULT_BACKUP_INVENTORY), vertical_alignment="bottom")
    draft_days = {
        b["name"]: col.slider(
            f"{b['name']} (cur {b['current_retention_days']}d)",
            7,
            365,
            key=f"sb_ret_{b['name']}",
        )
        for col, b in zip(b_cols, DEFAULT_BACKUP_INVENTORY)
    }

    if st.form_submit_button("Calculate Savings", type="primary"):
        st.session_state["sb_applied"] = {
            "name": st.session_state.pop("sb_pending", None) or "Custom Policy",
            "storage_targets": draft_classes,
            "backup_days": {k: int(v) for k, v in draft_days.items()},
            "cold_after_days": int(cold_after),
        }
        pending_slot.empty()

applied = st.session_state["sb_applied"]
storage_df = evaluate_storage_lifecycle(DEFAULT_STORAGE_INVENTORY, applied["storage_targets"])
backup_df = evaluate_backup_retention(
    DEFAULT_BACKUP_INVENTORY,
    applied["backup_days"],
    cold_after_days=applied["cold_after_days"],
)

s_cur = float(storage_df["current_monthly"].sum())
s_opt = float(storage_df["optimized_monthly"].sum())
b_cur = float(backup_df["current_monthly"].sum())
b_opt = float(backup_df["optimized_monthly"].sum())
total_sav = round((s_cur - s_opt) + (b_cur - b_opt), 2)

st.subheader(f"Savings Summary — {applied['name']}")
k1, k2, k3, k4 = st.columns(4)
k1.metric("Current Total", f"${s_cur + b_cur:,.2f}/mo")
k2.metric("Optimized Total", f"${s_opt + b_opt:,.2f}/mo")
k3.metric("Monthly Savings", f"${total_sav:,.2f}/mo")
k4.metric("Annual Savings", f"${total_sav * 12:,.2f}/yr")

st.subheader("Storage Lifecycle Breakdown")
st.dataframe(storage_df, hide_index=True, width="stretch")
st.bar_chart(storage_df.set_index("category")[["current_monthly", "optimized_monthly"]])

st.subheader("Backup Retention Breakdown")
st.dataframe(backup_df, hide_index=True, width="stretch")
st.bar_chart(backup_df.set_index("backup_set")[["current_monthly", "optimized_monthly"]])

st.subheader("Backup Retention Period Comparison")
ret_cmp = compare_retention_periods(DEFAULT_BACKUP_INVENTORY, cold_after_days=applied["cold_after_days"])
st.dataframe(ret_cmp, hide_index=True, width="stretch")
