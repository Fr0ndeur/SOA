from contextlib import asynccontextmanager

from service_http import create_app
from session_events import run_workers

from . import repository, service
from .controller import router


@asynccontextmanager
async def lifespan(app):
    repository.initialize()
    with run_workers('tracking', ('results', 'session.dlq'), service.handle_result):
        yield


app = create_app('tracking', lifespan=lifespan)
app.include_router(router)
