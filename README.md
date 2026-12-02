# Netpulse Device API

A small FastAPI modular monolith with a SQLite-backed device repository.

Install dependencies and start the development server:

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`; interactive docs are at `/docs`.

Uvicorn is the ASGI server that runs this FastAPI ASGI application. ASGI supports
async endpoints such as the simulated probe, while older WSGI interfaces are
synchronous. The probe endpoint currently performs a synchronous SQLAlchemy lookup
before its async simulated probe; that lookup can block the event loop. This is a
small-lab trade-off—production code should use a synchronous `def` route for
synchronous database work, or an async database driver/session.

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