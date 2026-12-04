import os
from pathlib import Path
import secrets

from dotenv import load_dotenv, set_key

load_dotenv()


def _load_or_create_signing_key() -> str:
    configured_key = os.getenv("JWT_SECRET_KEY", "").strip()
    if configured_key:
        return configured_key

    environment = os.getenv("NETPULSE_ENV", "development").lower()
    if environment in {"production", "prod"}:
        raise RuntimeError("JWT_SECRET_KEY must be configured outside development.")

    generated_key = secrets.token_urlsafe(48)
    env_file = Path(os.getenv("NETPULSE_ENV_FILE", ".env"))
    set_key(str(env_file), "JWT_SECRET_KEY", generated_key, quote_mode="never")
    try:
        env_file.chmod(0o600)
    except OSError:
        pass
    os.environ["JWT_SECRET_KEY"] = generated_key
    return generated_key


JWT_SECRET_KEY = _load_or_create_signing_key()
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]