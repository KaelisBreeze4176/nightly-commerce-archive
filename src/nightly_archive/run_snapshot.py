import argparse
import json
import os
from pathlib import Path

from .infrai_storage import InfraiStorage
from .nightly_snapshot import archive_nightly_orders
from .order_models import NightlySnapshotRequest


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload one nightly commerce snapshot")
    parser.add_argument("request", type=Path, help="Path to a snapshot request JSON file")
    args = parser.parse_args()
    payload = json.loads(args.request.read_text(encoding="utf-8"))
    request = NightlySnapshotRequest.model_validate(payload)
    bucket = os.environ.get("ARCHIVE_BUCKET", "commerce-nightly-archive")
    result = archive_nightly_orders(request, InfraiStorage.from_env(), bucket)
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()

