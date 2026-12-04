# Hands-on 2: Python Backend Fundamentals

Extend the Hands-on 1 application with a repository Protocol, collection-based device summary, centralized domain-error handling, and a deterministic asynchronous probe demo.

## Implementation

- [Repository Protocol and implementations](../../app/repositories/device_repository.py)
- [Device service](../../app/services/device_service.py)
- [Device routes](../../app/routes/devices.py)
- [Simulated probe](../../app/services/probe.py)
- [Sequential/concurrent demo](../../examples/async_probe_demo.py)
- [Service tests](../../tests/test_device_service.py)

The source remains shared with later labs. Run `python -m pytest -q` from the repository root.