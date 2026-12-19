import hmac
import logging
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models import LoginCode, User
from app.security import create_token, hash_code

router = APIRouter(prefix="/auth", tags=["auth"])
log = logging.getLogger("uvicorn.error")

CODE_LIFETIME = timedelta(minutes=5)
RESEND_WAIT = timedelta(seconds=60)
MAX_ATTEMPTS = 5


class CodeRequest(BaseModel):
    email: EmailStr


class CodeCheck(CodeRequest):
    code: str


def find_active_user(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email, User.is_active))


@router.post("/request-code")
def request_code(body: CodeRequest, db: Session = Depends(get_db)):
    if not settings.otp_dev_mode:
        raise HTTPException(503, "Email sending is not set up yet")

    email = body.email.lower()
    now = datetime.now(UTC)
    previous = db.get(LoginCode, email)
    too_soon = previous and now - previous.sent_at < RESEND_WAIT

    if find_active_user(db, email) and not too_soon:
        code = f"{secrets.randbelow(1_000_000):06d}"
        db.merge(LoginCode(email=email, code_hash=hash_code(email, code), sent_at=now, attempts=0))
        db.commit()
        log.warning("DEV OTP for %s: %s", email, code)

    # Same reply either way, so nobody can probe which emails are registered
    return {"message": "If this email is registered, a code has been sent"}


@router.post("/verify-code")
def verify_code(body: CodeCheck, db: Session = Depends(get_db)):
    email = body.email.lower()
    invalid = HTTPException(401, "Invalid or expired code")

    # Row lock: parallel guesses cannot slip past the attempt limit
    row = db.get(LoginCode, email, with_for_update=True)
    if not row or datetime.now(UTC) - row.sent_at > CODE_LIFETIME or row.attempts >= MAX_ATTEMPTS:
        raise invalid

    row.attempts += 1
    if not hmac.compare_digest(row.code_hash, hash_code(email, body.code)):
        db.commit()
        raise invalid

    user = find_active_user(db, email)
    if not user:
        raise invalid

    db.delete(row)  # a code works only once
    db.commit()
    return {"token": create_token(user.id), "role": user.role}
