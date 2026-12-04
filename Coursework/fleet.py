from contextlib import asynccontextmanager
import sqlite3
from uuid import uuid4

from fastapi import FastAPI, HTTPException

from common import VehicleInput, VehicleView, db


@asynccontextmanager
async def lifespan(app):
    with db() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS vehicles (
                id TEXT PRIMARY KEY, plate TEXT NOT NULL UNIQUE,
                driver TEXT NOT NULL, model TEXT NOT NULL
            )
        """)
    yield


app = FastAPI(title="Fleet", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/vehicles", status_code=201, response_model=VehicleView,
          responses={409: {"description": "Plate already registered"}})
def register_vehicle(vehicle: VehicleInput):
    entry = {"id": str(uuid4()), **vehicle.model_dump()}
    try:
        with db(write=True) as connection:
            connection.execute(
                "INSERT INTO vehicles VALUES (:id, :plate, :driver, :model)", entry
            )
    except sqlite3.IntegrityError as error:
        raise HTTPException(409, "Vehicle plate already registered") from error
    return entry


@app.get("/vehicles", response_model=list[VehicleView])
def list_vehicles():
    with db() as connection:
        return [dict(row) for row in connection.execute("SELECT * FROM vehicles ORDER BY rowid")]
