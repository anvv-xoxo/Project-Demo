# Hands-on 6 — Device registration and search evidence

The existing React dashboard and FastAPI API were verified without replacing or
resetting the local database.

## Results

- Registration request fields: `name` (trimmed, 1–100 characters),
  `device_type` (`router`, `switch`, or `server`), and IPv4 `ip_address`.
  `device_id` is optional and generated as a UUID; `status` is optional and
  defaults to `online`.
- Isolated API check: `POST /devices` returned 201, the created record persisted
  through GET, and reusing its UUID returned 409 with a useful detail.
- `Chennai-Edge-Router` (`192.168.80.10`) already existed in the local database,
  so no duplicate device was added. The dashboard search returned that record.
- Backend filtering returned offline-only and router-only results; combined
  search/status/type filtering matched the online Chennai router. Clear Filters
  restored all 24 inventory rows while summary cards stayed at **24 / 13 / 11**.
- Backend tests: **48 passed**, one Starlette/httpx deprecation warning.
- `npm run build`: succeeded.

## Captured outputs and screenshots

- [Pytest output](./01-pytest.txt)
- [Isolated POST/persistence/duplicate check](./10-registration-api-check.txt)
- [Search for Chennai](./02-search-chennai.json), [offline filter](./03-filter-offline.json),
  [router filter](./04-filter-router.json), and [combined filter](./05-combined-filter.json)
- [Registration form](./06-registration-form.png) and [form submission controls](./11-registration-form-submit.png)
- [Chennai search result](./07-search-chennai.png)
- [Combined search and filters](./08-combined-search-and-filters.png)
- [Clear Filters and full inventory](./09-clear-filters-full-inventory.png)
- [Offline-only UI filter](./12-ui-offline-filter.png)
- [Frontend production build](./13-npm-build.txt)
