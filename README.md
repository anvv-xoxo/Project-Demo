# Netpulse Device API

## Capstone folders

Use the [capstone index](capstones/README.md) to navigate Hands-on 1–9. Hands-on 1–7 and 9 share this cumulative FastAPI/React source tree; Hands-on 8 is the separate Django project.

A small FastAPI modular monolith with a SQLite-backed device repository.

Install dependencies and start the development server for Hands-on 9:

```bash
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8001
```

The API is available at `http://127.0.0.1:8001`; interactive docs are at `/docs`.

## Device dashboard

Start the API above, then run the dashboard in another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the Vite URL shown in the terminal. The development server proxies `/devices`
to `http://127.0.0.1:8001`; sign in before the dashboard reads protected inventory.
Create a production build with `npm run build` from `frontend/`.

To try the alert workflow with a new device ID, run:

First sign in at `POST /auth/login` and keep the returned access token in a
local shell variable named `NETPULSE_ACCESS_TOKEN`. Do not paste it into source
files, screenshots, or chat.

```bash
DEVICE_ID="$(python -c 'import uuid; print(uuid.uuid4())')"
curl -i -X POST http://127.0.0.1:8001/devices \
  -H "Authorization: Bearer $NETPULSE_ACCESS_TOKEN" \
  -H 'Content-Type: application/json' \
  -H 'X-Request-ID: lab-trace-register-401' \
  -d "{\"device_id\":\"$DEVICE_ID\",\"name\":\"demo-router\",\"device_type\":\"router\",\"ip_address\":\"192.168.10.254\",\"status\":\"online\"}"
curl -i -X PATCH "http://127.0.0.1:8001/devices/$DEVICE_ID/status" \
  -H "Authorization: Bearer $NETPULSE_ACCESS_TOKEN" \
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

`POST /devices` registers a device and returns `201 Created`. Its JSON body
requires `name` (1-100 characters after trimming whitespace), `device_type`
(`router`, `switch`, or `server`), and an IPv4 `ip_address`. `device_id` is
optional and generated when omitted; `status` is optional and defaults to
`online` (`online` or `offline`). Invalid fields return `422`; reusing an
existing `device_id` returns `409 Conflict` with a useful detail message.
`GET /devices` and `GET /devices/{device_id}` read devices, and
`PATCH /devices/{device_id}/status` updates status. These operations are also
available in Swagger UI at `/docs`.

The React dashboard calls `/auth`, `/devices`, and `/analytics` on its own
origin; Vite proxies those paths to `http://127.0.0.1:8001`. Direct browser
requests are restricted by the backend CORS allowlist.

## Device search and analytics

`GET /devices` returns a JSON list and accepts optional `status`, `device_type`,
`search`, `limit`, and `offset` query parameters. Results are ordered by
`device_id`; an offset without a limit uses the default page size of 20, while
requests with neither return all matching devices. Limits must be between 1
and 100.

The dashboard registers devices through `POST /devices`, searches and filters
through the same `GET /devices` endpoint, and reads grouped device and alert
metrics from `GET /analytics/devices`. Analytics include totals by type/status,
alert counts by device, repeated-alert devices, and the latest alert per device.

Seed the 15 repeatable sample devices with `python scripts/seed_devices.py`.
The script skips records matching an existing sample name or IP address and
does not overwrite learner records. Seed the explicitly marked alert examples
with `python scripts/seed_demo_alerts.py`; run
`python scripts/seed_demo_alerts.py --cleanup` to remove only those marked
examples. Back up `netpulse.db` before changing or cleaning learner data.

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

## Authentication and secure access

The public routes are `GET /health`, `POST /auth/login`, and local interactive
API documentation. `GET /auth/me` returns the signed-in user's safe profile.
Device inventory, alerts, analytics, details, and the simulated probe require a
valid bearer token. Admin users may register devices and update status; viewers
may read but receive `403 Forbidden` for writes. Missing, invalid, expired,
inactive-user, or deleted-user credentials return a generic `401` with
`WWW-Authenticate: Bearer`.

Copy `.env.example` to `.env`. In development, an absent `JWT_SECRET_KEY` is
generated with secure randomness and written to the ignored `.env` file. In
production, set `NETPULSE_ENV=production` and provide `JWT_SECRET_KEY` through
the deployment secret manager; startup fails if it is missing. Never commit
`.env` or paste secret values into chat. The access token uses HS256 and expires
after 30 minutes. Passwords are stored as Argon2 hashes and never appear in
profile responses or validation errors.

Set `DEMO_ADMIN_PASSWORD` and `DEMO_VIEWER_PASSWORD` locally in `.env`, each at
least 12 characters, then run `python -m scripts.seed_users` twice. The first
run creates missing `netpulse-admin` and `netpulse-viewer` accounts; the second
creates zero duplicates. Existing accounts are skipped without changing their
password, role, or active status. The command prints counts only, never secrets
or hashes. Tests use temporary SQLite files and test-only credentials; they do
not seed the live database.

The React app keeps its token and profile in memory only. Refreshing or signing
out clears the session and requires login again; a `401` also returns to login,
while a `403` keeps the session and reports insufficient permission. The API
rechecks the active user and current role in SQLite on each protected request,
so deactivation or deletion revokes access immediately. Hiding viewer controls
in React is only a usability measure; FastAPI enforces authorization.

Configured CORS origins default to `http://localhost:5173` and
`http://127.0.0.1:5173`; configure exact trusted origins for other deployments.
Responses include `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
and `Referrer-Policy: strict-origin-when-cross-origin`. SQLAlchemy parameterizes
database operations, and React renders API strings as escaped text. Existing
structured-log redaction remains a safety net; authentication code does not
log passwords, hashes, or tokens. Login rate limiting, MFA, password reset,
refresh tokens, and production HTTPS/deployment hardening remain out of scope.

## Hands-on 9 checks

```bash
python -m pytest -q
python -m scripts.seed_users
cd frontend && npm run build
```

The route matrix and current security review are in
[SECURITY_ASSESSMENT.md](SECURITY_ASSESSMENT.md). Hands-on 9 screenshots and
test/seed transcripts are organized in
`docs/evidence/hands-on-9-authentication-secure-coding/`.

Latest local verification: **63 backend tests passed** (one Starlette/httpx
deprecation warning) and the frontend production build succeeded. The existing
database has 24 devices and 11 alerts; no demo users were seeded because demo
passwords are not configured in `.env`. The unauthenticated login screenshot is
captured; Admin and Viewer browser screenshots require locally seeded demo users.