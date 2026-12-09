import time
import uuid

import httpx

from service_http import log

from . import repository


class SessionRejected(Exception):
    def __init__(self, status_code, detail):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


async def create_session(user_id, duration_seconds, fail, headers):
    async with httpx.AsyncClient(timeout=3) as client:
        try:
            profile = await client.get(f'http://profiles:8000/users/{user_id}', headers=headers)
        except httpx.RequestError as exc:
            raise SessionRejected(503, 'Profiles unavailable') from exc
    if profile.status_code != 200:
        raise SessionRejected(profile.status_code, 'User lookup failed')
    if duration_seconds > profile.json()['daily_limit']:
        raise SessionRejected(422, 'Session exceeds daily limit')

    event = dict(
        id=str(uuid.uuid4()), user_id=user_id, duration_seconds=duration_seconds,
        fail=fail, type='session.created', created_at=time.time(), trace_id=headers['x-trace-id'],
    )
    repository.create(event)
    return event


def handle_result(_channel, queue, event):
    failed = queue == 'session.dlq'
    repository.finish(event, failed)
    log('tracking', 'saga_compensated' if failed else 'saga_completed',
        event_id=event['id'], trace_id=event.get('trace_id'))
