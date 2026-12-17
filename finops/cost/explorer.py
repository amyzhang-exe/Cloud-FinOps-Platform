from datetime import date, timedelta

import pandas as pd

from finops.cost.dataset import generate_billing_dataframe
from finops.cost.floci import make_client, probe_operations


def probe_ce_api() -> list[dict]:
    end = date.today().isoformat()
    start = (date.today() - timedelta(days=30)).isoformat()
    client = make_client("ce")
    return probe_operations([
        (
            "ce",
            "get_cost_and_usage",
            lambda: client.get_cost_and_usage(
                TimePeriod={"Start": start, "End": end},
                Granularity="MONTHLY",
                Metrics=["UnblendedCost"],
                GroupBy=[{"Type": "DIMENSION", "Key": "SERVICE"}],
            ),
        ),
        (
            "ce",
            "get_dimension_values (SERVICE)",
            lambda: client.get_dimension_values(
                TimePeriod={"Start": start, "End": end},
                Dimension="SERVICE",
            ),
        ),
        (
            "ce",
            "get_tags",
            lambda: client.get_tags(TimePeriod={"Start": start, "End": end}),
        ),
    ])


def load_cost_data(prefer_floci: bool = True) -> tuple[pd.DataFrame, str, str]:
    if prefer_floci:
        end = date.today().isoformat()
        start = (date.today() - timedelta(days=180)).isoformat()
        try:
            resp = make_client("ce").get_cost_and_usage(
                TimePeriod={"Start": start, "End": end},
                Granularity="DAILY",
                Metrics=["UnblendedCost"],
                GroupBy=[{"Type": "DIMENSION", "Key": "SERVICE"}],
            )
            rows = []
            for bucket in resp.get("ResultsByTime", []):
                day = bucket["TimePeriod"]["Start"]
                for grp in bucket.get("Groups", []):
                    amt = float(grp["Metrics"]["UnblendedCost"]["Amount"])
                    if amt > 0:
                        rows.append({
                            "date": day,
                            "month": day[:7],
                            "service": grp["Keys"][0],
                            "region": "us-east-1",
                            "department": "Unassigned",
                            "project": "FlociLocal",
                            "environment": "Local",
                            "owner": "Unknown",
                            "cost_center": "N/A",
                            "resource_id": grp["Keys"][0],
                            "cost": round(amt, 4),
                            "data_source": "Floci API",
                        })
            if rows:
                return pd.DataFrame(rows), "Floci Cost Explorer API", f"Loaded {len(rows)} records from Floci."
            detail = "Floci CE returned zero billing records; using simulated dataset."
        except Exception as exc:
            detail = f"Floci CE unavailable ({str(exc).splitlines()[0][:80]}); using simulated dataset."
    else:
        detail = "Simulated billing dataset selected."

    return generate_billing_dataframe(), "Simulated Billing Dataset", detail


def monthly_totals(df: pd.DataFrame) -> pd.DataFrame:
    return df.groupby("month", as_index=False)["cost"].sum().sort_values("month")


def daily_totals(df: pd.DataFrame) -> pd.DataFrame:
    return df.groupby("date", as_index=False)["cost"].sum().sort_values("date")


def breakdown(df: pd.DataFrame, column: str) -> pd.DataFrame:
    out = df.groupby(column, as_index=False)["cost"].sum().sort_values("cost", ascending=False)
    total = out["cost"].sum()
    out["share_pct"] = (out["cost"] / total * 100).round(1) if total > 0 else 0.0
    return out


def compare_periods(df: pd.DataFrame, period_a: str, period_b: str) -> dict:
    df_a = df[df["month"] == period_a]
    df_b = df[df["month"] == period_b]
    total_a = float(df_a["cost"].sum())
    total_b = float(df_b["cost"].sum())
    delta = total_b - total_a
    pct = (delta / total_a * 100) if total_a > 0 else 0.0

    svc_a = df_a.groupby("service")["cost"].sum()
    svc_b = df_b.groupby("service")["cost"].sum()
    by_service = pd.DataFrame({period_a: svc_a, period_b: svc_b}).fillna(0.0)
    by_service["delta"] = (by_service[period_b] - by_service[period_a]).round(2)
    by_service["delta_pct"] = by_service.apply(
        lambda r: round((r["delta"] / r[period_a] * 100), 1) if r[period_a] > 0 else 0.0,
        axis=1,
    )
    return {
        "period_a": period_a,
        "period_b": period_b,
        "total_a": round(total_a, 2),
        "total_b": round(total_b, 2),
        "delta": round(delta, 2),
        "delta_pct": round(pct, 1),
        "by_service": by_service.sort_values("delta", ascending=False).reset_index(),
    }
