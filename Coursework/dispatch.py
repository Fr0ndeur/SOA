import asyncio
import logging
import os
from contextlib import asynccontextmanager
from threading import Event, Thread
from uuid import UUID, uuid4

import httpx
from fastapi import FastAPI, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Gauge, generate_latest

from common import CustomerId, LoyaltyView, RideInput, RideView, VehicleInput, VehicleView, db, request


log = logging.getLogger("uvicorn.error")
FLEET = os.environ.get("FLEET_URL", "http://fleet:8000")
LOYALTY = os.environ.get("LOYALTY_URL", "http://loyalty:8000")
DEPENDENCY_ERRORS = {
    502: {"description": "Invalid JSON from dependent service"},
    503: {"description": "Dependent service unavailable"},
}
RIDE_QUERY = """
    SELECT rides.*, outbox.state AS loyalty_delivery
    FROM rides LEFT JOIN outbox ON outbox.ride_id = rides.id
"""


def relay(stop):
    with httpx.Client(timeout=3, trust_env=False) as client:
        while not stop.is_set():
            with db() as connection:
                event = connection.execute("""
                    SELECT item.* FROM outbox AS item
                    WHERE item.state='pending' AND item.next_attempt<=unixepoch()
                    AND NOT EXISTS (
                        SELECT 1 FROM outbox AS older
                        WHERE older.customer_id=item.customer_id AND older.state='pending'
                        AND older.rowid<item.rowid
                    )
                    ORDER BY item.rowid LIMIT 1
                """).fetchone()
            if event is None:
                stop.wait(0.5)
                continue
            payload = {"ride_id": event["ride_id"], "customer_id": event["customer_id"]}
            try:
                request(client, "POST", f"{LOYALTY}/internal/ride-completions", json=payload)
            except HTTPException as error:
                blocked = 400 <= error.status_code < 500 and error.status_code != 429
                delay = min(60, 2 ** min(event["attempts"] + 1, 6))
                with db(write=True) as connection:
                    connection.execute("""
                        UPDATE outbox SET attempts=attempts+1, state=?,
                        next_attempt=unixepoch()+? WHERE ride_id=?
                    """, ("blocked" if blocked else "pending", delay, event["ride_id"]))
                log.warning("Loyalty delivery ride=%s status=%s", event["ride_id"], error.status_code)
            else:
                with db(write=True) as connection:
                    connection.execute("UPDATE outbox SET state='delivered' WHERE ride_id=?", (event["ride_id"],))
                log.info("Loyalty delivery completed ride=%s", event["ride_id"])


@asynccontextmanager
async def lifespan(app):
    with db() as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS rides (
                id TEXT PRIMARY KEY, request_id TEXT NOT NULL UNIQUE, customer_id TEXT NOT NULL,
                pickup TEXT NOT NULL, destination TEXT NOT NULL, vehicle_id TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('assigned','completed'))
            );
            CREATE UNIQUE INDEX IF NOT EXISTS one_active_ride_per_vehicle
                ON rides(vehicle_id) WHERE status='assigned';
            CREATE TABLE IF NOT EXISTS outbox (
                ride_id TEXT PRIMARY KEY REFERENCES rides(id), customer_id TEXT NOT NULL,
                state TEXT NOT NULL DEFAULT 'pending',
                attempts INTEGER NOT NULL DEFAULT 0, next_attempt INTEGER NOT NULL DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS pending_by_customer ON outbox(customer_id, state);
        """)
    stop = Event()
    worker = Thread(target=relay, args=(stop,), daemon=True)
    worker.start()
    try:
        yield
    finally:
        stop.set()
        await asyncio.to_thread(worker.join)


app = FastAPI(title="Сервіс виклику таксі", version="1.0.0", lifespan=lifespan)


def upstream(method, url, **kwargs):
    with httpx.Client(timeout=3, trust_env=False) as client:
        return request(client, method, url, **kwargs)


def load_ride(connection, ride_id):
    row = connection.execute(RIDE_QUERY + " WHERE rides.id=?", (str(ride_id),)).fetchone()
    if row is None:
        raise HTTPException(404, "Ride not found")
    return dict(row)


def replay(connection, order):
    row = connection.execute(
        RIDE_QUERY + " WHERE rides.request_id=?", (str(order.request_id),)
    ).fetchone()
    if row is None:
        return None
    if (row["customer_id"], row["pickup"], row["destination"]) != (
        order.customer_id, order.pickup, order.destination
    ):
        raise HTTPException(409, "Request ID already used for a different order")
    return dict(row)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/metrics", include_in_schema=False)
def metrics():
    registry = CollectorRegistry()
    events = Gauge("taxi_outbox_events", "Current dispatch outbox rows", ["state"], registry=registry)
    with db() as connection:
        counts = dict(connection.execute("SELECT state, COUNT(*) FROM outbox GROUP BY state"))
    for state in ("pending", "delivered", "blocked"):
        events.labels(state).set(counts.get(state, 0))
    return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)


@app.post(
    "/vehicles", status_code=201, response_model=VehicleView, tags=["Автопарк"],
    responses={409: {"description": "Plate already registered"}, **DEPENDENCY_ERRORS},
)
def register_vehicle(vehicle: VehicleInput):
    return upstream("POST", f"{FLEET}/vehicles", json=vehicle.model_dump())


@app.get("/vehicles", response_model=list[VehicleView], tags=["Автопарк"],
         responses=DEPENDENCY_ERRORS)
def list_vehicles():
    return upstream("GET", f"{FLEET}/vehicles")


@app.post(
    "/rides", status_code=201, response_model=RideView, tags=["Поїздки"],
    responses={
        200: {"model": RideView, "description": "Replay of the existing order"},
        409: {"description": "No available vehicle or request ID conflict"},
        **DEPENDENCY_ERRORS,
    },
)
def order_ride(order: RideInput, response: Response):
    if order.pickup.casefold() == order.destination.casefold():
        raise HTTPException(422, "Pickup and destination must differ")
    with db() as connection:
        existing = replay(connection, order)
    if existing is not None:
        response.status_code = 200
        return existing
    vehicles = list_vehicles()
    with db(write=True) as connection:
        existing = replay(connection, order)
        if existing is not None:
            response.status_code = 200
            return existing
        busy = {row["vehicle_id"] for row in connection.execute(
            "SELECT vehicle_id FROM rides WHERE status='assigned'"
        )}
        vehicle = next((car for car in vehicles if car["id"] not in busy), None)
        if vehicle is None:
            raise HTTPException(409, "No available vehicle")
        ride = {
            "id": str(uuid4()), **order.model_dump(mode="json"),
            "vehicle_id": vehicle["id"], "status": "assigned",
        }
        connection.execute("""
            INSERT INTO rides VALUES
            (:id, :request_id, :customer_id, :pickup, :destination, :vehicle_id, :status)
        """, ride)
    return {**ride, "loyalty_delivery": None}


@app.get("/rides/{ride_id}", response_model=RideView, tags=["Поїздки"],
         responses={404: {"description": "Ride not found"}})
def get_ride(ride_id: UUID):
    with db() as connection:
        return load_ride(connection, ride_id)


@app.post("/rides/{ride_id}/complete", response_model=RideView, tags=["Поїздки"],
          responses={404: {"description": "Ride not found"}})
def complete_ride(ride_id: UUID):
    with db(write=True) as connection:
        ride = load_ride(connection, ride_id)
        if ride["status"] == "assigned":
            connection.execute("UPDATE rides SET status='completed' WHERE id=?", (ride["id"],))
            connection.execute(
                "INSERT INTO outbox(ride_id, customer_id) VALUES (?, ?)",
                (ride["id"], ride["customer_id"]),
            )
            ride.update(status="completed", loyalty_delivery="pending")
        return ride


@app.get("/loyalty/{customer_id}", response_model=LoyaltyView, tags=["Лояльність"],
         responses=DEPENDENCY_ERRORS)
def get_loyalty(customer_id: CustomerId):
    return upstream("GET", f"{LOYALTY}/customers/{customer_id}")
