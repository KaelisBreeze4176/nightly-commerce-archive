from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class Checkout(BaseModel):
    model_config = ConfigDict(frozen=True)

    checkout_id: str
    completed_at: datetime
    currency: str = Field(min_length=3, max_length=3)
    total: Decimal = Field(ge=0)


class Fulfillment(BaseModel):
    model_config = ConfigDict(frozen=True)

    fulfillment_id: str
    status: str
    carrier: str
    tracking_number: str


class Receipt(BaseModel):
    model_config = ConfigDict(frozen=True)

    receipt_id: str
    issued_at: datetime
    amount: Decimal = Field(ge=0)


class CustomerOrderUpdate(BaseModel):
    model_config = ConfigDict(frozen=True)

    order_id: str
    customer_id: str
    updated_at: datetime
    checkout: Checkout | None = None
    fulfillment: Fulfillment | None = None
    receipt: Receipt | None = None


class NightlySnapshotRequest(BaseModel):
    snapshot_date: date
    orders: list[CustomerOrderUpdate]


class NightlySnapshotResult(BaseModel):
    object_key: str
    archived_order_ids: list[str]
    deferred_order_ids: list[str]
    bytes_uploaded: int

