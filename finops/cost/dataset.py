from datetime import date, timedelta
import random

import pandas as pd

REQUIRED_TAGS = ("Department", "Project", "Environment", "Owner", "CostCenter")

DEFAULT_BUDGETS = {
    "Development": 1000.0,
    "E-commerce": 3000.0,
    "Analytics": 1500.0,
    "Customer Services": 800.0,
    "IT Operations": 700.0,
}

DEMO_BUDGETS = {
    "Development": 750.0,
    "E-commerce": 2100.0,
    "Analytics": 1050.0,
    "Customer Services": 600.0,
    "IT Operations": 500.0,
}

DEMO_ORG_BUDGET = 5000.0
DEMO_TARGET_SAVINGS_PCT = 15.0

_WORKLOADS = [
    ("Development", "DevPlatform", "Staging", "DevTeam", "CC1001", "EC2", "us-east-1", "i-dev-01", 15.5),
    ("Development", "DevPlatform", "Staging", "DevTeam", "CC1001", "S3", "us-east-1", "s3-dev-artifacts", 6.2),
    ("E-commerce", "ShopFront", "Production", "CommerceOps", "CC1002", "EC2", "us-east-1", "i-ecom-web-01", 44.0),
    ("E-commerce", "ShopFront", "Production", "CommerceOps", "CC1002", "RDS", "us-east-1", "rds-ecom-prod", 26.5),
    ("E-commerce", "ShopFront", "Production", "CommerceOps", "CC1002", "S3", "us-west-2", "s3-ecom-media", 11.5),
    ("E-commerce", "ShopFront", "Production", "CommerceOps", "CC1002", "ELB", "us-east-1", "elb-ecom-prod", 10.5),
    ("Analytics", "DataLake", "Production", "DataEng", "CC1003", "EC2", "us-west-2", "i-anl-spark-01", 21.0),
    ("Analytics", "DataLake", "Production", "DataEng", "CC1003", "S3", "us-west-2", "s3-anl-lake", 10.0),
    ("Analytics", "DataLake", "Production", "DataEng", "CC1003", "Athena", "eu-west-1", "athena-bi-queries", 7.8),
    ("Customer Services", "SupportDesk", "Production", "SupportEng", "CC1004", "Lambda", "us-east-1", "fn-ticket-router", 7.5),
    ("Customer Services", "SupportDesk", "Production", "SupportEng", "CC1004", "DynamoDB", "us-east-1", "ddb-tickets", 6.8),
    ("Customer Services", "SupportDesk", "Production", "SupportEng", "CC1004", "S3", "eu-west-1", "s3-support-logs", 3.4),
    ("IT Operations", "InfraMonitor", "Production", "ITTeam", "CC1005", "CloudWatch", "us-east-1", "cw-org-metrics", 10.8),
    ("IT Operations", "InfraMonitor", "Production", "ITTeam", "CC1005", "AWS Backup", "us-west-2", "vault-org-backups", 12.6),
]


def generate_billing_dataframe(
    start_date: date | None = None,
    end_date: date | None = None,
) -> pd.DataFrame:
    rng = random.Random(42)
    start = start_date or date(2026, 6, 1)
    end = end_date or date(2026, 11, 30)
    days = (end - start).days + 1
    rows = []

    for offset in range(days):
        day = start + timedelta(days=offset)
        month = day.strftime("%Y-%m")
        growth = 0.84 + 0.32 * (offset / max(days - 1, 1))
        weekday_factor = 1.04 if day.weekday() < 5 else 0.92

        for dept, proj, env, owner, cc, svc, region, res_id, base in _WORKLOADS:
            cost = round(base * growth * weekday_factor * rng.uniform(0.95, 1.05), 2)
            rows.append({
                "date": day.isoformat(),
                "month": month,
                "service": svc,
                "region": region,
                "department": dept,
                "project": proj,
                "environment": env,
                "owner": owner,
                "cost_center": cc,
                "resource_id": res_id,
                "cost": cost,
                "data_source": "Simulated",
            })

    return pd.DataFrame(rows)


def generate_tagged_resources() -> list[dict]:
    resources = []
    for dept, proj, env, owner, cc, svc, region, res_id, base in _WORKLOADS:
        resources.append({
            "resource_id": res_id,
            "service": svc,
            "region": region,
            "monthly_cost": round(base * 30.4 * 1.12, 2),
            "tags": {
                "Department": dept,
                "Project": proj,
                "Environment": env,
                "Owner": owner,
                "CostCenter": cc,
            },
            "data_source": "Simulated",
        })

    resources.extend([
        {
            "resource_id": "i-dev-sandbox-02",
            "service": "EC2",
            "region": "us-east-1",
            "monthly_cost": 148.50,
            "tags": {"Department": "Development", "Environment": "Dev"},
            "data_source": "Simulated",
        },
        {
            "resource_id": "s3-legacy-exports",
            "service": "S3",
            "region": "us-west-2",
            "monthly_cost": 86.20,
            "tags": {"Department": "Analytics", "Project": "DataLake"},
            "data_source": "Simulated",
        },
        {
            "resource_id": "i-orphan-test-99",
            "service": "EC2",
            "region": "eu-west-1",
            "monthly_cost": 195.00,
            "tags": {},
            "data_source": "Simulated",
        },
        {
            "resource_id": "s3-unclaimed-dumps",
            "service": "S3",
            "region": "us-east-1",
            "monthly_cost": 64.80,
            "tags": {},
            "data_source": "Simulated",
        },
    ])
    return resources
