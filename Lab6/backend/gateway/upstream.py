import socket

import httpx
from fastapi import HTTPException, Response

COUNT = 0


async def forward(request, service, path):
    global COUNT
    target = service
    # Docker DNS returns the current replica IPs; rotate across fresh answers.
    if service == 'tracking':
        addresses = sorted({x[4][0] for x in socket.getaddrinfo(service,8000,type=socket.SOCK_STREAM)})
        target = addresses[COUNT % len(addresses)]
        COUNT += 1
    headers = {'x-trace-id': request.state.trace_id,
               'traceparent': f'00-{request.state.trace_id}-{request.state.span_id}-01'}
    async with httpx.AsyncClient(timeout=5) as client:
        try:
            r = await client.request(request.method, f'http://{target}:8000{path}',
                content=await request.body(), params=request.query_params,
                headers=dict(headers, **{'content-type': request.headers.get('content-type','application/json')}))
        except httpx.RequestError as exc:
            raise HTTPException(503, f'Upstream unavailable: {service}') from exc
    return Response(r.content, status_code=r.status_code,
                    media_type=r.headers.get('content-type','application/json'))
