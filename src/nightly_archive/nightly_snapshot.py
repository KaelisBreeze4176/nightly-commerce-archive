import hashlib
import json
from typing import Any

from .infrai_storage import InfraiStorage
from .order_models import NightlySnapshotRequest, NightlySnapshotResult


CONTENT_TYPE = "application/json"


def build_archive(request: NightlySnapshotRequest) -> tuple[bytes, list[str], list[str]]:
    archived = []
    deferred = []
    records: list[dict[str, Any]] = []

    for order in sorted(request.orders, key=lambda item: item.order_id):
        if order.checkout and order.fulfillment and order.receipt:
            archived.append(order.order_id)
            records.append(order.model_dump(mode="json"))
        else:
            deferred.append(order.order_id)

    document = {
        "snapshot_date": request.snapshot_date.isoformat(),
        "orders": records,
    }
    content = json.dumps(
        document,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return content, archived, deferred


def archive_nightly_orders(
    request: NightlySnapshotRequest,
    storage: InfraiStorage,
    bucket: str,
) -> NightlySnapshotResult:
    content, archived, deferred = build_archive(request)
    object_key = f"commerce/{request.snapshot_date.isoformat()}/orders.json"
    digest = hashlib.sha256(content).hexdigest()
    upload_url = storage.presign_put(
        bucket,
        object_key,
        content_type=CONTENT_TYPE,
        max_bytes=len(content),
        idempotency_key=f"nightly-{request.snapshot_date.isoformat()}-{digest}",
    )
    storage.upload_signed(upload_url, content, CONTENT_TYPE)
    return NightlySnapshotResult(
        object_key=object_key,
        archived_order_ids=archived,
        deferred_order_ids=deferred,
        bytes_uploaded=len(content),
    )

