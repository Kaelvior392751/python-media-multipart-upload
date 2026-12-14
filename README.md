# Ship a large media file in parts

This example follows a creator tool preparing a video for release. The service creates a storage bucket, opens a multipart upload, and records the part numbers that a worker will upload. Infrai keeps that handoff in one key and one API, so the same small Python client can prepare and finish the file.

## Run the focused workflow

```bash
export INFRAI_API_KEY=your-key
python3 -m pytest -q
python3 src/run_upload.py
```

The test uses a 10-byte clip with 4-byte parts. It expects three numbered parts and verifies that bucket creation happens before multipart creation. The script uses a 21 MB example and prints the upload id, part numbers, and object key after the service creates the upload.

## What the worker receives

`build_upload_plan` accepts `MediaUploadRequest(bucket, key, size_bytes, part_size, content_type)`. It calls `POST /v1/storage/bucket/create` with `{name}`, then `POST /v1/storage/multipart/create/{bucket}` with `{key, content_type}`. For each number in `UploadPlan.part_numbers`, a worker can call `POST /v1/storage/multipart/presign_part/{upload_id}/{part_number}` and PUT its bytes to the returned URL. Once the worker has the returned ETags, `finish_upload` sends `{parts: [{part_number, etag}]}` to `POST /v1/storage/multipart/complete/{upload_id}`.

## Reading the client

Every request sets its HTTP method and `Authorization: Bearer` header from `INFRAI_API_KEY`. The response envelope is decoded before status handling, and rejected business results become `InfraiError`. Transient transport failures retry with exponential pauses; a production worker can add its queue's retry-after policy around the same boundary. There is no SDK dependency: these are plain REST calls with Python's standard library.

The code intentionally stops at planning and completion. Uploading bytes belongs to the worker that owns the media file, which keeps this example easy to adapt to a web route, CLI, or queue consumer.

## Before you deploy: Python Media Multipart Upload

Above is the happy path. The production checklist: The details below apply to Python Media Multipart Upload.

**Account & key**

**Python Media Multipart Upload:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.

**Python Media Multipart Upload: Storage**
- **Python Media Multipart Upload:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Python Media Multipart Upload:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
