"""Demo data.  Run:  python -m app.seed      Remove demo users and plans:  python -m app.seed --clear

Dish names come from eatwithbatul.in. The nutrition numbers are PLACEHOLDER
estimates, not Batul's real values. Safe to re-run: nothing is duplicated.
"""
import sys
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import delete, select

from app.db import SessionLocal
from app.models import LoginCode, Meal, MealAssignment, Role, Slot, User

DOMAIN = "@ewb.com"

# key: (name, kcal, protein_g, carbs_g, fat_g)
MEALS = {
    "golden_pulao": ("Chicken in golden cream sauce with vegetable pulao", 540, 42, 52, 18),
    "salmon": ("Baked salmon with broccoli and herb cream", 480, 38, 12, 30),
    "chilli_chicken": ("Spiced chilli chicken with coriander", 390, 45, 10, 17),
    "hummus": ("Green hummus with toasted sourdough", 320, 12, 38, 14),
    "charred_rice": ("Charred spiced chicken with yellow rice and salad", 560, 46, 58, 14),
    "fish_mash": ("Spiced fish with curry leaves and mashed potato", 450, 36, 36, 18),
    "tomato_chicken": ("Grilled chicken in creamy tomato sauce with broccoli", 420, 46, 14, 19),
    "tikka": ("Chicken tikka platter with mint chutney", 360, 48, 6, 15),
    "tandoori_leg": ("Tandoori chicken leg with onion rings", 340, 38, 4, 18),
    "tandoori_sesame": ("Tandoori chicken and sesame chicken with peppers", 470, 46, 20, 22),
    "prawns": ("Spiced prawns with curry leaves", 260, 32, 6, 11),
    "herb_chicken": ("Herb-marinated grilled chicken with lime", 350, 46, 5, 14),
    "paneer_quinoa": ("Paneer in chilli sauce with vegetable quinoa", 520, 28, 46, 25),
    "tofu": ("Sesame-glazed tofu with sautéed peppers", 330, 24, 18, 18),
    "creamy_veg": ("Chicken and vegetables in a creamy herb sauce", 410, 42, 16, 20),
    "shaami": ("Shaami kebabs", 280, 26, 14, 12),
    "honey_chicken": ("Honey chicken", 440, 40, 34, 14),
    "tiramisu": ("Tiramisu", 240, 8, 28, 11),
    "dates": ("Dark chocolate dates with pistachio", 180, 3, 28, 7),
    "omelette": ("Veg egg-white omelette", 220, 24, 6, 10),  # placeholder, not on her site
}

STAFF = [
    ("owner" + DOMAIN, "Demo Owner", Role.owner),
    ("chef" + DOMAIN, "Demo Chef", Role.chef),
    ("driver" + DOMAIN, "Demo Driver", Role.delivery),
]

# email, name, phone, address
CLIENTS = [
    ("aarav" + DOMAIN, "Aarav Mehta", "0000000001", "Flat 402, Lakeview Residency, HSR Layout, Bengaluru"),
    ("diya" + DOMAIN, "Diya Nair", "0000000002", "27, Rosewood Villas, Indiranagar, Bengaluru"),
    ("rohan" + DOMAIN, "Rohan Iyer", "0000000003", "B-12, Greenfield Apartments, Koramangala, Bengaluru"),
    ("sana" + DOMAIN, "Sana Qureshi", "0000000004", "9/3, Palm Court, Whitefield, Bengaluru"),
    ("kabir" + DOMAIN, "Kabir Rao", "0000000005", "Unit 6, Sunrise Towers, Jayanagar, Bengaluru"),
]

# Each client's rotation of meals per slot (goal-style variety)
PLANS = {
    "aarav" + DOMAIN: {  # fat loss
        "breakfast": ["omelette", "hummus"],
        "lunch": ["herb_chicken", "chilli_chicken", "salmon", "tomato_chicken"],
        "dinner": ["tikka", "prawns", "tandoori_leg", "fish_mash"],
        "snack": ["shaami"],
    },
    "diya" + DOMAIN: {  # PCOS
        "breakfast": ["hummus"],
        "lunch": ["paneer_quinoa", "tofu", "creamy_veg", "fish_mash"],
        "dinner": ["herb_chicken", "salmon", "chilli_chicken"],
    },
    "rohan" + DOMAIN: {  # muscle building
        "breakfast": ["omelette"],
        "lunch": ["charred_rice", "tandoori_sesame", "golden_pulao"],
        "dinner": ["honey_chicken", "tomato_chicken", "tikka", "salmon"],
        "snack": ["shaami", "tikka"],
    },
    "sana" + DOMAIN: {  # healthy weight gain
        "lunch": ["golden_pulao", "charred_rice", "honey_chicken", "paneer_quinoa"],
        "dinner": ["fish_mash", "tandoori_sesame", "creamy_veg"],
        "snack": ["dates", "tiramisu"],
    },
    "kabir" + DOMAIN: {  # dinner only
        "dinner": ["tandoori_leg", "prawns", "honey_chicken"],
    },
}

NOTES = {("aarav" + DOMAIN, "lunch"): "no onion", ("diya" + DOMAIN, "dinner"): "less spicy"}

# Weeks planned from this Monday. Others get one week, so "Copy last week's plan" can be demoed.
WEEKS = {"aarav" + DOMAIN: 2, "rohan" + DOMAIN: 2}


def upsert_user(db, email, name, role, phone=None, address=None) -> User:
    user = db.scalar(select(User).where(User.email == email)) or User(email=email)
    user.name, user.role, user.phone, user.address, user.is_active = name, role, phone, address, True
    db.add(user)
    db.flush()  # assigns user.id
    return user


def upsert_meal(db, name, kcal, protein, carbs, fat) -> Meal:
    meal = db.scalar(select(Meal).where(Meal.name == name)) or Meal(name=name)
    meal.calories, meal.protein_g, meal.carbs_g, meal.fat_g = kcal, protein, carbs, fat
    db.add(meal)
    db.flush()
    return meal


def clear(db):
    ids = db.scalars(select(User.id).where(User.email.like(f"%{DOMAIN}"))).all()
    db.execute(delete(MealAssignment).where(MealAssignment.client_id.in_(ids)))
    db.execute(delete(LoginCode).where(LoginCode.email.like(f"%{DOMAIN}")))
    db.execute(delete(User).where(User.id.in_(ids)))
    db.commit()
    print(f"Removed {len(ids)} demo users and their plans (meals kept).")


def main():
    with SessionLocal() as db:
        if "--clear" in sys.argv:
            return clear(db)

        meals = {key: upsert_meal(db, *values) for key, values in MEALS.items()}
        for email, name, role in STAFF:
            upsert_user(db, email, name, role)

        today = date.today()
        monday = today - timedelta(days=today.weekday())
        created = 0

        for offset, (email, name, phone, address) in enumerate(CLIENTS):
            client = upsert_user(db, email, name, Role.client, phone, address)
            for week in range(WEEKS.get(email, 1)):
                for d in range(7):
                    day = monday + timedelta(days=7 * week + d)
                    for slot, options in PLANS[email].items():
                        slot_enum = Slot(slot)
                        if db.scalar(select(MealAssignment).filter_by(client_id=client.id, day=day, slot=slot_enum)):
                            continue  # never overwrite
                        row = MealAssignment(
                            client_id=client.id,
                            meal_id=meals[options[(d + offset + week) % len(options)]].id,
                            day=day,
                            slot=slot_enum,
                            note=NOTES.get((email, slot), ""),
                        )
                        if email == "aarav" + DOMAIN and slot == "breakfast" and day == today:
                            row.delivered_at = datetime.now(timezone.utc)  # shows a delivered meal in the demo
                        db.add(row)
                        created += 1

        db.commit()
        print(f"Done: {len(meals)} meals, {len(STAFF)} staff, {len(CLIENTS)} clients, {created} new meal assignments.")


if __name__ == "__main__":
    main()
