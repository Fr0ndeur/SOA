from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from service_http import INSTANCE

from . import repository, service

router = APIRouter()


class SessionInput(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    user_id: int = Field(gt=0)
    duration_seconds: int = Field(gt=0, le=28800)
    fail: bool = False


@router.post('/sessions', status_code=202)
async def create(data: SessionInput, request: Request):
    trace_id = request.state.trace_id
    headers = {
        'x-trace-id': trace_id,
        'traceparent': f'00-{trace_id}-{request.state.span_id}-01',
    }
    try:
        event = await service.create_session(data.user_id, data.duration_seconds, data.fail, headers)
    except service.SessionRejected as exc:
        raise HTTPException(exc.status_code, exc.detail) from exc
    return dict(
        id=event['id'], user_id=data.user_id, duration_seconds=data.duration_seconds,
        status='pending', instance=INSTANCE,
    )


@router.get('/sessions/{session_id}')
def session(session_id: str):
    result = repository.find(session_id)
    if result is None:
        raise HTTPException(404, 'Session not found')
    return dict(result, instance=INSTANCE)


@router.get('/debug/state')
def state():
    return repository.debug_state()
