# NetPulse Security Assessment

Assessment scope: the existing Hands-on 1–7 FastAPI, SQLAlchemy/SQLite, structured logging, and React application, extended for Hands-on 9. The initial confirmed gap was missing authentication and authorization. The pre-change SQLite database was backed up to `docs/evidence/hands-on-9-authentication-secure-coding/netpulse-before-auth.db`; device and alert records were not reset.

## Control review

| Area | Finding | Implemented control / evidence |
| --- | --- | --- |
| Authentication | Confirmed gap before Hands-on 9 | Argon2 password hashes; HS256 JWTs with required `sub`, `iat`, and `exp`; 30-minute expiration; generic `401` plus `WWW-Authenticate: Bearer`. |
| Authorization | Confirmed gap before Hands-on 9 | Database-backed active-user and current-role lookup on each protected request; Admin-only create/status update; Viewer read-only. |
| Validation | Already protected, extended | Pydantic device validation remains; login fields are bounded; custom `422` response removes submitted `input` and `ctx` values. |
| SQL queries | Already protected by current ORM usage | SQLAlchemy expressions bind query values; no dynamic SQL is introduced by authentication. Continue reviewing future raw SQL. |
| XSS | Already protected in current UI | React renders API strings as text; no unsafe HTML insertion was added. |
| Error handling | Improved | Invalid credentials/tokens share a generic `401`; insufficient role is `403`; hashes and submitted passwords are omitted from profiles/errors. |
| Secrets | Improved | Development creates a random signing secret in ignored `.env`; production mode requires an externally configured key. `.env.example` contains placeholders only. |
| Logging | Already protected and preserved | Existing structured logging/redaction remains; auth code does not log credentials, hashes, or tokens. |
| CORS | Restricted | Exact local Vite origins by default; only required methods/headers are allowed. Configure explicit origins for other deployments. |
| Browser security headers | Added | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: strict-origin-when-cross-origin`. |

## Authorization matrix

| Operation | Admin | Viewer | No/invalid token |
| --- | --- | --- | --- |
| Read devices, alerts, analytics, device details, probe | Allowed | Allowed | `401` |
| Register device / update status | Allowed | `403` | `401` |
| Health / login / local API docs | Public | Public | Public |

The probe remains simulated and read-only. React hides write controls from viewers, but the backend is the authorization boundary. The current role is read from SQLite rather than trusted from JWT claims; deactivated or deleted accounts lose access immediately.

## Limitations and follow-up

This is a local learning project, not a production identity platform. It has no login rate limiting, MFA, password reset, refresh tokens, or server-side token revocation list. A stolen access token remains usable until expiry unless its user is deactivated/deleted. Production deployment requires HTTPS, managed signing secrets, appropriate backup access controls, and an operational review of rate limiting and account lifecycle.

## Verification

Focused automated coverage lives in `tests/test_auth.py` and `tests/test_user_seed.py`. On 2026-12-05, the complete backend suite passed (**63 passed**, with one Starlette/httpx deprecation warning) and `npm run build` succeeded; outputs are in `docs/evidence/hands-on-9-authentication-secure-coding/`. The live database contains 24 devices and 11 alerts; API startup added the users table and the observed user count is 0. No demo passwords were configured, so no accounts were seeded and Admin/Viewer browser screenshots remain pending. The unauthenticated login screenshot is saved separately in the evidence folder. Browser captures must not contain passwords, tokens, hashes, or signing secrets. Live demo users are created only after the learner sets passwords in the ignored local `.env`.