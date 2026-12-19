import hashlib
import hmac
from datetime import UTC, datetime, timedelta

import jwt

from app.config import settings

TOKEN_LIFETIME = timedelta(hours=24)


def hash_code(email: str, code: str) -> str:
    message = f"{email}:{code}".encode()
    return hmac.new(settings.secret_key.encode(), message, hashlib.sha256).hexdigest()


def create_token(user_id: int) -> str:
    payload = {"sub": str(user_id), "exp": datetime.now(UTC) + TOKEN_LIFETIME}
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def read_token(token: str) -> int:
    payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    return int(payload["sub"])
