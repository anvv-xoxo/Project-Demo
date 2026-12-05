# Hands-on 9 Evidence

This folder contains Hands-on 9 verification. The pre-authentication database backup is ignored by Git; do not submit or archive it.

## Verified in this workspace

- Backend: **63 passed**, with one existing Starlette/httpx deprecation warning. The full suite uses isolated databases for auth and seed tests.
- Frontend: `npm run build` succeeded.
- Live database after API startup: **24 devices, 11 alerts, 0 users**. Startup added the users table without replacing existing device or alert records.
- Browser: the unauthenticated login page was captured as [01-login.png](./screenshots/01-login.png), with no credentials entered.
- No demo passwords were configured in the ignored local `.env`, so no persistent users were seeded. Admin/Viewer dashboard screenshots and live seed-run counts are pending local credentials.

## Evidence files

- [Backend test output](./02-pytest.txt)
- [Frontend build output](./03-frontend-build.txt)
- [Unauthenticated login screen](./screenshots/01-login.png)

The automated suite verifies authentication and authorization responses using isolated test credentials; no live bearer tokens or passwords are included in evidence. To capture role dashboards and repeat the seed check, set `DEMO_ADMIN_PASSWORD` and `DEMO_VIEWER_PASSWORD` locally in the ignored `.env` (at least 12 characters each), run `python -m scripts.seed_users` twice, and sign in through the local frontend. The seed command skips existing accounts without changing them and never prints credentials or hashes.