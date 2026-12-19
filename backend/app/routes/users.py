from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import current_user, require_role
from app.models import Role, User

from sqlalchemy import select

router = APIRouter(tags=["users"])


class NewUser(BaseModel):
    email: EmailStr
    name: str
    phone: str | None = None
    address: str | None = Field(None, max_length=300)
    role: Role = Role.client

class ClientUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    phone: str | None = Field(None, max_length=20)
    address: str | None = Field(None, max_length=300)
    is_active: bool | None = None

class StaffUpdate(BaseModel):
    is_active: bool

@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "name": user.name, "role": user.role}


@router.post("/users", status_code=201, dependencies=[Depends(require_role(Role.owner))])
def create_user(body: NewUser, db: Session = Depends(get_db)):
    user = User(**body.model_dump(exclude={"email"}), email=body.email.lower())
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "Could not create user. Is the email already registered?")
    return {"id": user.id, "role": user.role}

@router.get("/clients", dependencies=[Depends(require_role(Role.owner))])
def list_clients(db: Session = Depends(get_db)):
    rows = db.scalars(
        select(User).where(User.role == Role.client, User.is_active).order_by(User.name)
    )
    return [{"id": u.id, "name": u.name, "email": u.email, "phone": u.phone, "address": u.address} for u in rows]


@router.patch("/clients/{client_id}", dependencies=[Depends(require_role(Role.owner))])
def update_client(client_id: int, body: ClientUpdate, db: Session = Depends(get_db)):
    client = db.get(User, client_id)
    if not client or client.role != Role.client:
        raise HTTPException(404, "Client not found")

    changes = body.model_dump(exclude_unset=True)
    for field in ("phone", "address"):  # an empty value clears the field
        if field in changes:
            setattr(client, field, (changes[field] or "").strip() or None)
    if changes.get("name") and changes["name"].strip():
        client.name = changes["name"].strip()
    if changes.get("is_active") is not None:
        client.is_active = changes["is_active"]  # a deactivated client is logged out on their next request
    db.commit()
    return {"id": client.id}

@router.get("/staff", dependencies=[Depends(require_role(Role.owner))])
def list_staff(db: Session = Depends(get_db)):
    rows = db.scalars(
        select(User).where(User.role.in_([Role.chef, Role.delivery])).order_by(User.name)
    )
    return [
        {"id": u.id, "name": u.name, "email": u.email, "phone": u.phone,
         "role": u.role, "is_active": u.is_active}
        for u in rows
    ]


@router.patch("/staff/{staff_id}", dependencies=[Depends(require_role(Role.owner))])
def update_staff(staff_id: int, body: StaffUpdate, db: Session = Depends(get_db)):
    staff = db.get(User, staff_id)
    if not staff or staff.role not in (Role.chef, Role.delivery):
        raise HTTPException(404, "Staff member not found")
    staff.is_active = body.is_active
    db.commit()
    return {"id": staff.id}
