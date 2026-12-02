# Netpulse Device API

A small FastAPI modular monolith with a SQLite-backed device repository.

Install dependencies and start the development server:

```bash
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`; interactive docs are at `/docs`.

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
{"event":"device_status_changed","level":"info","timestamp":"2026-12-02T10:25:02.506472Z","request_id":"lab-trace-401","device_id":"RTRTEST","status":"offline"}
```

`request_id` correlates events from one HTTP request; `device_id` identifies the
device involved and can appear across many requests. For example, a status
transition and its offline alert share a request ID while using the same device
ID.

Use INFO for successful business events and request completion, WARNING for
expected conditions such as an unknown device or client error, and ERROR for
server failures. Do not log request bodies, personal data, passwords, tokens, or
other secrets. A processor masks exact top-level fields named `password`,
`token`, `api_key`, `authorization`, or `secret` (case-insensitively) as a
last-resort safety net. It does not make logging sensitive payloads safe:
developers must still avoid whole bodies, personal data, and nested sensitive
structures.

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