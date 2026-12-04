# Hands-on 3: Database Integration and Python Runtime

Replace the in-memory storage implementation with SQLAlchemy and SQLite while keeping the repository contract and service rules. The isolated CRUD example demonstrates deletion without exposing a public DELETE route.

## Implementation and evidence

- [Database connection and session](../../app/db/database.py)
- [SQLAlchemy models](../../app/db/models.py)
- [In-memory and SQLAlchemy repositories](../../app/repositories/device_repository.py)
- [Temporary-database CRUD demo](../../examples/sqlite_crud_demo.py)
- [Database tests](../../tests/test_database.py)
- [Screenshots](../../docs/evidence/screenshots/)
- [Hands-on 3 submission PDF](../../docs/evidence/Netpulse-Hands-on-3-submission.pdf)

The production SQLite file stays at the repository root and is excluded from Git.