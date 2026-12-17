import pandas as pd

from finops.cost.floci import make_client, probe_operations

STORAGE_CLASSES = {
    "S3 Standard": {"rate_gb": 0.023, "retrieval_gb": 0.0, "min_days": 0, "note": "Frequent access"},
    "S3 Standard-IA": {"rate_gb": 0.0125, "retrieval_gb": 0.01, "min_days": 30, "note": "Infrequent access, 30-day min"},
    "S3 Glacier Instant": {"rate_gb": 0.004, "retrieval_gb": 0.03, "min_days": 90, "note": "Millisecond archive, 90-day min"},
    "S3 Glacier Flexible": {"rate_gb": 0.0036, "retrieval_gb": 0.01, "min_days": 90, "note": "Minutes-hours restore, 90-day min"},
    "S3 Deep Archive": {"rate_gb": 0.00099, "retrieval_gb": 0.02, "min_days": 180, "note": "12-hour restore, 180-day min"},
}

DEFAULT_STORAGE_INVENTORY = [
    {"category": "Application files", "size_gb": 200, "age_days": 15, "access_pattern": "Frequent", "current_class": "S3 Standard", "recommended_class": "S3 Standard", "monthly_retrieval_gb": 0},
    {"category": "Current reports", "size_gb": 100, "age_days": 20, "access_pattern": "Frequent", "current_class": "S3 Standard", "recommended_class": "S3 Standard", "monthly_retrieval_gb": 0},
    {"category": "Historical reports", "size_gb": 500, "age_days": 120, "access_pattern": "Infrequent", "current_class": "S3 Standard", "recommended_class": "S3 Standard-IA", "monthly_retrieval_gb": 20},
    {"category": "Old logs", "size_gb": 300, "age_days": 240, "access_pattern": "Rare", "current_class": "S3 Standard", "recommended_class": "S3 Deep Archive", "monthly_retrieval_gb": 5},
    {"category": "Database backups", "size_gb": 400, "age_days": 95, "access_pattern": "Periodic", "current_class": "S3 Standard", "recommended_class": "S3 Glacier Flexible", "monthly_retrieval_gb": 10},
]

DEFAULT_BACKUP_INVENTORY = [
    {"name": "E-commerce RDS Snapshots", "daily_gb": 12.0, "current_retention_days": 90, "recommended_retention_days": 35, "warm_rate": 0.05, "cold_rate": 0.01},
    {"name": "Analytics Warehouse Backups", "daily_gb": 8.0, "current_retention_days": 180, "recommended_retention_days": 60, "warm_rate": 0.05, "cold_rate": 0.01},
    {"name": "Dev/Staging Volume Backups", "daily_gb": 5.0, "current_retention_days": 60, "recommended_retention_days": 14, "warm_rate": 0.05, "cold_rate": 0.01},
    {"name": "IT Audit & Config Backups", "daily_gb": 3.0, "current_retention_days": 365, "recommended_retention_days": 180, "warm_rate": 0.05, "cold_rate": 0.01},
]

STORAGE_SCENARIOS = {
    "Balanced Lifecycle (Recommended)": {
        "storage_targets": {
            "Application files": "S3 Standard",
            "Current reports": "S3 Standard",
            "Historical reports": "S3 Standard-IA",
            "Old logs": "S3 Deep Archive",
            "Database backups": "S3 Glacier Flexible",
        },
        "backup_days": {
            "E-commerce RDS Snapshots": 35,
            "Analytics Warehouse Backups": 60,
            "Dev/Staging Volume Backups": 14,
            "IT Audit & Config Backups": 180,
        },
        "cold_after_days": 30,
    },
    "Aggressive Cold Archive": {
        "storage_targets": {
            "Application files": "S3 Standard",
            "Current reports": "S3 Standard-IA",
            "Historical reports": "S3 Glacier Instant",
            "Old logs": "S3 Deep Archive",
            "Database backups": "S3 Deep Archive",
        },
        "backup_days": {
            "E-commerce RDS Snapshots": 21,
            "Analytics Warehouse Backups": 30,
            "Dev/Staging Volume Backups": 7,
            "IT Audit & Config Backups": 90,
        },
        "cold_after_days": 14,
    },
    "Unoptimized Baseline": {
        "storage_targets": {
            "Application files": "S3 Standard",
            "Current reports": "S3 Standard",
            "Historical reports": "S3 Standard",
            "Old logs": "S3 Standard",
            "Database backups": "S3 Standard",
        },
        "backup_days": {
            "E-commerce RDS Snapshots": 90,
            "Analytics Warehouse Backups": 180,
            "Dev/Staging Volume Backups": 60,
            "IT Audit & Config Backups": 365,
        },
        "cold_after_days": 365,
    },
}


def probe_storage_backup_api() -> list[dict]:
    s3 = make_client("s3")
    backup = make_client("backup")
    return probe_operations([
        ("s3", "list_buckets", lambda: s3.list_buckets()),
        ("backup", "list_backup_vaults", lambda: backup.list_backup_vaults()),
    ])


def group_storage_by_access(items: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(items)
    df["monthly_cost"] = df.apply(lambda r: r["size_gb"] * STORAGE_CLASSES[r["current_class"]]["rate_gb"], axis=1)
    out = df.groupby("access_pattern", as_index=False).agg(
        total_gb=("size_gb", "sum"),
        avg_age_days=("age_days", "mean"),
        monthly_cost=("monthly_cost", "sum"),
    )
    out["avg_age_days"] = out["avg_age_days"].round(0).astype(int)
    out["monthly_cost"] = out["monthly_cost"].round(2)
    return out.sort_values("total_gb", ascending=False)


def compare_storage_classes(total_gb: float) -> pd.DataFrame:
    rows = []
    for cls, meta in STORAGE_CLASSES.items():
        monthly = round(total_gb * meta["rate_gb"], 2)
        rows.append({
            "storage_class": cls,
            "rate_per_gb": meta["rate_gb"],
            "retrieval_per_gb": meta["retrieval_gb"],
            "min_days": meta["min_days"],
            "monthly_cost_all_gb": monthly,
            "annual_cost_all_gb": round(monthly * 12, 2),
            "note": meta["note"],
        })
    return pd.DataFrame(rows)


def evaluate_storage_lifecycle(items: list[dict], target_classes: dict[str, str] | None = None) -> pd.DataFrame:
    rows = []
    for item in items:
        cat = item["category"]
        size = float(item["size_gb"])
        cur_cls = item["current_class"]
        tgt_cls = (target_classes or {}).get(cat, item["recommended_class"])
        retrieval = float(item.get("monthly_retrieval_gb", 0.0))

        cur_cost = size * STORAGE_CLASSES[cur_cls]["rate_gb"]
        tgt_meta = STORAGE_CLASSES[tgt_cls]
        opt_cost = size * tgt_meta["rate_gb"] + (retrieval * tgt_meta["retrieval_gb"] if tgt_cls != cur_cls else 0.0)
        savings = max(0.0, cur_cost - opt_cost)

        rows.append({
            "category": cat,
            "size_gb": size,
            "age_days": item["age_days"],
            "access_pattern": item["access_pattern"],
            "current_class": cur_cls,
            "target_class": tgt_cls,
            "current_monthly": round(cur_cost, 2),
            "optimized_monthly": round(opt_cost, 2),
            "monthly_savings": round(savings, 2),
            "annual_savings": round(savings * 12, 2),
            "caveat": tgt_meta["note"],
        })
    return pd.DataFrame(rows)


def evaluate_backup_retention(
    backups: list[dict],
    target_days_map: dict[str, int] | None = None,
    cold_after_days: int = 30,
) -> pd.DataFrame:
    rows = []
    for b in backups:
        name = b["name"]
        daily = float(b["daily_gb"])
        cur_days = int(b["current_retention_days"])
        tgt_days = int((target_days_map or {}).get(name, b["recommended_retention_days"]))

        cur_gb = daily * cur_days
        cur_cost = cur_gb * float(b["warm_rate"])

        warm_days = min(tgt_days, cold_after_days)
        cold_days = max(0, tgt_days - cold_after_days)
        opt_gb = daily * tgt_days
        opt_cost = daily * warm_days * float(b["warm_rate"]) + daily * cold_days * float(b["cold_rate"])
        savings = max(0.0, cur_cost - opt_cost)

        rows.append({
            "backup_set": name,
            "daily_gb": daily,
            "current_days": cur_days,
            "target_days": tgt_days,
            "current_gb": round(cur_gb, 1),
            "optimized_gb": round(opt_gb, 1),
            "current_monthly": round(cur_cost, 2),
            "optimized_monthly": round(opt_cost, 2),
            "monthly_savings": round(savings, 2),
            "annual_savings": round(savings * 12, 2),
        })
    return pd.DataFrame(rows)


def compare_retention_periods(backups: list[dict], periods: tuple[int, ...] = (14, 30, 60, 90, 180, 365), cold_after_days: int = 30) -> pd.DataFrame:
    total_daily = sum(float(b["daily_gb"]) for b in backups)
    warm_rate = float(backups[0]["warm_rate"])
    cold_rate = float(backups[0]["cold_rate"])
    rows = []
    for days in periods:
        warm_d = min(days, cold_after_days)
        cold_d = max(0, days - cold_after_days)
        total_gb = round(total_daily * days, 1)
        monthly = round(total_daily * warm_d * warm_rate + total_daily * cold_d * cold_rate, 2)
        rows.append({
            "retention_days": days,
            "stored_gb": total_gb,
            "monthly_cost": monthly,
            "annual_cost": round(monthly * 12, 2),
        })
    return pd.DataFrame(rows)
