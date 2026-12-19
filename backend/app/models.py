from datetime import datetime, date
from enum import StrEnum

from sqlalchemy import DateTime, Enum, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

class Base(DeclarativeBase):
    pass


class Role(StrEnum):
    client = "client"
    owner = "owner"
    chef = "chef"
    delivery = "delivery"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(20))
    address: Mapped[str | None] = mapped_column(String(300))
    role: Mapped[Role] = mapped_column(
        Enum(Role, native_enum=False, create_constraint=True, length=20),
        default=Role.client,
    )
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

class LoginCode(Base):
    __tablename__ = "login_codes"

    email: Mapped[str] = mapped_column(String(254), primary_key=True)
    code_hash: Mapped[str] = mapped_column(String(64))  # never store the raw code
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(default=0)

class Slot(StrEnum):
    breakfast = "breakfast"
    lunch = "lunch"
    snack = "snack"
    dinner = "dinner"


class Meal(Base):
    __tablename__ = "meals"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    calories: Mapped[int]
    protein_g: Mapped[int]
    carbs_g: Mapped[int]
    fat_g: Mapped[int]


class MealAssignment(Base):
    __tablename__ = "meal_assignments"
    __table_args__ = (UniqueConstraint("client_id", "day", "slot"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    meal_id: Mapped[int] = mapped_column(ForeignKey("meals.id"))
    day: Mapped[date] = mapped_column(index=True)
    slot: Mapped[Slot] = mapped_column(
        Enum(Slot, native_enum=False, create_constraint=True, length=20)
    )
    note: Mapped[str] = mapped_column(String(200), default="")  # e.g. "no onion"
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    meal: Mapped[Meal] = relationship()
