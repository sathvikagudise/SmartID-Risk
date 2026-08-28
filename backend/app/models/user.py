"""
User ORM mapping and Pydantic schema-like usage for database interactions.
We keep this module lightweight: direct SQL is used in connection.py but these
models represent the DB columns and convenience functions.
"""
from dataclasses import dataclass
from datetime import datetime

@dataclass
class User:
    id: int
    username: str
    email: str
    hashed_password: str
    created_at: datetime = datetime.utcnow()
