from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.config import JWT_SECRET, JWT_TTL_MINUTES

router = APIRouter()
bearer = HTTPBearer(auto_error=False)
STAFF = {"counter1": "staff-pass-1", "counter2": "staff-pass-2"}   # demo only


class StaffLogin(BaseModel):
    username: str
    password: str


def verify_otp(phone: str, otp: str) -> None:
    """Students order without an account: a phone number plus a one-time code.

    The OTP service is mocked for the demo and accepts 123456.
    """
    if otp != "123456":
        raise HTTPException(status_code=401, detail="Wrong OTP")


@router.post("/staff/login")
def staff_login(body: StaffLogin):
    if STAFF.get(body.username) != body.password:
        raise HTTPException(status_code=401, detail="Wrong username or password")
    now = datetime.now(timezone.utc)
    claims = {"sub": body.username, "role": "staff", "iat": now,
              "exp": now + timedelta(minutes=JWT_TTL_MINUTES)}
    return {"access_token": jwt.encode(claims, JWT_SECRET, algorithm="HS256")}


def require_staff(creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> dict:
    """Staff endpoints need a valid, unexpired JWT; expiry ends the shift's session."""
    if creds is None:
        raise HTTPException(status_code=401, detail="Login required")
    try:
        claims = jwt.decode(creds.credentials, JWT_SECRET, algorithms=["HS256"])
    except jwt.ExpiredSignatureError as e:
        raise HTTPException(status_code=401, detail="Session expired") from e
    except jwt.PyJWTError as e:
        raise HTTPException(status_code=401, detail="Invalid token") from e
    if claims.get("role") != "staff":
        raise HTTPException(status_code=403, detail="Staff only")
    return claims
