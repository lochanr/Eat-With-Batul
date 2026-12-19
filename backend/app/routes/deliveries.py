from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.deps import require_role
from app.models import MealAssignment, Role, Slot, User

router = APIRouter(tags=["deliveries"])
staff = [Depends(require_role(Role.delivery, Role.owner))]
SLOT_ORDER = list(Slot)


class DeliveryUpdate(BaseModel):
    client_id: int
    day: date
    slot: Slot | None = None  # none means every meal that day
    delivered: bool = True  # false undoes a mistaken tap


@router.get("/deliveries", dependencies=staff)
def deliveries(day: date, db: Session = Depends(get_db)):
    query = (
        select(MealAssignment, User)
        .join(User, User.id == MealAssignment.client_id)
        .where(MealAssignment.day == day, User.is_active)
        .options(selectinload(MealAssignment.meal))
    )
    stops: dict[int, dict] = {}
    for assignment, client in db.execute(query):
        stop = stops.setdefault(client.id, {
            "client_id": client.id, "name": client.name, "phone": client.phone,
            "address": client.address, "meals": [], "delivered": True,
        })
        stop["meals"].append({"slot": assignment.slot, "name": assignment.meal.name, "note": assignment.note, "delivered": assignment.delivered_at is not None, })
        stop["delivered"] = stop["delivered"] and assignment.delivered_at is not None

    for stop in stops.values():
        stop["meals"].sort(key=lambda m: SLOT_ORDER.index(m["slot"]))
    return sorted(stops.values(), key=lambda s: (s["delivered"], s["name"]))

@router.post("/deliveries/status", dependencies=staff)
def set_delivered(body: DeliveryUpdate, db: Session = Depends(get_db)):
    where = [MealAssignment.client_id == body.client_id, MealAssignment.day == body.day]
    if body.slot:
        where.append(MealAssignment.slot == body.slot)
    if not db.scalar(select(func.count()).select_from(MealAssignment).where(*where)):
        raise HTTPException(404, "No meals found for this delivery")
    db.execute(
        update(MealAssignment).where(*where).values(delivered_at=func.now() if body.delivered else None)
    )
    db.commit()
    return {"delivered": body.delivered}
