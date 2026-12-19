from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import require_role
from app.models import Meal, MealAssignment, Role, Slot, User

router = APIRouter(tags=["meals"])
owner_only = [Depends(require_role(Role.owner))]


class NewMeal(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    calories: int = Field(ge=0)
    protein_g: int = Field(ge=0)
    carbs_g: int = Field(ge=0)
    fat_g: int = Field(ge=0)


class NewAssignment(BaseModel):
    client_id: int
    meal_id: int
    day: date
    slot: Slot
    note: str = Field("", max_length=200)


@router.post("/meals", status_code=201, dependencies=owner_only)
def create_meal(body: NewMeal, db: Session = Depends(get_db)):
    meal = Meal(**body.model_dump())
    db.add(meal)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "A meal with this name already exists")
    return {"id": meal.id}


@router.put("/assignments", dependencies=owner_only)
def assign_meal(body: NewAssignment, db: Session = Depends(get_db)):
    client = db.get(User, body.client_id)
    if not client or client.role != Role.client or not client.is_active:
        raise HTTPException(404, "Client not found")
    if not db.get(Meal, body.meal_id):
        raise HTTPException(404, "Meal not found")

    row = db.scalar(
        select(MealAssignment).filter_by(client_id=body.client_id, day=body.day, slot=body.slot)
    ) or MealAssignment(client_id=body.client_id, day=body.day, slot=body.slot)
    row.meal_id, row.note = body.meal_id, body.note.strip()
    db.add(row)
    db.commit()
    return {"id": row.id}


@router.get("/my-meals")
def my_meals(
    day: date,
    user: User = Depends(require_role(Role.client)),
    db: Session = Depends(get_db),
):
    rows = db.scalars(select(MealAssignment).filter_by(client_id=user.id, day=day))
    return [
        {
            "id": r.id, "slot": r.slot, "note": r.note, "name": r.meal.name,
            "calories": r.meal.calories, "protein_g": r.meal.protein_g,
            "carbs_g": r.meal.carbs_g, "fat_g": r.meal.fat_g,
            "delivered": r.delivered_at is not None,
        }
        for r in rows
    ]


@router.get("/cook-list", dependencies=[Depends(require_role(Role.chef, Role.owner))])
def cook_list(day: date, db: Session = Depends(get_db)):
    query = (
        select(MealAssignment.slot, Meal.name, MealAssignment.note, func.count().label("quantity"))
        .select_from(MealAssignment)
        .join(Meal)
        .join(User, User.id == MealAssignment.client_id)
        .where(MealAssignment.day == day, User.is_active)
        .group_by(MealAssignment.slot, Meal.name, MealAssignment.note)
    )
    return [row._asdict() for row in db.execute(query)]

def active_client(db: Session, client_id: int) -> User:
    client = db.get(User, client_id)
    if not client or client.role != Role.client or not client.is_active:
        raise HTTPException(404, "Client not found")
    return client


class CopyWeek(BaseModel):
    client_id: int
    from_start: date
    to_start: date


@router.get("/meals", dependencies=owner_only)
def list_meals(db: Session = Depends(get_db)):
    meals = db.scalars(select(Meal).order_by(Meal.name))
    return [
        {"id": m.id, "name": m.name, "calories": m.calories, "protein_g": m.protein_g,
         "carbs_g": m.carbs_g, "fat_g": m.fat_g}
        for m in meals
    ]


@router.get("/clients/{client_id}/assignments", dependencies=owner_only)
def client_day(client_id: int, day: date, db: Session = Depends(get_db)):
    active_client(db, client_id)
    rows = db.scalars(select(MealAssignment).filter_by(client_id=client_id, day=day))
    return [
        {"id": r.id, "slot": r.slot, "note": r.note, "meal_id": r.meal_id, "name": r.meal.name,
         "calories": r.meal.calories, "protein_g": r.meal.protein_g,
         "carbs_g": r.meal.carbs_g, "fat_g": r.meal.fat_g}
        for r in rows
    ]


@router.delete("/assignments/{assignment_id}", status_code=204, dependencies=owner_only)
def remove_assignment(assignment_id: int, db: Session = Depends(get_db)):
    row = db.get(MealAssignment, assignment_id)
    if not row:
        raise HTTPException(404, "Assignment not found")
    db.delete(row)
    db.commit()


@router.post("/assignments/copy-week", dependencies=owner_only)
def copy_week(body: CopyWeek, db: Session = Depends(get_db)):
    active_client(db, body.client_id)
    if body.from_start == body.to_start:
        raise HTTPException(400, "Choose a different week to copy into")

    def week(start: date):
        return (
            MealAssignment.client_id == body.client_id,
            MealAssignment.day >= start,
            MealAssignment.day < start + timedelta(days=7),
        )

    offset = body.to_start - body.from_start
    source = db.scalars(select(MealAssignment).where(*week(body.from_start))).all()
    taken = {(d, s) for d, s in db.execute(
        select(MealAssignment.day, MealAssignment.slot).where(*week(body.to_start))
    )}

    copied = 0
    for a in source:
        if (a.day + offset, a.slot) in taken:  # never overwrite what's already planned
            continue
        db.add(MealAssignment(client_id=a.client_id, meal_id=a.meal_id,
                              day=a.day + offset, slot=a.slot, note=a.note))
        copied += 1
    db.commit()
    return {"copied": copied}

@router.put("/meals/{meal_id}", dependencies=owner_only)
def update_meal(meal_id: int, body: NewMeal, db: Session = Depends(get_db)):
    meal = db.get(Meal, meal_id)
    if not meal:
        raise HTTPException(404, "Meal not found")
    for field, value in body.model_dump().items():
        setattr(meal, field, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A meal with this name already exists")
    return {"id": meal.id}


@router.delete("/meals/{meal_id}", status_code=204, dependencies=owner_only)
def delete_meal(meal_id: int, db: Session = Depends(get_db)):
    meal = db.get(Meal, meal_id)
    if not meal:
        raise HTTPException(404, "Meal not found")
    used = db.scalar(
        select(func.count()).select_from(MealAssignment).where(MealAssignment.meal_id == meal_id)
    )
    if used:
        raise HTTPException(409, f"This meal is in {used} planned meals. Replace it in those plans first.")
    db.delete(meal)
    db.commit()
