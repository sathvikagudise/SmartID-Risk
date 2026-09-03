"""
Verification endpoints:
- POST /verify/upload -> saves files and returns request_id
- POST /verify/run -> runs pipeline for request_id or direct multipart
- GET /verify/report/{request_id} -> returns stored JSON and DB row
- GET /verify/heatmap/{request_id} -> returns forgery heatmap base64
- GET /verify/history -> returns paginated verification history for current user
"""
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException, Query
from typing import Optional
import uuid
import json
import os
from app.utils.file_ops import save_upload
from app.verification.ocr_extract import extract_ocr
from app.verification.face_match import run_face_match
from app.verification.forgery_detection import analyze_image_forgery
from app.verification.explainability import create_explainability, generate_heatmap, generate_attention_map
from app.db.connection import get_engine
from sqlalchemy import text
from app.config import settings
from app.auth.utils import get_current_user
import logging

logger = logging.getLogger("smartid")
router = APIRouter()


def _safe_float(value, default=0.0):
    """Coerce a pipeline value to float, or `default` when not numeric.

    Booleans count as non-numeric so a stray ``True`` never inflates a score.
    NaN/Inf pass through unchanged (pre-existing legacy behavior).
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return float(value)


def _sanitize_legacy(result, numeric_keys=(), dict_keys=(), str_keys=()):
    """Normalize a pipeline result for the LEGACY score/explainability path only.

    The risk engine consumes the raw results BEFORE this runs, so malformed
    evidence still resolves to UNKNOWN/FAILED/INSUFFICIENT_EVIDENCE and can
    never become LOW. Here a non-dict becomes ``{}`` so the existing
    missing-key defaults apply, and wrong-typed inner values are coerced to
    safe types so the legacy arithmetic/explainability cannot crash.
    """
    if not isinstance(result, dict):
        return {}
    out = dict(result)
    for key in numeric_keys:
        out[key] = _safe_float(out.get(key))
    for key in dict_keys:
        if not isinstance(out.get(key), dict):
            out[key] = {}
    for key in str_keys:
        value = out.get(key)
        out[key] = value if isinstance(value, str) else ""
    return out


def _persist_verification(user_id: int, status: str, score: float, face_score: float, forgery_score: float, ocr_result: dict, reasons: dict, report_path: str):
    engine = get_engine()
    with engine.connect() as conn:
        res = conn.execute(text("""
            INSERT INTO verifications (user_id, status, score, face_score, forgery_score, ocr_text, reasons_json, report_path)
            VALUES (:user_id, :status, :score, :face_score, :forgery_score, :ocr_text, :reasons_json, :report_path)
        """), {
            "user_id": user_id,
            "status": status,
            "score": score,
            "face_score": float(face_score),
            "forgery_score": float(forgery_score),
            "ocr_text": ocr_result.get("raw_text", ""),
            "reasons_json": json.dumps(reasons),
            "report_path": report_path
        })
        conn.commit()
        return res.lastrowid if hasattr(res, "lastrowid") else None


@router.post("/upload")
async def upload_files(id_image: UploadFile = File(...), selfie: UploadFile = File(...), current_user=Depends(get_current_user)):
    req_id = str(uuid.uuid4())
    base_dir = os.path.join(settings.UPLOAD_DIR, str(current_user["id"]), req_id)
    os.makedirs(base_dir, exist_ok=True)
    id_path = save_upload(id_image, base_dir, "id_image")
    selfie_path = save_upload(selfie, base_dir, "selfie")
    meta = {"id_path": id_path, "selfie_path": selfie_path, "user_id": current_user["id"], "req_id": req_id}
    meta_path = os.path.join(base_dir, "meta.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f)
    return {"request_id": req_id, "meta": meta}


@router.post("/run")
async def run_verification(request_id: Optional[str] = Form(None), id_image: Optional[UploadFile] = File(None), selfie: Optional[UploadFile] = File(None), current_user=Depends(get_current_user)):
    """Run verification pipeline: OCR -> Forgery -> Face -> Explainability -> Heatmap -> Report."""
    base_dir = None
    if request_id:
        base_dir = os.path.join(settings.UPLOAD_DIR, str(current_user["id"]), request_id)
        meta_path = os.path.join(base_dir, "meta.json")
        if not os.path.exists(meta_path):
            raise HTTPException(status_code=404, detail="request_id not found")
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
        id_path = meta["id_path"]
        selfie_path = meta["selfie_path"]
    else:
        if not (id_image and selfie):
            raise HTTPException(status_code=400, detail="Must provide request_id or both files")
        req_id = str(uuid.uuid4())
        base_dir = os.path.join(settings.UPLOAD_DIR, str(current_user["id"]), req_id)
        os.makedirs(base_dir, exist_ok=True)
        id_path = save_upload(id_image, base_dir, "id_image")
        selfie_path = save_upload(selfie, base_dir, "selfie")

    # Pipeline
    ocr_result = extract_ocr(id_path)
    forgery_result = analyze_image_forgery(id_path)
    face_result = run_face_match(id_path, selfie_path)

    # Risk engine (additive, non-fatal): never alters the legacy decision below.
    try:
        from app.risk_engine.engine import build_risk_decision
        risk = build_risk_decision(face_result, forgery_result, ocr_result).to_dict()
    except Exception:
        logger.exception("Risk engine failed (non-fatal); risk block omitted")
        risk = None

    # Sanitize for the legacy path AFTER the risk engine has consumed the raw
    # results. Wrong-typed/non-dict pipeline output must not crash the legacy
    # score/explainability path below, and must never surface as LOW (the risk
    # block above already resolved it to UNKNOWN/FAILED -> INSUFFICIENT_EVIDENCE).
    face_result = _sanitize_legacy(face_result, numeric_keys=("face_score",))
    forgery_result = _sanitize_legacy(forgery_result, numeric_keys=("forgery_score",))
    ocr_result = _sanitize_legacy(
        ocr_result,
        numeric_keys=("avg_confidence",),
        dict_keys=("fields",),
        str_keys=("raw_text",),
    )

    # Combine scores
    face_score = face_result.get("face_score", 0.0)
    forgery_score = forgery_result.get("forgery_score", 0.0)
    forgery_trust = max(0.0, 1.0 - forgery_score)
    ocr_conf = ocr_result.get("avg_confidence", 0.0)
    final_score = round((face_score * 0.45) + (forgery_trust * 0.35) + (ocr_conf * 0.2), 4)
    status = "verified" if final_score >= 0.6 and forgery_score < 0.6 else "rejected"
    reasons = create_explainability(face_result, forgery_result, ocr_result, final_score, status)

    # Heatmap & Attention
    model_path = os.path.join(os.path.dirname(__file__), "..", "..", "..", "models", "forgery_model.pkl")
    heatmap = generate_heatmap(id_path, model_path)
    attention_map = generate_attention_map(id_path, model_path)

    # Build report
    report = {
        "request_id": request_id or req_id,
        "user_id": current_user["id"],
        "status": status,
        "score": final_score,
        "face": face_result,
        "forgery": forgery_result,
        "ocr": ocr_result,
        "reasons": reasons,
        "risk": risk,
        "heatmap": heatmap,
        "attention_map": attention_map,
    }
    reports_dir = os.path.join(settings.REPORTS_DIR, str(current_user["id"]))
    os.makedirs(reports_dir, exist_ok=True)
    report_path = os.path.join(reports_dir, f"{report['request_id']}.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    db_id = _persist_verification(current_user["id"], status, final_score, face_score, forgery_score, ocr_result, reasons, report_path)
    return {"request_id": report["request_id"], "db_id": db_id, "report_path": report_path, "report": report}


@router.get("/report/{request_id}")
def get_report(request_id: str, current_user=Depends(get_current_user)):
    reports_dir = os.path.join(settings.REPORTS_DIR, str(current_user["id"]))
    report_path = os.path.join(reports_dir, f"{request_id}.json")
    if not os.path.exists(report_path):
        raise HTTPException(status_code=404, detail="report not found")
    with open(report_path, "r", encoding="utf-8") as f:
        report = json.load(f)
    engine = get_engine()
    with engine.connect() as conn:
        row = conn.execute(text("SELECT id, status, score, face_score, forgery_score, created_at FROM verifications WHERE report_path=:rp"),
                           {"rp": report_path}).fetchone()
        db_row = None
        if row:
            db_row = {"id": row[0], "status": row[1], "score": float(row[2]), "face_score": float(row[3]), "forgery_score": float(row[4]), "created_at": str(row[5])}
    return {"report": report, "db": db_row}


@router.get("/heatmap/{request_id}")
def get_heatmap(request_id: str, current_user=Depends(get_current_user)):
    """Return stored heatmap for a given verification request."""
    reports_dir = os.path.join(settings.REPORTS_DIR, str(current_user["id"]))
    report_path = os.path.join(reports_dir, f"{request_id}.json")
    if not os.path.exists(report_path):
        raise HTTPException(status_code=404, detail="report not found")
    with open(report_path, "r", encoding="utf-8") as f:
        report = json.load(f)
    heatmap = report.get("heatmap", {})
    if not heatmap:
        raise HTTPException(status_code=404, detail="heatmap not available")
    return heatmap


@router.get("/history")
def get_history(page: int = Query(1, ge=1), per_page: int = Query(20, ge=1, le=100), current_user=Depends(get_current_user)):
    """Paginated verification history for the current user."""
    engine = get_engine()
    offset = (page - 1) * per_page
    with engine.connect() as conn:
        total = conn.execute(text("SELECT COUNT(*) FROM verifications WHERE user_id=:uid"), {"uid": current_user["id"]}).scalar()
        rows = conn.execute(
            text("SELECT id AS request_id, status, score, created_at FROM verifications WHERE user_id=:uid ORDER BY created_at DESC LIMIT :lim OFFSET :off"),
            {"uid": current_user["id"], "lim": per_page, "off": offset},
        ).fetchall()
    items = []
    for row in rows:
        items.append({
            "id": row[0],
            "request_id": row[0],
            "status": row[1],
            "score": float(row[2]) if row[2] else 0.0,
            "created_at": str(row[3]),
        })
    return {"items": items, "total": total, "page": page, "per_page": per_page}
