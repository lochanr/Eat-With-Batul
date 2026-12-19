import sys

from app.db import SessionLocal
from app.models import Role, User

email, name = sys.argv[1].lower(), sys.argv[2]

with SessionLocal() as db:
    db.add(User(email=email, name=name, role=Role.owner))
    db.commit()
print(f"Owner created: {email}")
