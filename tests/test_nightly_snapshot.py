import json
from datetime import date, datetime, timezone
from decimal import Decimal

from nightly_archive.nightly_snapshot import archive_nightly_orders
from nightly_archive.order_models import (
    Checkout,
    CustomerOrderUpdate,
    Fulfillment,
    NightlySnapshotRequest,
    Receipt,
)


class RecordingStorage:
    def __init__(self) -> None:
        self.presign: dict[str, object] = {}
        self.upload: tuple[str, bytes, str] | None = None

    def presign_put(self, bucket: str, key: str, **options: object) -> str:
        self.presign = {"bucket": bucket, "key": key, **options}
        return "https://uploads.example/signed"

    def upload_signed(self, url: str, content: bytes, content_type: str) -> None:
        self.upload = (url, content, content_type)


def test_snapshot_archives_only_orders_with_a_complete_record() -> None:
    moment = datetime(2026, 9, 6, 1, 30, tzinfo=timezone.utc)
    checkout = Checkout(
        checkout_id="chk-17",
        completed_at=moment,
        currency="USD",
        total=Decimal("48.00"),
    )
    complete = CustomerOrderUpdate(
        order_id="ord-complete",
        customer_id="cus-4",
        updated_at=moment,
        checkout=checkout,
        fulfillment=Fulfillment(
            fulfillment_id="ful-8",
            status="shipped",
            carrier="postal",
            tracking_number="track-81",
        ),
        receipt=Receipt(receipt_id="rcpt-9", issued_at=moment, amount=Decimal("48.00")),
    )
    waiting = CustomerOrderUpdate(
        order_id="ord-waiting",
        customer_id="cus-5",
        updated_at=moment,
        checkout=checkout,
    )
    storage = RecordingStorage()

    result = archive_nightly_orders(
        NightlySnapshotRequest(
            snapshot_date=date(2026, 9, 5),
            orders=[waiting, complete],
        ),
        storage,  # type: ignore[arg-type]
        "commerce-archive",
    )

    assert result.archived_order_ids == ["ord-complete"]
    assert result.deferred_order_ids == ["ord-waiting"]
    assert storage.upload is not None
    archive = json.loads(storage.upload[1])
    assert [order["order_id"] for order in archive["orders"]] == ["ord-complete"]
    assert str(storage.presign["idempotency_key"]).startswith("nightly-2026-09-05-")

