import pandas as pd

from finops.cost.dataset import REQUIRED_TAGS, generate_tagged_resources
from finops.cost.floci import make_client, probe_operations


def probe_tagging_api() -> list[dict]:
    tag_client = make_client("resourcegroupstaggingapi")
    ec2_client = make_client("ec2")
    s3_client = make_client("s3")
    return probe_operations([
        ("resourcegroupstaggingapi", "get_resources", lambda: tag_client.get_resources()),
        ("ec2", "describe_tags", lambda: ec2_client.describe_tags()),
        ("s3", "list_buckets", lambda: s3_client.list_buckets()),
    ])


def seed_floci_tagged_resources() -> tuple[bool, str]:
    try:
        s3 = make_client("s3")
        samples = [
            ("finops-ecom-media", {"Department": "E-commerce", "Project": "ShopFront", "Environment": "Production", "Owner": "CommerceOps", "CostCenter": "CC1002"}),
            ("finops-anl-lake", {"Department": "Analytics", "Project": "DataLake"}),
            ("finops-untagged-dump", {}),
        ]
        for bucket, tags in samples:
            s3.create_bucket(Bucket=bucket)
            if tags:
                s3.put_bucket_tagging(
                    Bucket=bucket,
                    Tagging={"TagSet": [{"Key": k, "Value": v} for k, v in tags.items()]},
                )
        return True, f"Seeded {len(samples)} sample S3 buckets in Floci."
    except Exception as exc:
        return False, f"Floci seeding failed: {str(exc).splitlines()[0][:120]}"


def load_tagged_resources(prefer_floci: bool = True) -> tuple[list[dict], str]:
    if prefer_floci:
        try:
            resp = make_client("resourcegroupstaggingapi").get_resources()
            found = []
            for item in resp.get("ResourceTagMappingList", []):
                arn = item.get("ResourceARN", "unknown")
                tags = {t["Key"]: t["Value"] for t in item.get("Tags", [])}
                parts = arn.split(":")
                svc = parts[2].upper() if len(parts) > 2 else "AWS"
                found.append({
                    "resource_id": arn.split("/")[-1].split(":")[-1],
                    "service": svc,
                    "region": parts[3] if len(parts) > 3 and parts[3] else "us-east-1",
                    "monthly_cost": 120.0,
                    "tags": tags,
                    "data_source": "Floci API (estimated cost)",
                })
            if found:
                return found, "Floci Resource Groups Tagging API"
        except Exception:
            pass
    return generate_tagged_resources(), "Simulated Resource Tag Inventory"


def audit_tags(resources: list[dict], required_tags: tuple[str, ...] = REQUIRED_TAGS) -> pd.DataFrame:
    rows = []
    for res in resources:
        tags = res.get("tags", {})
        missing = [k for k in required_tags if not tags.get(k)]
        if len(missing) == len(required_tags):
            status = "Untagged"
        elif missing:
            status = "Incomplete"
        else:
            status = "Compliant"

        row = {
            "resource_id": res["resource_id"],
            "service": res["service"],
            "region": res.get("region", "us-east-1"),
            "monthly_cost": round(float(res["monthly_cost"]), 2),
            "tag_status": status,
            "missing_tags": ", ".join(missing) if missing else "None",
            "data_source": res.get("data_source", "Simulated"),
        }
        for key in required_tags:
            row[key] = tags.get(key) or "Untagged"
        rows.append(row)
    return pd.DataFrame(rows)


def allocate_costs(audit_df: pd.DataFrame, dimension: str) -> pd.DataFrame:
    out = audit_df.groupby(dimension, as_index=False)["monthly_cost"].sum()
    out = out.sort_values("monthly_cost", ascending=False)
    total = out["monthly_cost"].sum()
    out["share_pct"] = (out["monthly_cost"] / total * 100).round(1) if total > 0 else 0.0
    return out
