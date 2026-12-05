"""Run the REST and MCP demo against Dispatch."""
import asyncio
import json
import sys
import time
from uuid import uuid4

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def exercise_rest():
    token = uuid4().hex[:8]
    customer = f"demo-{token}"
    car = {"plate": f"AA{token.upper()}", "driver": "Demo Driver", "model": "Skoda Octavia"}
    route = {"customer_id": customer, "pickup": "Station", "destination": "University"}
    with httpx.Client(base_url="http://127.0.0.1:8000", timeout=8, trust_env=False) as client:
        def expect(method, path, status, **kwargs):
            response = client.request(method, path, **kwargs)
            assert response.status_code == status, (path, response.status_code, response.text)
            return response.json()

        vehicle = expect("POST", "/vehicles", 201, json=car)
        assert any(v["id"] == vehicle["id"] for v in expect("GET", "/vehicles", 200))
        expect("POST", "/vehicles", 409, json=car)
        expect("POST", "/vehicles", 422, json={**car, "plate": "?"})
        print(f"PASS registration: {vehicle['plate']}; duplicate 409; invalid 422")

        for number in range(1, 6):
            order = {**route, "request_id": str(uuid4())}
            ride = expect("POST", "/rides", 201, json=order)
            assert ride["status"] == "assigned"
            ride_path = f"/rides/{ride['id']}"
            assert expect("POST", "/rides", 200, json=order)["id"] == ride["id"]
            expect("POST", "/rides", 409, json={**order, "destination": "Airport"})
            completed = expect("POST", f"{ride_path}/complete", 200)
            assert completed["status"] == "completed"
            assert expect("POST", f"{ride_path}/complete", 200)["id"] == ride["id"]
            for _ in range(24):
                if expect("GET", ride_path, 200)["loyalty_delivery"] == "delivered":
                    break
                time.sleep(0.5)
            else:
                raise AssertionError("Outbox delivery timeout")
            summary = expect("GET", f"/loyalty/{customer}", 200)
            assert summary["completed_rides"] == number
            assert summary["bonuses"] == number // 5
            assert summary["rides_until_next_bonus"] == 5 - number % 5
            print(f"PASS ride {number}: assigned → completed → delivered; bonuses={summary['bonuses']}")

        expect("GET", f"/rides/{uuid4()}", 404)
        expect("POST", "/rides", 422, json={**route, "request_id": str(uuid4()), "pickup": "University"})
        paths = expect("GET", "/openapi.json", 200)["paths"]
        assert {"502", "503"} <= paths["/rides"]["post"]["responses"].keys()
        print(f"PASS retries did not duplicate rides or bonuses; customer={customer}")
    return customer


async def exercise_mcp(customer):
    parameters = StdioServerParameters(command=sys.executable, args=["mcp_server.py"])
    async with stdio_client(parameters) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            handshake = await session.initialize()
            tools = await session.list_tools()
            assert {tool.name for tool in tools.tools} == {
                "register_vehicle", "list_vehicles", "order_ride", "get_ride", "complete_ride", "get_loyalty",
            }

            async def call(name, **arguments):
                result = await session.call_tool(name, arguments)
                assert not result.isError, (name, result.content)
                return result.structuredContent or json.loads(result.content[0].text)

            summary = await call("get_loyalty", customer_id=customer)
            assert summary["completed_rides"] == 5 and summary["bonuses"] == 1
            invalid = await session.call_tool("get_ride", {"ride_id": "not-an-id"})
            assert invalid.isError
            print(f"PASS MCP {handshake.protocolVersion}: six tools, real loyalty summary, invalid UUID rejected")

            suffix = uuid4().hex[:8]
            mcp_customer = f"mcp-{suffix}"
            vehicle = await call("register_vehicle", plate=f"MCP{suffix}", driver="Demo Driver", model="Demo Car")
            vehicles = await call("list_vehicles")
            assert any(item["id"] == vehicle["id"] for item in vehicles["result"])
            ride = await call(
                "order_ride", request_id=str(uuid4()), customer_id=mcp_customer,
                pickup="Station", destination="University",
            )
            ride_id = ride["id"]
            assert (await call("get_ride", ride_id=ride_id))["status"] == "assigned"
            assert (await call("complete_ride", ride_id=ride_id))["status"] == "completed"
            for _ in range(24):
                if (await call("get_ride", ride_id=ride_id))["loyalty_delivery"] == "delivered":
                    break
                await asyncio.sleep(0.5)
            else:
                raise AssertionError("MCP: Outbox delivery timeout")
            summary = await call("get_loyalty", customer_id=mcp_customer)
            assert summary["completed_rides"] == 1 and summary["bonuses"] == 0
            print("PASS MCP: invoked all six tools; one completion, zero bonuses")


if __name__ == "__main__":
    asyncio.run(exercise_mcp(exercise_rest()))
