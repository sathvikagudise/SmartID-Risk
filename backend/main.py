"""
Backend entrypoint for Smart ID Verification System.
"""
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.utils.logger import setup_logging

setup_logging()

from app.auth import routes as auth_routes
from app.verification import routes as ver_routes
from app.db.connection import init_db, seed_test_user

init_db()
seed_test_user()

app = FastAPI(title="Smart ID Verification API", version="1.0.0")

origins = [
    "http://localhost",
    "http://127.0.0.1",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_routes.router, prefix="/auth", tags=["auth"])
app.include_router(ver_routes.router, prefix="/verify", tags=["verification"])


@app.get("/")
def root():
    return {"status": "ok", "message": "Smart ID Verification API is running."}
