# Netpulse Device API

A small FastAPI modular monolith with a SQLite-backed device repository.

Install dependencies and start the development server:

```bash
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 18766
```

The API is available at `http://127.0.0.1:18766`; interactive docs are at `/docs`.

## Device dashboard

Start the API above, then run the dashboard in another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the Vite URL shown in the terminal. The development server proxies `/devices`
to `http://127.0.0.1:18766`; the dashboard reads the API inventory at startup.
Create a production build with `npm run build` from `frontend/`.

To try the alert workflow with a new device ID, run:

```bash
DEVICE_ID="$(python -c 'import uuid; print(uuid.uuid4())')"
curl -i -X POST http://127.0.0.1:8000/devices \
  -H 'Content-Type: application/json' \
  -H 'X-Request-ID: lab-trace-register-401' \
  -d "{\"device_id\":\"$DEVICE_ID\",\"name\":\"demo-router\",\"device_type\":\"router\",\"ip_address\":\"192.168.10.254\",\"status\":\"online\"}"
curl -i -X PATCH "http://127.0.0.1:8000/devices/$DEVICE_ID/status" \
  -H 'Content-Type: application/json' \
  -H 'X-Request-ID: lab-trace-401' \
  -d '{"status":"offline"}'
```

The PATCH response includes `X-Request-ID: lab-trace-401`. Repeating the PATCH
with status `offline` does not create another alert; use `GET /devices/alerts`
to inspect persisted alerts. These requests use the application's regular
`netpulse.db` database, so they add data without resetting existing records.

Uvicorn is the ASGI server that runs this FastAPI ASGI application. ASGI supports
async endpoints such as the simulated probe, while older WSGI interfaces are
synchronous. The probe endpoint currently performs a synchronous SQLAlchemy lookup
before its async simulated probe; that lookup can block the event loop. This is a
small-lab trade-off—production code should use a synchronous `def` route for
synchronous database work, or an async database driver/session.

## Structured application logs

Application events are emitted as one JSON object per line. Each event includes
an `event`, `level`, and ISO-8601 `timestamp`; request-scoped events also include
`request_id`, and device events include `device_id`. A request may supply a
`X-Request-ID` containing 1-64 letters, numbers, underscores, or hyphens.
Invalid or missing values are replaced with a generated ID and are never logged.
The middleware returns the selected ID in the response's `X-Request-ID` header.

Example:

```json
{"device_id":"RTRTEST","status":"offline","event":"device_status_changed","request_id":"lab-trace-401","level":"info","timestamp":"2026-12-03T03:57:09.041921Z"}
{"device_id":"RTRTEST","event":"offline_alert_created","request_id":"lab-trace-401","level":"info","timestamp":"2026-12-03T03:57:09.043582Z"}
{"method":"PATCH","path":"/{device_id}/status","status_code":200,"duration_ms":49.4,"event":"request_completed","request_id":"lab-trace-401","level":"info","timestamp":"2026-12-03T03:57:09.081302Z"}
```

`request_id` correlates events from one HTTP request; `device_id` identifies the
device involved and can appear across many requests. Middleware binds the
validated request ID to all log events for that request and returns it in the
response header. A status transition, its offline alert, and request completion
therefore share the request ID, while the device ID identifies the same device
across different requests. Completion events include the HTTP method, route
template (or query-free path), status code, and elapsed time in milliseconds.

Use INFO for successful business events and request completion, WARNING for
expected conditions such as an unknown device or client error, and ERROR for
server failures. Do not log request bodies, personal data, passwords, tokens, or
other secrets. A processor masks exact top-level fields named `password`,
`token`, `api_key`, `authorization`, or `secret` (case-insensitively) as a
last-resort safety net. It does not make logging sensitive payloads safe:
developers must still avoid whole bodies, personal data, and nested sensitive
structures.

Run the test suite with `python -m pytest -q`. TestClient uses a temporary
SQLite database, leaving `netpulse.db` untouched.

The API includes device creation, listing, lookup, and status updates, plus
`GET /health`, `GET /devices/summary`, `GET /devices/alerts`, and
`GET /devices/{device_id}/probe`. The probe is simulated and does not change device
status or create alerts.

Use `POST /devices` to create a device, `GET /devices` and
`GET /devices/{device_id}` to read devices, and `PATCH /devices/{device_id}/status`
to update a device status. These operations are also available in Swagger UI at
`/docs`.

The standalone CRUD demo illustrates deletion with `session.delete()` against
its own temporary database; the API does not expose a public delete endpoint.

Devices and alerts are stored in the SQLite database at `netpulse.db`. The app
creates the ORM tables at startup and uses a function-scoped database session for
each device API request.

Run the standalone CRUD demo with `python -m examples.sqlite_crud_demo`. It uses
an isolated temporary SQLite database and removes it when finished; it does not
modify `netpulse.db`.

Run the tests and the sequential-versus-concurrent I/O demo with:

```bash
python -m pytest -q
python -m examples.async_probe_demo
```