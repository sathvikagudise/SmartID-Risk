"""
Verification record model (dataclass) - mirrors DB schema.
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

@dataclass
class VerificationRecord:
    id: int
    user_id: int
    created_at: datetime
    status: str
    score: float
    face_score: float
    forgery_score: float
    ocr_text: Optional[str]
    reasons_json: Optional[str]
    report_path: Optional[str]
