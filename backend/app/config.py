"""
Configuration loader - loads environment variables.
"""
import os
from dotenv import load_dotenv

load_dotenv()  # loads from .env if present

class Settings:
    APP_HOST: str = os.getenv("APP_HOST", "127.0.0.1")
    APP_PORT: int = int(os.getenv("APP_PORT", 8000))
    SECRET_KEY: str = os.getenv("SECRET_KEY", "CHANGE-ME-IN-PRODUCTION")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 1440))

    DB_HOST: str = os.getenv("DB_HOST", "127.0.0.1")
    DB_PORT: int = int(os.getenv("DB_PORT", 3306))
    DB_NAME: str = os.getenv("DB_NAME", "smartid")
    DB_USER: str = os.getenv("DB_USER", "root")
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", "")

    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", "./uploads")
    REPORTS_DIR: str = os.getenv("REPORTS_DIR", "./uploads/reports")
    AUTO_DELETE_SECONDS: int = int(os.getenv("AUTO_DELETE_SECONDS", 0))
    ENCRYPT_UPLOADS: bool = os.getenv("ENCRYPT_UPLOADS", "false").lower() == "true"

settings = Settings()
