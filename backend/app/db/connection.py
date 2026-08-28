"""
Database connection with automatic fallback: MySQL preferred, SQLite fallback.
"""
import os
import logging
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.engine import Engine
from app.config import settings

logger = logging.getLogger("smartid")

_engine: Engine | None = None
_using_sqlite = False


def get_engine() -> Engine:
    global _engine, _using_sqlite
    if _engine is not None:
        return _engine

    # Try MySQL first
    if not _using_sqlite:
        try:
            user = settings.DB_USER
            password = settings.DB_PASSWORD
            host = settings.DB_HOST
            port = settings.DB_PORT
            dbname = settings.DB_NAME
            conn_str = f"mysql+pymysql://{user}:{password}@{host}:{port}/{dbname}?charset=utf8mb4"
            logger.info("Connecting to MySQL at %s:%s/%s", host, port, dbname)
            engine = create_engine(conn_str, pool_size=5, max_overflow=10, pool_pre_ping=True, connect_timeout=3)
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            _engine = engine
            logger.info("MySQL connection established")
            return _engine
        except Exception as e:
            logger.warning("MySQL unavailable (%s), falling back to SQLite", e)
            _using_sqlite = True

    # SQLite fallback
    db_dir = os.path.join(os.path.dirname(settings.UPLOAD_DIR), "data")
    os.makedirs(db_dir, exist_ok=True)
    db_path = os.path.join(db_dir, "smartid.db")
    conn_str = f"sqlite:///{db_path}?check_same_thread=false"
    logger.info("Using SQLite at %s", db_path)
    engine = create_engine(conn_str, connect_args={"check_same_thread": False})
    _engine = engine
    _using_sqlite = True
    return _engine


def is_sqlite() -> bool:
    return _using_sqlite


def init_db():
    """Create tables if they don't exist, using compatible DDL."""
    engine = get_engine()
    inspector = inspect(engine)
    if inspector.has_table("users"):
        logger.info("Database tables already exist")
        return

    with engine.connect() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username VARCHAR(150) NOT NULL UNIQUE,
                email VARCHAR(255) NOT NULL UNIQUE,
                hashed_password VARCHAR(255) NOT NULL,
                role VARCHAR(50) DEFAULT 'user',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS verifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                status VARCHAR(50) NOT NULL,
                score FLOAT DEFAULT 0,
                face_score FLOAT DEFAULT 0,
                forgery_score FLOAT DEFAULT 0,
                ocr_text TEXT,
                reasons_json TEXT DEFAULT NULL,
                report_path VARCHAR(1024),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INT,
                action VARCHAR(255) NOT NULL,
                details TEXT DEFAULT NULL,
                ip_address VARCHAR(45),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
            )
        """))
        conn.commit()
    logger.info("Database tables created")


def seed_test_user():
    """Create a test admin user if none exist. Password from TEST_USER_PASSWORD env var."""
    from app.config import settings
    from app.auth.utils import hash_password

    pwd = os.getenv("TEST_USER_PASSWORD", "admin123")
    engine = get_engine()
    with engine.connect() as conn:
        exists = conn.execute(text("SELECT id FROM users WHERE username='admin'")).fetchone()
        if exists:
            logger.info("Test user already exists")
            return
        hashed = hash_password(pwd)
        conn.execute(
            text("INSERT INTO users (username, email, hashed_password, role) VALUES (:u, :e, :h, :r)"),
            {"u": "admin", "e": "admin@example.com", "h": hashed, "r": "admin"},
        )
        conn.execute(
            text("INSERT INTO users (username, email, hashed_password, role) VALUES (:u, :e, :h, :r)"),
            {"u": "demo", "e": "demo@example.com", "h": hashed, "r": "user"},
        )
        conn.commit()
        logger.info("Test users seeded (set TEST_USER_PASSWORD env var to override)")
