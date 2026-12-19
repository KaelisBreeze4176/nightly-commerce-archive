# Archive complete commerce orders every night

The working path is short: validate one typed batch, keep orders whose checkout, fulfillment, and receipt records are complete, then upload one deterministic JSON object. Infrai supplies the presigned PUT through one API credential; the service sends archive bytes straight to object storage.

This replaces a cron entry plus an `aws` command with a small Python boundary I can test. As a solo founder, I want the archive rule in code review. I do not want it hidden in a shell pipeline.

## Run the path

Python 3.11 or newer is required.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
export INFRAI_API_KEY=your_key_here
export ARCHIVE_BUCKET=commerce-nightly-archive

# One-time environment setup: create the bucket before object operations.
create-archive-bucket

# Exercise the same application function used by the HTTP route.
run-nightly-snapshot examples/nightly-request.json
```

The example input contains `ord-1042`, with all three required records. The command uploads `commerce/2026-09-05/orders.json` and reports `ord-1042` in `archived_order_ids`.

To run it as a service:

```bash
uvicorn nightly_archive.snapshot_api:app --reload
curl --request POST http://127.0.0.1:8000/snapshots/nightly \
  --header 'Content-Type: application/json' \
  --data @examples/nightly-request.json
```

Use an external scheduler to call that route after the source system closes its daily ledger. The repository owns snapshot validation and storage. The scheduler owns timing.

## The archive decision

An order enters the object only when `checkout`, `fulfillment`, and `receipt` are present. An incomplete order is returned in `deferred_order_ids` so the next nightly source batch can include it again. That is the business choice under test, not a generic client exercise.

The one real gotcha is the reporting boundary. Pick a single timezone for `snapshot_date` and make the upstream export close on that boundary. Mixing store-local midnight with UTC produces a valid archive for the wrong business day.

Run the focused check:

```bash
pytest -q
```

The test submits one complete order and one order awaiting fulfillment and receipt. It expects only the complete order in the uploaded JSON, the other order in `deferred_order_ids`, and a content-derived idempotency key on the presign request.

## Cut over without drama

1. Create the archive bucket with `create-archive-bucket`.
2. Run the Python job beside the incumbent cron job for three nights, writing to the `commerce/` prefix.
3. Compare order counts, object dates, and a sample of receipt totals after each run.
4. Point the nightly scheduler at `run-nightly-snapshot` or the HTTP route.
5. Disable the old cron entry. Keep its configuration for one retention cycle.

Rollback is equally plain: pause the Python schedule, restore the saved cron entry, and keep the new objects for comparison. Object keys include the business date, so a replay targets the same nightly name instead of creating a second archive lineage.

## ADR 001: one object per business day

I chose a deterministic daily object over one object per order. Recovery needs a date range, and a daily document makes that unit obvious. It also keeps the migration review close to the old nightly export.

The trade-off is memory: this example assembles a batch before upload. Keep this shape while a nightly export is comfortably bounded. For larger exports, split the upstream request into deterministic date-and-part keys while preserving the completeness rule.

The client is deliberately local and uses plain REST, so there is no SDK to install. It decodes the `{ok, data, error, metadata}` envelope before classifying the response, backs off on rate responses, and supplies an idempotency key for the write grant.

## Before you deploy: Nightly Commerce Archive

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Nightly Commerce Archive.

**Account & key**

**Nightly Commerce Archive:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Nightly Commerce Archive: Storage**
- **Nightly Commerce Archive:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Nightly Commerce Archive:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
