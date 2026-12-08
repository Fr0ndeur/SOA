import json
import logging
import socket
import time
import uuid

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

INSTANCE = socket.gethostname()
logging.basicConfig(level=logging.INFO, format='%(message)s')
LATENCY = Histogram(
    'http_duration_seconds', 'HTTP duration', ['role', 'method', 'route'],
    buckets=(.005, .01, .025, .05, .1, .25, .5, 1, 2, 5, 10),
)
REQUESTS = Counter('http_requests', 'HTTP requests', ['role', 'method', 'route', 'status'])


def log(role, message, **data):
    logging.info(json.dumps(dict(message=message, role=role, instance=INSTANCE, **data)))


def create_app(role, *, lifespan=None):
    app = FastAPI(title=f'Time tracker {role}', lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=['https://cad.kpi.ua', 'http://localhost:8080'],
        allow_methods=['GET', 'POST', 'OPTIONS'],
        allow_headers=['Authorization', 'Content-Type'],
    )

    @app.middleware('http')
    async def observe(request: Request, call_next):
        parent = request.headers.get('traceparent', '').split('-')
        trace = parent[1] if len(parent) == 4 else request.headers.get('x-trace-id', uuid.uuid4().hex)
        if len(trace) != 32 or any(c not in '0123456789abcdef' for c in trace):
            trace = uuid.uuid4().hex
        request.state.trace_id = trace
        request.state.span_id = uuid.uuid4().hex[:16]
        start = time.monotonic()
        response = await call_next(request)
        route = getattr(request.scope.get('route'), 'path', 'unmatched')
        if request.url.path != '/metrics':
            LATENCY.labels(role, request.method, route).observe(time.monotonic() - start)
            REQUESTS.labels(role, request.method, route, str(response.status_code)).inc()
            log(role, 'http', path=request.url.path, status=response.status_code,
                trace_id=trace, traceparent=f'00-{trace}-{request.state.span_id}-01',
                parent_span_id=parent[2] if len(parent) == 4 else None)
        response.headers['x-trace-id'] = trace
        return response

    @app.get('/health')
    def health():
        return dict(status='ok', role=role, instance=INSTANCE)

    @app.get('/metrics')
    def metrics():
        return Response(generate_latest(), headers={'Content-Type': CONTENT_TYPE_LATEST})

    return app
