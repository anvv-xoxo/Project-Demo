# Hands-on 5 — FastAPI and React dashboard evidence

All live checks used the existing SQLite database and the configured local API
port `127.0.0.1:18766`. The database was not reset.

## Results

- `GET /devices`: HTTP 200, 24 records, JSON-list response.
- `GET /devices?status=offline`: HTTP 200, 11 offline records.
- `GET /devices?limit=5&offset=5`: five records.
- `GET /devices?limit=101`: HTTP 422.
- The exact 15 sample devices were already present. Both live seed runs skipped
  all 15. An isolated fixture verified first-run insertion of 15 records,
  second-run insertion of zero, and preservation of its original record
  (16 total: 12 online, 4 offline).
- Backend tests: **48 passed**, one Starlette/httpx deprecation warning.
- `npm run build`: succeeded.
- The dashboard loads live API data and shows **24 total / 13 online / 11
  offline** devices.

## Captured outputs and screenshots

- [Pytest output](./01-pytest.txt)
- [Live seed run 1](./02-seed-run-1.txt) and [run 2](./03-seed-run-2.txt)
- [Isolated first/second seed verification](./10-isolated-first-second-seed.txt)
- [All-device API response](./05-all-devices.json), [offline filter](./04-offline-devices.json),
  [pagination](./06-pagination.json), [invalid limit body](./07-invalid-limit-response.json),
  [invalid limit status](./08-invalid-limit-status.txt), and [Cisco search](./11-search-cisco.json)
- [Swagger GET /devices response](./13-swagger-get-devices.png)
- [Swagger offline-filter response](./14-swagger-offline-filter.png)
- [Populated React dashboard](./09-dashboard-full.png)
- [Frontend production build](./12-npm-build.txt)
