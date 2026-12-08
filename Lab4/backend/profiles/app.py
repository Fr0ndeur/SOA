from contextlib import asynccontextmanager

from service_http import create_app

from . import repository
from .controller import router


@asynccontextmanager
async def lifespan(app):
    repository.initialize()
    yield


app = create_app('profiles', lifespan=lifespan)
app.include_router(router)
