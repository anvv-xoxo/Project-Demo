# NetPulse verification evidence

This evidence records the current local NetPulse application state. No `.env`
file, credentials, or secrets are included. Verification did not reset or delete
SQLite data.

## 1. Pytest

Command: `./.venv/bin/python -m pytest -q`

Result: **30 passed**, with one existing Starlette `httpx` deprecation warning.

See [pytest output](./01-pytest.txt).

## 2. Idempotent seed runs

Command: `./.venv/bin/python scripts/seed_devices.py`, run twice against the
current application database.

Both runs reported `Inserted 0 demo devices; skipped 15 existing records.`
The demo records were already present in the database, so both executions made
no inserts and created no duplicates. These live runs left the SQLite database
unchanged.

See [current database outputs](./02-seed-runs.txt).

To also verify the initial-insert case without modifying application data, the
same seed script was run twice in an isolated temporary SQLite database with
one synthetic online original record. The first run inserted 15 demo devices;
the second inserted none. The original record remained, for totals of **16
devices (12 online, 4 offline)**.

See [isolated first/second run and totals](./02-seed-fresh-fixture.txt).

## 3. Swagger GET and filter

The Swagger UI used the FastAPI OpenAPI schema and the working Vite proxy to
execute the documented endpoints:

- `GET /devices` returned HTTP 200 with **23 records**.
- `GET /devices?status=offline` returned HTTP 200 with **11 offline records**.

![Swagger GET /devices response](./03-swagger-get-devices.png)

![Swagger offline filter response](./03-swagger-offline-filter.png)

The raw endpoint response captures are also available as
[GET /devices](./03-get-devices.png) and
[GET /devices?status=offline](./03-filter-offline.png).

## 4. React dashboard

The dashboard fetched the API records through Vite and displayed **23 total**,
**12 online**, and **11 offline** devices, along with the populated inventory
table.

![Populated NetPulse React dashboard](./04-react-dashboard.png)

## 5. Production build

Command: `cd frontend && npm run build`

Result: TypeScript check and Vite production build succeeded.

See [build output](./05-npm-build.txt).

## Runtime note

Port 8000 is occupied by a different local application. For this verification,
NetPulse FastAPI ran on `127.0.0.1:18766`, and the Vite proxy targeted that
service. The browser dashboard ran at `http://127.0.0.1:5173`.

Interactive React search, filters, and pagination remain out of scope for this
incremental delivery.
