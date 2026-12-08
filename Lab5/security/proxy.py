from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from controller import router

app = FastAPI(title="Lab 5 secured API gateway", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://cad.kpi.ua", "http://localhost:8080"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["WWW-Authenticate"],
)
app.include_router(router)
