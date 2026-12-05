"""Check the optional security and monitoring stack against local Compose ports."""
import argparse
import json
import subprocess
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4


EDGE = "http://localhost:8044"
AUTH = "http://localhost:8144/realms/taxi"
PROM = "http://localhost:9044"


def call(method, url, *, token=None, body=None, form=None, headers=None):
    headers = dict(headers or {})
    data = None
    if token:
        headers["Authorization"] = "Bearer " + token
    if form is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        data = urlencode(form).encode()
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    request = Request(url, data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=8) as response:
            return response.status, response.read(), response.headers
    except HTTPError as response:
        return response.code, response.read(), response.headers


def token_for(role):
    client = f"taxi-{role}"
    for _ in range(60):
        try:
            status, body, _ = call(
                "POST", AUTH + "/protocol/openid-connect/token",
                form={"grant_type": "client_credentials", "client_id": client,
                      "client_secret": f"{client}-local-demo"},
            )
            if status == 200:
                return json.loads(body)["access_token"]
            if status not in (404, 500, 502, 503):
                raise AssertionError((client, status, body))
        except (URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(1)
    raise AssertionError("Keycloak never became ready")


def require_metrics():
    query = PROM + "/api/v1/query?" + urlencode({"query": "up"})
    for _ in range(25):
        try:
            status, body, _ = call("GET", query)
            if status == 200:
                rows = json.loads(body)["data"]["result"]
                expected = {"taxi-gateway", "taxi-dispatch"}
                if expected <= {row["metric"]["job"] for row in rows if row["value"][1] == "1"}:
                    break
        except URLError:
            pass
        time.sleep(1)
    else:
        raise AssertionError("Prometheus scrape targets did not both become healthy")
    query = PROM + "/api/v1/query?" + urlencode({"query": 'taxi_gateway_requests_total{status="403"}'})
    for _ in range(12):
        status, body, _ = call("GET", query)
        if status == 200 and json.loads(body)["data"]["result"]:
            print("PASS Prometheus scraped both targets and recorded the HTTP 403")
            return
        time.sleep(1)
    raise AssertionError("Gateway metric did not appear in Prometheus")


def demonstrate_alert(operator):
    compose = ["docker", "compose", "-f", "compose.yaml", "-f", "compose.integration.yaml"]

    def service(action):
        subprocess.run(compose + [action, "loyalty"], cwd=Path(__file__).parent, check=True)

    def wait_for(check, label):
        for _ in range(65):
            if check():
                print(f"PASS {label}")
                return
            time.sleep(1)
        raise AssertionError(label)

    def firing():
        status, body, _ = call("GET", PROM + "/api/v1/alerts")
        assert status == 200
        return any(alert["labels"]["alertname"] == "TaxiOutboxPending" and alert["state"] == "firing"
                   for alert in json.loads(body)["data"]["alerts"])

    status, body, _ = call("POST", EDGE + "/rides", token=operator, body={
        "request_id": str(uuid4()), "customer_id": f"alert-{uuid4().hex[:8]}",
        "pickup": "Station", "destination": "Campus",
    })
    assert status == 201, body
    ride_id = json.loads(body)["id"]
    path = EDGE + "/rides/" + ride_id
    service("stop")
    try:
        status, body, _ = call("POST", path + "/complete", token=operator)
        assert status == 200 and json.loads(body)["loyalty_delivery"] == "pending"
        wait_for(firing, "TaxiOutboxPending firing after stopping Loyalty")
    finally:
        service("start")
    wait_for(lambda: json.loads(call("GET", path, token=operator)[1]).get("loyalty_delivery") == "delivered",
             "Outbox delivered after restarting Loyalty")
    wait_for(lambda: not firing(), "TaxiOutboxPending cleared after delivery")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--alert", action="store_true", help="Also stop and restart the local Loyalty container")
    args = parser.parse_args()
    reader = token_for("reader")
    operator = token_for("operator")
    route = EDGE + "/vehicles"
    car = {"plate": "QA" + uuid4().hex[:8], "driver": "Demo Driver", "model": "Demo Car"}
    assert call("GET", route)[0] == 401
    assert call("GET", route, token=reader)[0] == 200
    assert call("POST", route, token=reader, body=car)[0] == 403
    assert call("POST", route, token=operator, body=car)[0] == 201
    print("PASS Keycloak scopes: no token 401, reader GET 200 and POST 403, operator POST 201")

    headers = {"Origin": "http://localhost:8044", "Access-Control-Request-Method": "POST",
               "Access-Control-Request-Headers": "authorization, content-type"}
    status, _, response_headers = call("OPTIONS", route, headers=headers)
    assert status == 200 and response_headers["Access-Control-Allow-Origin"] == headers["Origin"]
    headers["Origin"] = "https://other.example"
    assert call("OPTIONS", route, headers=headers)[0] == 400
    print("PASS CORS preflight: allowed 200, disallowed 400")
    require_metrics()
    if args.alert:
        demonstrate_alert(operator)


if __name__ == "__main__":
    main()
