# Hands-on 1: Network Monitoring Architecture

Build the initial FastAPI modular monolith with validated device models, an in-memory repository, service-level business rules, routes, and one alert per online-to-offline transition.

## Implementation

This is the foundation of the shared application in the repository root:

- [Pydantic models](../../app/models.py)
- [Device routes](../../app/routes/devices.py)
- [Device service](../../app/services/device_service.py)
- [In-memory repository](../../app/repositories/device_repository.py)
- [Offline alert event](../../app/events.py)
- [Application entry point](../../app/main.py)

Continue with [Hands-on 2](../hands-on-02-python-backend-fundamentals/README.md); do not create a second FastAPI app.