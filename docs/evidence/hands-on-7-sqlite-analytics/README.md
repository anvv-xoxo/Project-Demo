# Hands-on 7 — Advanced SQLite analytics evidence

The local database was backed up before the analytics-index/startup validation.
No device or alert records were reset, deleted, or overwritten.

## Results

- Tables/columns: `devices(device_id, name, device_type, ip_address, status)`
  and `alerts(id, device_id, message, timestamp)`.
- `GET /analytics/devices`: **24 devices** (13 online, 11 offline), 11 alerts,
  and one repeated-alert device. Type counts are router 13 (4 online/9 offline),
  server 5 (4/1), and switch 6 (5/1). There are 10 latest-alert rows, one per
  alert-bearing device.
- Four marked demo alerts were already present (IDs 8–11). The first and second
  live seed runs both inserted zero and skipped four. Cisco-Core-Router-01 has
  two alerts; its latest is selected by timestamp, then ID for ties.
- The baseline query plan scanned `alerts` and used temporary grouping/order
  structures. A justified `(device_id, timestamp, id)` index now supports the
  alert count grouping and left-join lookup; SQLite uses it as a covering index.
  The window-function latest-alert plan still reports a temporary sort for the
  remaining order-by component.
- `PRAGMA integrity_check` returned `ok`; `PRAGMA foreign_key_check` returned no
  rows.
- Backend tests: **48 passed**, one Starlette/httpx deprecation warning.
- `npm run build`: succeeded.

## Captured outputs and screenshots

- [Pre-change SQLite backup](./netpulse-before-analytics-validation.db) (ignored
  by Git and excluded from the source ZIP because it contains local data)
- [Alert seed run 1](./01-alert-seed-run-1.txt), [run 2](./02-alert-seed-run-2.txt),
  and [demo alert IDs and SQL results](./11-demo-alert-ids.txt)
- [Pytest output](./05-final-pytest.txt)
- [Baseline query plan](./04-query-plan-before-index.txt) and
  [post-index API/plan/integrity results](./07-live-analytics-and-plan.txt)
- [Analytics API JSON](./09-live-analytics-api.json) and
  [captured response body](./08-analytics-api-response.json)
- [React device and alert analytics dashboard](./10-dashboard-analytics.png)
- [Frontend production build](./06-npm-build.txt)

To remove only the explicitly marked demo alerts, run
`python scripts/seed_demo_alerts.py --cleanup`. Keep the backup until cleanup
and subsequent database checks have been reviewed.
