# Netpulse Request Tracing Verification

A compact verification record for the Netpulse Device API. Every request and value below is synthetic; the PATCH demonstration used a temporary SQLite database and did not modify the repository's `netpulse.db`.

## Evidence

### 1. Existing API endpoints in `/docs`

The Swagger UI screenshot shows the existing device and health endpoints, including device listing and creation, summary, alerts, probe, device lookup, status PATCH, and health check.

![Netpulse Swagger UI endpoint list](./01-api-docs.png)

### 2. PATCH response and request ID

A synthetic device was transitioned from `online` to `offline` using `PATCH /devices/{device_id}/status`.

```http
HTTP/1.1 200 OK
X-Request-ID: lab-trace-401
Content-Type: application/json

{"device_id":"d7429235-bc9d-4404-a2c7-92ceb7ae5902","name":"evidence-router","device_type":"router","ip_address":"192.0.2.10","status":"offline"}
```

`192.0.2.10` is a documentation-only address from TEST-NET-1. The device UUID and name are synthetic.

### 3. JSON events correlated to the PATCH

These are the three structured events emitted for that one PATCH. Each has the same `request_id`.

```json
{"device_id":"d7429235-bc9d-4404-a2c7-92ceb7ae5902","status":"offline","event":"device_status_changed","request_id":"lab-trace-401","level":"info","timestamp":"2026-12-03T04:36:54.109317Z"}
{"device_id":"d7429235-bc9d-4404-a2c7-92ceb7ae5902","event":"offline_alert_created","request_id":"lab-trace-401","level":"info","timestamp":"2026-12-03T04:36:54.110648Z"}
{"method":"PATCH","path":"/{device_id}/status","status_code":200,"duration_ms":19.792866999978287,"event":"request_completed","request_id":"lab-trace-401","level":"info","timestamp":"2026-12-03T04:36:54.125623Z"}
```

### 4. One persisted offline alert, with no duplicate

The API's `GET /devices/alerts` returned one alert after the first offline transition. After a second PATCH with status still `offline`, it still returned one alert:

```text
Persisted alerts after first PATCH: 1
Repeated PATCH: HTTP 200
Persisted alerts after repeated PATCH: 1
```

The alert is stored through the normal SQLite repository/session commit path. The evidence run used an isolated temporary database. The integration test also asserts that the alerts endpoint contains exactly one item after the repeat.

### 5. Fake-token masking test

The test uses clearly fake values only. It verifies both case variants are masked and that the token values do not appear in rendered JSON:

```python
structlog.get_logger("app.test").info(
	"redaction_demo",
	token="DEMO-DO-NOT-USE",
	TOKEN="SECOND-FAKE-VALUE",
	device_id="RTRTEST",
)

assert event["token"] == "***"
assert event["TOKEN"] == "***"
assert "DEMO-DO-NOT-USE" not in json.dumps(event)
assert "SECOND-FAKE-VALUE" not in json.dumps(event)
```

See [`tests/test_logging_config.py`](../../../tests/test_logging_config.py) and [`app/logging_config.py`](../../../app/logging_config.py).

### 6. Test suite

Command: `.venv/bin/python -m pytest -q`

```text
25 passed, 1 warning in 1.72s
```

The warning is Starlette's deprecation notice about using `httpx` with `TestClient`; it does not fail the suite.

### 7. Final Git commit

This verification folder is committed as `docs: add request tracing verification evidence`. Its exact commit ID is the repository `HEAD` after this evidence package is committed; verify it with:

```bash
git log -1 --format='%h %s'
```

Only this new folder is part of the evidence commit. Pre-existing untracked submission files elsewhere in `docs/evidence/` were left untouched.

## Reproduction

Run the suite from the repository root with `.venv/bin/python -m pytest -q`. The correlation and alert-deduplication behavior is covered by `test_api_statuses_and_alert_correlation`; masking is covered by `test_redaction_masks_fake_token_and_preserves_safe_fields` in [`tests/test_logging_config.py`](../../../tests/test_logging_config.py).
