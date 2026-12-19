import os

from fastapi import FastAPI, HTTPException

from .infrai_storage import InfraiError, InfraiStorage
from .nightly_snapshot import archive_nightly_orders
from .order_models import NightlySnapshotRequest, NightlySnapshotResult


app = FastAPI(title="Nightly commerce archive")


@app.post("/snapshots/nightly", response_model=NightlySnapshotResult)
def create_nightly_snapshot(request: NightlySnapshotRequest) -> NightlySnapshotResult:
    bucket = os.environ.get("ARCHIVE_BUCKET", "commerce-nightly-archive")
    try:
        return archive_nightly_orders(request, InfraiStorage.from_env(), bucket)
    except InfraiError as exc:
        status = exc.status_code if 400 <= exc.status_code < 500 else 502
        raise HTTPException(
            status_code=status,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc

