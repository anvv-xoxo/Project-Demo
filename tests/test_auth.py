from datetime import datetime, timezone
from collections.abc import Iterator
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

import app.db.database as database
import app.main as main
from app.config import ACCESS_TOKEN_EXPIRE_MINUTES, JWT_ALGORITHM, JWT_SECRET_KEY
from app.db.database import Base
from app.db.models import UserRow
from app.schemas import LoginRequest, TokenResponse, UserResponse
from app.security import create_access_token, hash_password

ADMIN_PASSWORD = "pytest-admin-password-only"
VIEWER_PASSWORD = "pytest-viewer-password-only"
ADMIN_HASH = hash_password(ADMIN_PASSWORD)
VIEWER_HASH = hash_password(VIEWER_PASSWORD)


@pytest.fixture
def test_session_factory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'auth-test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False)
    monkeypatch.setattr(main, "engine", engine)

    def override_get_session() -> Iterator[Session]:
        yield from _session_scope(factory)

    main.app.dependency_overrides[database.get_session] = override_get_session
    try:
        with factory() as session:
            session.add_all(
                [
                    UserRow(
                        username="test-admin",
                        hashed_password=ADMIN_HASH,
                        role="admin",
                    ),
                    UserRow(
                        username="test-viewer",
                        hashed_password=VIEWER_HASH,
                        role="viewer",
                    ),
                ]
            )
            session.commit()
        yield factory
    finally:
        main.app.dependency_overrides.clear()
        engine.dispose()


def _session_scope(factory: sessionmaker[Session]) -> Iterator[Session]:
    session = factory()
    try:
        yield session
        session.commit()
    except BaseException:
        session.rollback()
        raise
    finally:
        session.close()


@pytest.fixture
def client(test_session_factory: sessionmaker[Session]) -> Iterator[TestClient]:
    with TestClient(main.app) as test_client:
        yield test_client


def _login(client: TestClient, username: str, password: str) -> str:
    response = client.post(
        "/auth/login", json={"username": username, "password": password}
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def _authorization(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_user_schema_never_exposes_password_hash() -> None:
    user = UserRow(
        username="viewer-test",
        hashed_password="not-a-real-password-hash",
        role="viewer",
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )

    response = UserResponse.model_validate(user)

    assert response.username == "viewer-test"
    assert response.role == "viewer"
    assert "hashed_password" not in response.model_dump()
    assert "not-a-real-password-hash" not in response.model_dump_json()


def test_login_and_token_schemas_validate_safe_shapes() -> None:
    request = LoginRequest(username="  admin  ", password="test-only-password")
    token = TokenResponse(access_token="signed-test-token", expires_in=1800)

    assert request.username == "admin"
    assert token.token_type == "bearer"
    with pytest.raises(ValidationError):
        TokenResponse(access_token="token", expires_in=0)


def test_user_constraints_enforce_unique_username_and_supported_roles(
    tmp_path,
) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'users.db'}")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            session.add(
                UserRow(
                    username="unique-user",
                    hashed_password="test-hash",
                    role="admin",
                )
            )
            session.commit()
            session.add(
                UserRow(
                    username="unique-user",
                    hashed_password="another-test-hash",
                    role="viewer",
                )
            )
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()

            session.add(
                UserRow(
                    username="invalid-role",
                    hashed_password="test-hash",
                    role="owner",
                )
            )
            with pytest.raises(IntegrityError):
                session.commit()
    finally:
        engine.dispose()


def test_login_issues_expiring_token_and_profile_excludes_hash(
    client: TestClient,
) -> None:
    response = client.post(
        "/auth/login",
        json={"username": "test-admin", "password": ADMIN_PASSWORD},
    )

    assert response.status_code == 200
    token_data = response.json()
    assert token_data["token_type"] == "bearer"
    assert token_data["expires_in"] == ACCESS_TOKEN_EXPIRE_MINUTES * 60
    claims = jwt.decode(
        token_data["access_token"],
        JWT_SECRET_KEY,
        algorithms=[JWT_ALGORITHM],
        options={"require": ["sub", "iat", "exp"]},
    )
    assert claims["sub"] == "test-admin"
    assert claims["exp"] - claims["iat"] == ACCESS_TOKEN_EXPIRE_MINUTES * 60

    profile = client.get("/auth/me", headers=_authorization(token_data["access_token"]))
    assert profile.status_code == 200
    assert profile.json()["username"] == "test-admin"
    assert profile.json()["role"] == "admin"
    assert "hashed_password" not in profile.json()
    assert ADMIN_HASH not in profile.text


def test_invalid_unknown_inactive_and_malformed_passwords_are_generic_401(
    client: TestClient,
    test_session_factory: sessionmaker[Session],
) -> None:
    attempts = [
        {"username": "test-admin", "password": "wrong-password"},
        {"username": "unknown-user", "password": "wrong-password"},
    ]
    responses = [client.post("/auth/login", json=attempt) for attempt in attempts]
    assert all(response.status_code == 401 for response in responses)
    assert len({response.json()["detail"] for response in responses}) == 1
    assert all(response.headers["WWW-Authenticate"] == "Bearer" for response in responses)

    with test_session_factory() as session:
        user = session.scalar(select(UserRow).where(UserRow.username == "test-admin"))
        user.hashed_password = "malformed-hash-format"
        session.commit()
    malformed = client.post(
        "/auth/login",
        json={"username": "test-admin", "password": ADMIN_PASSWORD},
    )
    assert malformed.status_code == 401

    with test_session_factory() as session:
        user = session.scalar(select(UserRow).where(UserRow.username == "test-viewer"))
        user.is_active = False
        session.commit()
    inactive = client.post(
        "/auth/login",
        json={"username": "test-viewer", "password": VIEWER_PASSWORD},
    )
    assert inactive.status_code == 401
    assert inactive.json() == responses[0].json()


def test_protected_reads_reject_missing_expired_tampered_and_invalid_tokens(
    client: TestClient,
) -> None:
    valid_token = _login(client, "test-admin", ADMIN_PASSWORD)
    expired_token = jwt.encode(
        {"sub": "test-admin", "iat": 1, "exp": 2},
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )
    tampered_token = valid_token[:-1] + ("A" if valid_token[-1] != "A" else "B")
    for headers in (
        {},
        _authorization("not-a-jwt"),
        _authorization(expired_token),
        _authorization(tampered_token),
    ):
        response = client.get("/devices", headers=headers)
        assert response.status_code == 401
        assert response.headers["WWW-Authenticate"] == "Bearer"
        assert response.json() == {
            "detail": "Invalid or missing authentication credentials"
        }


def test_deactivated_or_deleted_account_revokes_existing_token(
    client: TestClient,
    test_session_factory: sessionmaker[Session],
) -> None:
    token = _login(client, "test-admin", ADMIN_PASSWORD)
    headers = _authorization(token)

    with test_session_factory() as session:
        user = session.scalar(select(UserRow).where(UserRow.username == "test-admin"))
        user.is_active = False
        session.commit()
    assert client.get("/devices", headers=headers).status_code == 401

    with test_session_factory() as session:
        user = session.scalar(select(UserRow).where(UserRow.username == "test-admin"))
        session.delete(user)
        session.commit()
    assert client.get("/devices", headers=headers).status_code == 401


def test_viewer_reads_and_probe_but_cannot_create_or_update(client: TestClient) -> None:
    admin_headers = _authorization(_login(client, "test-admin", ADMIN_PASSWORD))
    viewer_headers = _authorization(_login(client, "test-viewer", VIEWER_PASSWORD))
    created = client.post(
        "/devices",
        headers=admin_headers,
        json={
            "name": "auth-test-router",
            "device_type": "router",
            "ip_address": "192.168.10.90",
        },
    )
    assert created.status_code == 201
    device_id = created.json()["device_id"]

    for path in (
        "/devices",
        "/devices/summary",
        "/devices/alerts",
        "/analytics/devices",
        f"/devices/{device_id}",
        f"/devices/{device_id}/probe",
    ):
        response = client.get(path, headers=viewer_headers)
        assert response.status_code == 200, (path, response.text)

    denied_create = client.post(
        "/devices",
        headers=viewer_headers,
        json={
            "name": "viewer-must-not-create",
            "device_type": "switch",
            "ip_address": "192.168.10.91",
        },
    )
    denied_update = client.patch(
        f"/devices/{device_id}/status",
        headers=viewer_headers,
        json={"status": "offline"},
    )
    assert denied_create.status_code == 403
    assert denied_update.status_code == 403
    assert client.get(f"/devices/{device_id}", headers=admin_headers).json()["status"] == "online"


def test_admin_can_create_update_and_invalid_device_input_is_422(
    client: TestClient,
) -> None:
    admin_headers = _authorization(_login(client, "test-admin", ADMIN_PASSWORD))
    created = client.post(
        "/devices",
        headers=admin_headers,
        json={
            "name": "admin-created-router",
            "device_type": "router",
            "ip_address": "192.168.10.92",
        },
    )
    assert created.status_code == 201
    updated = client.patch(
        f"/devices/{created.json()['device_id']}/status",
        headers=admin_headers,
        json={"status": "offline"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "offline"
    invalid = client.post(
        "/devices",
        headers=admin_headers,
        json={"name": "invalid", "device_type": "router", "ip_address": "bad"},
    )
    assert invalid.status_code == 422


def test_login_validation_does_not_echo_password_input(client: TestClient) -> None:
    password_input = "sensitive-test-value-" + ("x" * 300)
    response = client.post(
        "/auth/login",
        json={"username": "test-admin", "password": password_input},
    )
    assert response.status_code == 422
    assert password_input not in response.text
    assert '"input"' not in response.text


def test_role_is_loaded_from_database_not_stale_token_claims(
    client: TestClient,
    test_session_factory: sessionmaker[Session],
) -> None:
    viewer_token = _login(client, "test-viewer", VIEWER_PASSWORD)
    with test_session_factory() as session:
        viewer = session.scalar(select(UserRow).where(UserRow.username == "test-viewer"))
        viewer.role = "admin"
        session.commit()
    created = client.post(
        "/devices",
        headers=_authorization(viewer_token),
        json={
            "name": "role-reloaded-router",
            "device_type": "router",
            "ip_address": "192.168.10.93",
        },
    )
    assert created.status_code == 201


def test_cors_is_restricted_and_security_headers_are_present(client: TestClient) -> None:
    allowed = client.options(
        "/devices",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"

    denied = client.options(
        "/devices",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert "access-control-allow-origin" not in denied.headers

    response = client.get("/health")
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"


def test_health_and_login_remain_public(client: TestClient) -> None:
    assert client.get("/health").status_code == 200
    login = client.post(
        "/auth/login",
        json={"username": "test-viewer", "password": VIEWER_PASSWORD},
    )
    assert login.status_code == 200