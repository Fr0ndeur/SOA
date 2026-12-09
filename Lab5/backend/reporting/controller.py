from fastapi import APIRouter, HTTPException

from service_http import INSTANCE

from . import repository, service

router = APIRouter()


@router.get('/reports/{user_id}')
def report(user_id: int):
    return dict(
        user_id=user_id, total_seconds=service.total_seconds(user_id),
        instance=INSTANCE, shard=service.SHARD,
    )


@router.get('/debug/state')
def state():
    return repository.debug_state()


@router.post('/admin/delay/{seconds}')
def delay(seconds: float):
    if not 0 <= seconds <= 60:
        raise HTTPException(422, 'Delay must be 0..60 seconds')
    service.set_projection_delay(seconds)
    return dict(delay=seconds)


@router.post('/admin/http-delay/{seconds}')
def http_delay(seconds: float):
    if not 0 <= seconds <= 10:
        raise HTTPException(422, 'HTTP delay must be 0..10 seconds')
    service.set_http_delay(seconds)
    return dict(delay=seconds)
