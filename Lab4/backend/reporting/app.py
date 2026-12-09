from contextlib import asynccontextmanager

from service_http import create_app
from session_events import QUEUE, run_workers

from . import repository, service
from .controller import router


@asynccontextmanager
async def lifespan(app):
    repository.initialize()
    with run_workers('reporting', (QUEUE,), service.handle_session):
        yield


app = create_app('reporting', lifespan=lifespan)
app.include_router(router)
