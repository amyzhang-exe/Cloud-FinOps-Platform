import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from finops.pricing.client import (
    DEFAULT_FLOCI_ENDPOINT,
    DEFAULT_REGION,
    LOCAL_ACCESS_KEY,
    LOCAL_SECRET_KEY,
)

ACCOUNT_ID = "000000000000"


def make_client(service: str, region: str = DEFAULT_REGION, endpoint: str = DEFAULT_FLOCI_ENDPOINT):
    cfg = Config(connect_timeout=2, read_timeout=4, retries={"max_attempts": 1})
    return boto3.client(
        service,
        region_name=region,
        endpoint_url=endpoint,
        aws_access_key_id=LOCAL_ACCESS_KEY,
        aws_secret_access_key=LOCAL_SECRET_KEY,
        config=cfg,
    )


def probe_operations(checks: list[tuple[str, str, callable]]) -> list[dict]:
    results = []
    for service, operation, fn in checks:
        try:
            resp = fn()
            keys = [k for k in resp.keys() if k != "ResponseMetadata"] if isinstance(resp, dict) else []
            results.append({
                "service": service,
                "operation": operation,
                "supported": True,
                "detail": ", ".join(keys[:5]) or "OK",
            })
        except (ClientError, BotoCoreError, Exception) as exc:
            results.append({
                "service": service,
                "operation": operation,
                "supported": False,
                "detail": str(exc).splitlines()[0][:140],
            })
    return results
