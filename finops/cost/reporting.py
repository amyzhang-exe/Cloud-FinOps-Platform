import io

from fpdf import FPDF
from fpdf.enums import XPos, YPos
import pandas as pd

from finops.cost.allocation import audit_tags
from finops.cost.budgets import evaluate_budgets
from finops.cost.dataset import DEFAULT_BUDGETS, DEMO_ORG_BUDGET, DEMO_TARGET_SAVINGS_PCT
from finops.cost.explorer import breakdown, monthly_totals
from finops.cost.storage_backup import (
    DEFAULT_BACKUP_INVENTORY,
    DEFAULT_STORAGE_INVENTORY,
    evaluate_backup_retention,
    evaluate_storage_lifecycle,
)


def collect_recommendations(
    storage_df: pd.DataFrame,
    backup_df: pd.DataFrame,
    tag_audit_df: pd.DataFrame,
    latest_monthly_spend: float,
    compute_spend: float | None = None,
) -> pd.DataFrame:
    rows = []

    try:
        from finops.optimization.engine import build_plan
        from finops.optimization.scenario import build_demo_scenario

        resources, recs = build_demo_scenario()
        plan = build_plan(resources, recs)
        excluded_ids = {"S3-01", "BACKUP-01", None}
        m7_base = sum(
            float(c.resource.monthly_cost)
            for c in plan.comparison
            if c.resource.resource_id not in excluded_ids
        )
        org_compute = compute_spend if compute_spend is not None else latest_monthly_spend * 0.65
        scale = (org_compute / m7_base) if m7_base > 0 else 1.0

        for item in plan.ranked:
            rid = item.recommendation.resource_id
            sav = float(item.savings or 0.0)
            if rid in excluded_ids or sav <= 0:
                continue
            rows.append({
                "source": "M7 Optimizer (scaled to org compute)",
                "category": item.recommendation.category,
                "resource": rid,
                "recommendation": item.recommendation.action,
                "monthly_savings": round(sav * scale, 2),
            })
    except Exception:
        rows.extend([
            {
                "source": "Compute Rightsizing",
                "category": "EC2 Rightsizing",
                "resource": "i-ecom-web-01 / i-anl-spark-01",
                "recommendation": "Downsize underutilized instances after validating peak CPU/memory",
                "monthly_savings": round(latest_monthly_spend * 0.075, 2),
            },
            {
                "source": "Commitment Pricing",
                "category": "Savings Plan / RI",
                "resource": "Production EC2 & RDS baseline",
                "recommendation": "Move steady-state compute to 1-year commitment pricing",
                "monthly_savings": round(latest_monthly_spend * 0.065, 2),
            },
            {
                "source": "Auto Scaling",
                "category": "Scaling Policy",
                "resource": "E-commerce web tier",
                "recommendation": "Replace fixed peak instances with Auto Scaling + ALB",
                "monthly_savings": round(latest_monthly_spend * 0.04, 2),
            },
        ])

    storage_savings = round(float(storage_df["monthly_savings"].sum()), 2)
    backup_savings = round(float(backup_df["monthly_savings"].sum()), 2)
    untagged_cnt = int((tag_audit_df["tag_status"] != "Compliant").sum())
    untagged_spend = round(float(tag_audit_df[tag_audit_df["tag_status"] != "Compliant"]["monthly_cost"].sum()), 2)

    rows.extend([
        {
            "source": "M13 Storage Lifecycle",
            "category": "S3 Storage Tiering",
            "resource": "Historical reports, Old logs, DB backups",
            "recommendation": "Apply S3 lifecycle rules (Standard-IA / Glacier / Deep Archive)",
            "monthly_savings": storage_savings,
        },
        {
            "source": "M13 Backup Retention",
            "category": "AWS Backup Policy",
            "resource": "Org backup vaults",
            "recommendation": "Trim excess backup retention and transition cold tier after 30 days",
            "monthly_savings": backup_savings,
        },
        {
            "source": "M11 Tag Governance",
            "category": "Cost Allocation",
            "resource": f"{untagged_cnt} non-compliant resources (${untagged_spend:,.2f}/mo)",
            "recommendation": "Enforce Department, Project, Environment, Owner, CostCenter tags",
            "monthly_savings": 0.0,
        },
    ])

    return pd.DataFrame(rows).sort_values("monthly_savings", ascending=False).reset_index(drop=True)


def build_executive_summary(
    billing_df: pd.DataFrame,
    resources: list[dict],
    budgets: dict[str, float] | None = None,
    data_source_label: str = "Simulated Billing Dataset",
) -> dict:
    m_totals = monthly_totals(billing_df)
    latest_month = str(m_totals["month"].iloc[-1])
    latest_df = billing_df[billing_df["month"] == latest_month]
    latest_spend = round(float(latest_df["cost"].sum()), 2)

    dept_spend = latest_df.groupby("department")["cost"].sum().to_dict()
    budget_df = evaluate_budgets(budgets or DEFAULT_BUDGETS, dept_spend)
    svc_df = breakdown(latest_df, "service")
    reg_df = breakdown(latest_df, "region")
    dept_df = breakdown(latest_df, "department")
    tag_df = audit_tags(resources)
    storage_df = evaluate_storage_lifecycle(DEFAULT_STORAGE_INVENTORY)
    backup_df = evaluate_backup_retention(DEFAULT_BACKUP_INVENTORY)
    compute_spend = float(latest_df[latest_df["service"].isin({"EC2", "RDS", "ELB"})]["cost"].sum())
    recs_df = collect_recommendations(storage_df, backup_df, tag_df, latest_spend, compute_spend=compute_spend)

    total_savings = round(float(recs_df["monthly_savings"].sum()), 2)
    savings_pct = round((total_savings / latest_spend * 100), 1) if latest_spend > 0 else 0.0

    return {
        "latest_month": latest_month,
        "latest_monthly_spend": latest_spend,
        "annualized_spend": round(latest_spend * 12, 2),
        "org_demo_budget": DEMO_ORG_BUDGET,
        "target_savings_pct": DEMO_TARGET_SAVINGS_PCT,
        "total_monthly_savings": total_savings,
        "savings_pct": savings_pct,
        "meets_target": savings_pct >= DEMO_TARGET_SAVINGS_PCT,
        "data_source": data_source_label,
        "monthly_totals": m_totals,
        "service_breakdown": svc_df,
        "region_breakdown": reg_df,
        "department_breakdown": dept_df,
        "budget_table": budget_df,
        "tag_audit": tag_df,
        "storage_table": storage_df,
        "backup_table": backup_df,
        "recommendations": recs_df,
    }


def export_summary_csv(summary: dict) -> bytes:
    buf = io.StringIO()
    buf.write("Section,Item,Value,Notes\n")
    buf.write(f"Overview,Latest Month,{summary['latest_month']},{summary['data_source']}\n")
    buf.write(f"Overview,Monthly Spend,${summary['latest_monthly_spend']:,.2f},\n")
    buf.write(f"Overview,Annualized Spend,${summary['annualized_spend']:,.2f},\n")
    buf.write(f"Overview,Potential Monthly Savings,${summary['total_monthly_savings']:,.2f},{summary['savings_pct']}% reduction\n")
    for _, r in summary["service_breakdown"].iterrows():
        buf.write(f"Service,{r['service']},${r['cost']:,.2f},{r['share_pct']}%\n")
    for _, r in summary["region_breakdown"].iterrows():
        buf.write(f"Region,{r['region']},${r['cost']:,.2f},{r['share_pct']}%\n")
    for _, r in summary["department_breakdown"].iterrows():
        buf.write(f"Department,{r['department']},${r['cost']:,.2f},{r['share_pct']}%\n")
    for _, r in summary["budget_table"].iterrows():
        buf.write(f"Budget,{r['department']},${r['actual_spend']:,.2f} / ${r['monthly_budget']:,.2f},{r['utilization_pct']}% ({r['status']})\n")
    for _, r in summary["recommendations"].iterrows():
        rec = str(r["recommendation"]).replace(",", ";")
        buf.write(f"Recommendation,{r['category']},${r['monthly_savings']:,.2f}/mo,{rec}\n")
    return buf.getvalue().encode("utf-8")


def _safe_text(text: str) -> str:
    return str(text).encode("latin-1", "replace").decode("latin-1")


def export_summary_pdf(summary: dict) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()

    def line(text: str, h: int = 6):
        pdf.cell(pdf.epw, h, _safe_text(text), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_font("Helvetica", "B", 16)
    line("Cloud FinOps Management Report", 10)
    pdf.set_font("Helvetica", "", 10)
    line(f"Reporting Month: {summary['latest_month']} | Data Source: {summary['data_source']}")
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 12)
    line("1. Executive Summary", 8)
    pdf.set_font("Helvetica", "", 10)
    target_txt = "TARGET MET" if summary["meets_target"] else "BELOW TARGET"
    line(f"Current Monthly Expenditure: ${summary['latest_monthly_spend']:,.2f} (Annualized: ${summary['annualized_spend']:,.2f})")
    line(f"Demo Org Budget Benchmark: ${summary['org_demo_budget']:,.2f}/mo | Reduction Goal: >= {summary['target_savings_pct']:.0f}%")
    line(f"Identified Monthly Savings: ${summary['total_monthly_savings']:,.2f}/mo ({summary['savings_pct']}% - {target_txt})")
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 12)
    line("2. Service, Regional & Departmental Breakdown", 8)
    pdf.set_font("Helvetica", "", 9)
    for _, r in summary["service_breakdown"].head(6).iterrows():
        line(f"  - Service {r['service']}: ${r['cost']:,.2f} ({r['share_pct']}%)", 5)
    pdf.ln(1)
    for _, r in summary["region_breakdown"].iterrows():
        line(f"  - Region {r['region']}: ${r['cost']:,.2f} ({r['share_pct']}%)", 5)
    pdf.ln(1)
    for _, r in summary["department_breakdown"].iterrows():
        line(f"  - Department {r['department']}: ${r['cost']:,.2f} ({r['share_pct']}%)", 5)
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 12)
    line("3. Departmental Budget Performance", 8)
    pdf.set_font("Helvetica", "", 9)
    for _, r in summary["budget_table"].iterrows():
        line(
            f"  - {r['department']}: ${r['actual_spend']:,.2f} / ${r['monthly_budget']:,.2f} "
            f"({r['utilization_pct']}%, {r['status']})",
            5,
        )
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 12)
    line("4. Optimization Recommendations", 8)
    pdf.set_font("Helvetica", "", 9)
    for _, r in summary["recommendations"].iterrows():
        pdf.multi_cell(
            pdf.epw,
            5,
            _safe_text(f"  - [{r['category']}] Save ${r['monthly_savings']:,.2f}/mo: {r['recommendation']}"),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
    pdf.ln(3)

    pdf.set_font("Helvetica", "I", 8)
    pdf.multi_cell(
        pdf.epw,
        4,
        _safe_text(
            "Assumptions & Disclaimer: Simulated billing, storage, and backup estimates use standard us-east-1 reference "
            "rates (730 hrs/mo) and exclude taxes, support plans, and unmodeled data transfer. Validate availability and SLA "
            "impacts before applying changes."
        ),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    return bytes(pdf.output())
