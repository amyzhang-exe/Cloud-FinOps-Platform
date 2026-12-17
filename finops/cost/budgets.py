import pandas as pd

from finops.cost.dataset import DEFAULT_BUDGETS
from finops.cost.floci import ACCOUNT_ID, make_client, probe_operations


def budget_status(utilization_pct: float, warn_pct: float = 80.0) -> str:
    if utilization_pct > 100.0:
        return "Budget exceeded"
    if utilization_pct >= 100.0:
        return "Budget reached"
    if utilization_pct >= warn_pct:
        return "Warning"
    return "Normal"


def probe_budgets_api() -> list[dict]:
    client = make_client("budgets")
    return probe_operations([
        ("budgets", "describe_budgets", lambda: client.describe_budgets(AccountId=ACCOUNT_ID)),
    ])


def fetch_floci_budgets() -> tuple[dict[str, float], str]:
    try:
        resp = make_client("budgets").describe_budgets(AccountId=ACCOUNT_ID)
        found = {}
        for item in resp.get("Budgets", []):
            limit = item.get("BudgetLimit", {}).get("Amount")
            if limit is not None:
                found[item["BudgetName"]] = float(limit)
        if found:
            return found, "Floci Budgets API"
        return dict(DEFAULT_BUDGETS), "Simulated Budgets (Floci empty)"
    except Exception:
        return dict(DEFAULT_BUDGETS), "Simulated Budgets (Floci offline)"


def create_floci_budget(name: str, monthly_limit: float) -> tuple[bool, str]:
    try:
        make_client("budgets").create_budget(
            AccountId=ACCOUNT_ID,
            Budget={
                "BudgetName": name,
                "BudgetLimit": {"Amount": str(round(monthly_limit, 2)), "Unit": "USD"},
                "TimeUnit": "MONTHLY",
                "BudgetType": "COST",
            },
        )
        return True, f"Created budget '{name}' (${monthly_limit:,.2f}/mo) in Floci."
    except Exception as exc:
        return False, f"Floci create_budget failed ({str(exc).splitlines()[0][:100]}); saved locally."


def evaluate_budgets(
    budgets: dict[str, float],
    spend_by_dept: dict[str, float],
    warn_pct: float = 80.0,
) -> pd.DataFrame:
    rows = []
    for dept, limit in budgets.items():
        spend = round(float(spend_by_dept.get(dept, 0.0)), 2)
        remaining = round(limit - spend, 2)
        util = round((spend / limit * 100), 1) if limit > 0 else 0.0
        rows.append({
            "department": dept,
            "monthly_budget": round(float(limit), 2),
            "actual_spend": spend,
            "remaining": remaining,
            "utilization_pct": util,
            "status": budget_status(util, warn_pct=warn_pct),
        })
    return pd.DataFrame(rows).sort_values("utilization_pct", ascending=False)
