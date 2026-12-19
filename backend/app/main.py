from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_db

app = FastAPI(title="Eat With Batul API")

from app.routes import auth, users, meals, deliveries

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(meals.router)
app.include_router(deliveries.router)

@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok"}
