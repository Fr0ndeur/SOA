from service_http import create_app

from .controller import router

app = create_app('gateway')
app.include_router(router)
