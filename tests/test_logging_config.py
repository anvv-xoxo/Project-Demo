import json
import io
import logging
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
import structlog
from fastapi.testclient import TestClient

import app.db.database as database
import app.logging_config as logging_config
import app.main as main
from app.db.database import Base
from app.db.models import UserRow
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.security import create_access_token, hash_password

_TEST_ADMIN_HASH = hash_password("pytest-only-admin-password")


@pytest.fixture
def client(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Iterator[TestClient]:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test-client.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    test_session_factory = sessionmaker(bind=engine, autoflush=False)
    with test_session_factory() as session:
        session.add(
            UserRow(
                username="pytest-admin",
                hashed_password=_TEST_ADMIN_HASH,
                role="admin",
            )
        )
        session.commit()

    def override_get_session():
        session = test_session_factory()
        try:
            yield session
            session.commit()
        except BaseException:
            session.rollback()
            raise
        finally:
            session.close()

    monkeypatch.setattr(main, "engine", engine)
    main.app.dependency_overrides[database.get_session] = override_get_session
    try:
        headers = {
            "Authorization": f"Bearer {create_access_token('pytest-admin')}"
        }
        with TestClient(main.app, headers=headers) as test_client:
            yield test_client
    finally:
        main.app.dependency_overrides.clear()
        engine.dispose()


def _json_events(captured_stderr: str) -> list[dict[str, object]]:
    events = []
    for line in captured_stderr.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict) and "event" in event:
            events.append(event)
    return events


@pytest.fixture
def json_log_output() -> Iterator[io.StringIO]:
    logging_config.configure_logging()
    app_logger = logging.getLogger("app")
    handler = next(
        handler
        for handler in app_logger.handlers
        if getattr(handler, "_netpulse_json_handler", False)
    )
    original_stream = handler.stream
    output = io.StringIO()
    handler.setStream(output)
    try:
        yield output
    finally:
        handler.setStream(original_stream)


def test_configure_logging_is_idempotent_and_preserves_root_handlers() -> None:
    root_logger = logging.getLogger()
    app_logger = logging.getLogger("app")
    root_handlers = tuple(root_logger.handlers)

    logging_config.configure_logging()
    handler_count = sum(
        getattr(handler, "_netpulse_json_handler", False)
        for handler in app_logger.handlers
    )
    logging_config.configure_logging()

    assert tuple(root_logger.handlers) == root_handlers
    assert handler_count == 1
    assert sum(
        getattr(handler, "_netpulse_json_handler", False)
        for handler in app_logger.handlers
    ) == handler_count
    assert app_logger.level == logging.INFO
    assert app_logger.propagate is False


def test_redaction_masks_fake_token_and_preserves_safe_fields(
    client: TestClient, json_log_output: io.StringIO
) -> None:
    structlog.get_logger("app.test").info(
        "redaction_demo",
        token="DEMO-DO-NOT-USE",
        TOKEN="SECOND-FAKE-VALUE",
        device_id="RTRTEST",
    )

    events = _json_events(json_log_output.getvalue())
    event = next(item for item in events if item["event"] == "redaction_demo")
    assert event["token"] == "***"
    assert event["TOKEN"] == "***"
    assert event["device_id"] == "RTRTEST"
    assert "DEMO-DO-NOT-USE" not in json.dumps(event)
    assert "SECOND-FAKE-VALUE" not in json.dumps(event)


def test_request_id_is_generated_supplied_or_replaced_if_invalid(
    client: TestClient, json_log_output: io.StringIO
) -> None:
    generated = client.get("/health?search=must-not-be-logged")
    assert generated.status_code == 200
    generated_id = generated.headers["X-Request-ID"]
    assert len(generated_id) == 32

    supplied = client.get("/health", headers={"X-Request-ID": "lab-trace-401"})
    assert supplied.headers["X-Request-ID"] == "lab-trace-401"

    invalid = client.get(
        "/health",
        headers={"X-Request-ID": "unsafe value containing spaces"},
    )
    invalid_id = invalid.headers["X-Request-ID"]
    assert len(invalid_id) == 32
    assert invalid_id != "unsafe value containing spaces"

    captured = json_log_output.getvalue()
    events = _json_events(captured)
    completed = [item for item in events if item["event"] == "request_completed"]
    for request_id in (generated_id, "lab-trace-401", invalid_id):
        matching = [item for item in completed if item.get("request_id") == request_id]
        assert len(matching) == 1
        assert matching[0]["level"] == "info"
        assert isinstance(matching[0]["timestamp"], str)
        assert matching[0]["status_code"] == 200
        assert matching[0]["method"] == "GET"
        assert matching[0]["path"] == "/health"
        assert matching[0]["duration_ms"] >= 0
    assert "unsafe value containing spaces" not in captured
    assert "must-not-be-logged" not in captured


def test_api_statuses_and_alert_correlation(
    client: TestClient, json_log_output: io.StringIO
) -> None:
    device_id = str(uuid4())
    created = client.post(
        "/devices",
        json={
            "device_id": device_id,
            "name": "logging-test-router",
            "device_type": "router",
            "ip_address": "192.168.10.101",
            "status": "online",
        },
        headers={"X-Request-ID": "register-test-401"},
    )
    assert created.status_code == 201
    assert created.json()["device_id"] == device_id
    assert created.headers["X-Request-ID"] == "register-test-401"

    duplicate = client.post(
        "/devices",
        json={
            "device_id": device_id,
            "name": "logging-test-router",
            "device_type": "router",
            "ip_address": "192.168.10.101",
        },
    )
    assert duplicate.status_code == 409
    assert duplicate.headers.get("X-Request-ID")

    missing_id = uuid4()
    missing = client.get(f"/devices/{missing_id}")
    assert missing.status_code == 404
    assert missing.headers.get("X-Request-ID")

    invalid = client.post("/devices", json={"name": "invalid"})
    assert invalid.status_code == 422
    assert invalid.headers.get("X-Request-ID")

    offline = client.patch(
        f"/devices/{device_id}/status",
        json={"status": "offline"},
        headers={"X-Request-ID": "lab-trace-401"},
    )
    assert offline.status_code == 200
    assert offline.json()["status"] == "offline"
    assert offline.headers["X-Request-ID"] == "lab-trace-401"

    again = client.patch(
        f"/devices/{device_id}/status",
        json={"status": "offline"},
        headers={"X-Request-ID": "lab-trace-402"},
    )
    assert again.status_code == 200
    alerts = client.get("/devices/alerts")
    assert len(alerts.json()) == 1

    events = _json_events(json_log_output.getvalue())
    correlated = [
        event for event in events if event.get("request_id") == "lab-trace-401"
    ]
    correlated_names = {event["event"] for event in correlated}
    assert {
        "device_status_changed",
        "offline_alert_created",
        "request_completed",
    } <= correlated_names
    assert all(event.get("timestamp") for event in correlated)
    assert all(event.get("level") == "info" for event in correlated)

    registration_events = [
        event
        for event in events
        if event.get("request_id") == "register-test-401"
    ]
    assert {"device_registration_requested", "device_registered"} <= {
        event["event"] for event in registration_events
    }

    warnings = [event for event in events if event["event"] == "domain_error"]
    assert len(warnings) == 2
    assert all(event["level"] == "warning" for event in warnings)
    assert {
        (event["error_type"], event["device_id"]) for event in warnings
    } == {
        ("DeviceAlreadyExistsError", device_id),
        ("DeviceNotFoundError", str(missing_id)),
    }
    assert not any(event["event"] == "device_not_found" for event in events)

    completed = [event for event in events if event["event"] == "request_completed"]
    request_ids = [
        created.headers["X-Request-ID"],
        duplicate.headers["X-Request-ID"],
        missing.headers["X-Request-ID"],
        invalid.headers["X-Request-ID"],
        offline.headers["X-Request-ID"],
        again.headers["X-Request-ID"],
        alerts.headers["X-Request-ID"],
    ]
    assert all(
        sum(event["request_id"] == request_id for event in completed) == 1
        for request_id in request_ids
    )


def test_unexpected_exception_logs_stack_and_one_completion(
    client: TestClient, json_log_output: io.StringIO
) -> None:
    def fail() -> None:
        raise RuntimeError("test-only failure")

    main.app.add_api_route("/_test/unexpected", fail, methods=["GET"])
    try:
        with pytest.raises(RuntimeError, match="test-only failure"):
            client.get("/_test/unexpected", headers={"X-Request-ID": "error-test-1"})
    finally:
        main.app.router.routes = [
            route
            for route in main.app.router.routes
            if getattr(route, "endpoint", None) is not fail
        ]

    events = _json_events(json_log_output.getvalue())
    failures = [event for event in events if event["event"] == "request_failed"]
    assert len(failures) == 1
    assert failures[0]["level"] == "error"
    assert failures[0]["error_type"] == "RuntimeError"
    assert "Traceback" in failures[0]["exception"]
    assert "test-only failure" not in failures[0]["exception"]
    assert "error" not in failures[0]

    completed = [
        event
        for event in events
        if event["event"] == "request_completed"
        and event.get("request_id") == "error-test-1"
    ]
    assert len(completed) == 1
    assert completed[0]["status_code"] == 500
