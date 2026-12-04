import os
import re
import sqlite3
from contextlib import contextmanager
from typing import Annotated, Literal
from uuid import UUID

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator


CustomerId = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_-]{1,40}$")]
ShortText = Annotated[str, StringConstraints(min_length=2, max_length=100)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class VehicleInput(Input):
    plate: str = Field(min_length=4, max_length=12)
    driver: ShortText
    model: ShortText

    @field_validator("plate", mode="before")
    @classmethod
    def normalize_plate(cls, value):
        if not isinstance(value, str):
            raise ValueError("Plate must be text")
        plate = value.strip().upper()
        if not re.fullmatch(r"[A-Z0-9-]{4,12}", plate):
            raise ValueError("Plate must contain 4–12 ASCII letters, digits or hyphens")
        return plate


class VehicleView(VehicleInput):
    id: UUID


class RideInput(Input):
    request_id: UUID
    customer_id: CustomerId
    pickup: ShortText
    destination: ShortText


class RideView(RideInput):
    id: UUID
    vehicle_id: UUID
    status: Literal["assigned", "completed"]
    loyalty_delivery: Literal["pending", "delivered", "blocked"] | None


class CompletionInput(Input):
    ride_id: UUID
    customer_id: CustomerId


class CompletionView(CompletionInput):
    ordinal: int
    bonus_earned: bool


class LoyaltyView(Input):
    customer_id: CustomerId
    completed_rides: int
    bonuses: int
    rides_until_next_bonus: int


@contextmanager
def db(write=False):
    connection = sqlite3.connect(os.environ["DB_PATH"], timeout=5)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    try:
        with connection:
            if write:
                connection.execute("BEGIN IMMEDIATE")
            yield connection
    finally:
        connection.close()


def request(client, method, url, **kwargs):
    try:
        response = client.request(method, url, **kwargs)
    except httpx.RequestError as error:
        raise HTTPException(503, "Dependent service unavailable") from error
    if not response.is_success and not 400 <= response.status_code < 500:
        raise HTTPException(503, "Dependent service unavailable")
    try:
        payload = response.json()
    except ValueError as error:
        raise HTTPException(502, "Invalid JSON from dependent service") from error
    if response.is_success:
        return payload
    detail = payload.get("detail") if isinstance(payload, dict) else None
    raise HTTPException(response.status_code, detail or "Dependent service rejected the request")
