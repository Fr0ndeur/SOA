import os
from uuid import UUID

import httpx
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.server import Settings

from common import CustomerId, RideInput, ShortText, VehicleInput, request


# The v1 SDK leaves the lifespan annotation unresolved until FastMCP has loaded.
Settings.model_rebuild()
server = FastMCP("Taxi")
api = os.environ.get("TAXI_API", "http://127.0.0.1:8000")


def call(method, path, **kwargs):
    with httpx.Client(timeout=5, trust_env=False) as client:
        return request(client, method, api + path, **kwargs)


@server.tool()
def register_vehicle(plate: str, driver: ShortText, model: ShortText) -> dict:
    """Register a vehicle in the local demonstrator after operator confirmation."""
    vehicle = VehicleInput(plate=plate, driver=driver, model=model)
    return call("POST", "/vehicles", json=vehicle.model_dump())


@server.tool()
def list_vehicles() -> list[dict]:
    """List registered vehicles in the local demonstrator."""
    return call("GET", "/vehicles")


@server.tool()
def order_ride(request_id: UUID, customer_id: CustomerId, pickup: ShortText, destination: ShortText) -> dict:
    """Book a ride after passenger confirmation. Reuse request_id when retrying."""
    order = RideInput(request_id=request_id, customer_id=customer_id, pickup=pickup, destination=destination)
    return call("POST", "/rides", json=order.model_dump(mode="json"))


@server.tool()
def get_ride(ride_id: UUID) -> dict:
    """Read the assignment, completion and loyalty delivery status."""
    return call("GET", f"/rides/{ride_id}")


@server.tool()
def complete_ride(ride_id: UUID) -> dict:
    """Mark the confirmed ride as completed. Repeat calls preserve its result."""
    return call("POST", f"/rides/{ride_id}/complete")


@server.tool()
def get_loyalty(customer_id: CustomerId) -> dict:
    """Read a customer's completed rides and earned bonuses."""
    return call("GET", f"/loyalty/{customer_id}")


if __name__ == "__main__":
    server.run(transport="stdio")
