# Hands-on 9: Authentication and Secure Coding

Secure the existing FastAPI/SQLAlchemy/React application with Argon2 password hashes, expiring JWTs, database-backed Admin/Viewer authorization, and a memory-only frontend session.

## Implementation and evidence

- [Security assessment](../../SECURITY_ASSESSMENT.md)
- [Backend auth routes](../../app/routes/auth.py)
- [Authentication dependencies](../../app/auth.py)
- [JWT and Argon2 helpers](../../app/security.py)
- [React auth context and login page](../../frontend/src/AuthContext.tsx)
- [Hands-on 9 evidence and local database backup](../../docs/evidence/hands-on-9-authentication-secure-coding/README.md)

Hands-on 1–7 and 9 use the cumulative source at the repository root. Hands-on 8 remains an independent Django app. Set demo account passwords directly in the ignored local `.env`; do not commit them or enter them into chat.