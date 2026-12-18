import pytest

from finops.cost.allocation import allocate_costs, audit_tags
from finops.cost.budgets import budget_status, evaluate_budgets
from finops.cost.dataset import (
    DEFAULT_BUDGETS,
    DEMO_BUDGETS,
    generate_billing_dataframe,
    generate_tagged_resources,
)
from finops.cost.explorer import (
    breakdown,
    compare_periods,
    daily_totals,
    load_cost_data,
    monthly_totals,
)
from finops.cost.reporting import (
    build_executive_summary,
    export_summary_csv,
    export_summary_pdf,
)
from finops.cost.storage_backup import (
    DEFAULT_BACKUP_INVENTORY,
    DEFAULT_STORAGE_INVENTORY,
    STORAGE_SCENARIOS,
    compare_retention_periods,
    compare_storage_classes,
    evaluate_backup_retention,
    evaluate_storage_lifecycle,
    group_storage_by_access,
)


def test_cost_explorer_analytics():
    df, label, _ = load_cost_data(prefer_floci=False)
    assert "Simulated" in label
    m_df = monthly_totals(df)
    d_df = daily_totals(df)
    svc_df = breakdown(df, "service")
    reg_df = breakdown(df, "region")
    assert len(m_df) == 6
    assert len(d_df) == 183
    assert svc_df["share_pct"].sum() == pytest.approx(100.0, abs=0.5)
    assert reg_df["share_pct"].sum() == pytest.approx(100.0, abs=0.5)

    cmp = compare_periods(df, m_df["month"].iloc[0], m_df["month"].iloc[-1])
    assert cmp["total_b"] > cmp["total_a"]
    assert not cmp["by_service"].empty


def test_budget_thresholds_and_evaluation():
    assert sum(DEFAULT_BUDGETS.values()) == pytest.approx(7000.0)
    assert sum(DEMO_BUDGETS.values()) == pytest.approx(5000.0)
    assert budget_status(50.0) == "Normal"
    assert budget_status(80.0) == "Warning"
    assert budget_status(100.0) == "Budget reached"
    assert budget_status(105.0) == "Budget exceeded"

    spend = {"Development": 600.0, "E-commerce": 3200.0, "Analytics": 1300.0}
    res = evaluate_budgets(DEFAULT_BUDGETS, spend)
    statuses = dict(zip(res["department"], res["status"]))
    assert statuses["Development"] == "Normal"
    assert statuses["E-commerce"] == "Budget exceeded"
    assert statuses["Analytics"] == "Warning"


def test_tag_audit_and_allocation():
    resources = generate_tagged_resources()
    audit = audit_tags(resources)
    assert set(audit["tag_status"]) == {"Compliant", "Incomplete", "Untagged"}

    for dim in ("Department", "Project", "Environment"):
        alloc = allocate_costs(audit, dim)
        assert alloc["monthly_cost"].sum() == pytest.approx(audit["monthly_cost"].sum(), abs=0.05)


def test_storage_and_backup_optimization():
    grouped = group_storage_by_access(DEFAULT_STORAGE_INVENTORY)
    assert len(grouped) == 4

    cls_cmp = compare_storage_classes(1500)
    assert len(cls_cmp) == 5

    s_rec = evaluate_storage_lifecycle(DEFAULT_STORAGE_INVENTORY, STORAGE_SCENARIOS["Balanced Lifecycle (Recommended)"]["storage_targets"])
    s_agg = evaluate_storage_lifecycle(DEFAULT_STORAGE_INVENTORY, STORAGE_SCENARIOS["Aggressive Cold Archive"]["storage_targets"])
    s_base = evaluate_storage_lifecycle(DEFAULT_STORAGE_INVENTORY, STORAGE_SCENARIOS["Unoptimized Baseline"]["storage_targets"])
    assert s_agg["monthly_savings"].sum() > s_rec["monthly_savings"].sum() > 0
    assert s_base["monthly_savings"].sum() == 0.0

    b_df = evaluate_backup_retention(DEFAULT_BACKUP_INVENTORY, cold_after_days=30)
    assert b_df["monthly_savings"].sum() > 0
    b_base = evaluate_backup_retention(
        DEFAULT_BACKUP_INVENTORY,
        STORAGE_SCENARIOS["Unoptimized Baseline"]["backup_days"],
        cold_after_days=STORAGE_SCENARIOS["Unoptimized Baseline"]["cold_after_days"],
    )
    assert b_base["monthly_savings"].sum() == 0.0

    ret_cmp = compare_retention_periods(DEFAULT_BACKUP_INVENTORY)
    assert len(ret_cmp) == 6
    assert ret_cmp["monthly_cost"].iloc[-1] > ret_cmp["monthly_cost"].iloc[0]


def test_management_report_and_exports():
    df = generate_billing_dataframe()
    resources = generate_tagged_resources()
    summary = build_executive_summary(df, resources)
    assert summary["latest_monthly_spend"] > 0
    assert summary["total_monthly_savings"] > 0
    assert summary["meets_target"] is True
    assert not summary["department_breakdown"].empty

    csv_bytes = export_summary_csv(summary)
    assert b"Section,Item,Value,Notes" in csv_bytes
    assert b"Department," in csv_bytes

    pdf_bytes = export_summary_pdf(summary)
    assert pdf_bytes.startswith(b"%PDF")
