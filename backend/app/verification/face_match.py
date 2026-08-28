"""
Face verification pipeline — multi-level detection and embedding.

Level 1 (preferred):
  - RetinaFace detection + ArcFace embedding (insightface / buffalo_l)
  - Cosine similarity scoring with configurable threshold

Level 2 (fallback):
  - MTCNN face detection (facenet-pytorch)
  - ArcFace embedding (InceptionResnetV1 pretrained on VGGFace2)

Level 3 (fallback):
  - face_recognition library (HOG detector, ResNet-34 embedding)

Level 4 (safe fallback):
  - Returns conservative score 0.0 when no library available

Also provides liveness detection stub (motion/blink analysis).
"""
import logging
from typing import Dict, Optional, Tuple

import numpy as np

logger = logging.getLogger("smartid")

# ---------------------------------------------------------------------------
# Attempt Level 1: RetinaFace + ArcFace (insightface)
# ---------------------------------------------------------------------------
_INSIGHTFACE_AVAILABLE = False
_insightface_app = None

try:
    from insightface.app import FaceAnalysis

    _insightface_app = FaceAnalysis(name="buffalo_l", providers=["CPUExecutionProvider"])
    _insightface_app.prepare(ctx_id=0, det_size=(640, 640))
    _INSIGHTFACE_AVAILABLE = True
    logger.info("insightface ArcFace loaded (buffalo_l)")
except Exception as e:
    logger.info("insightface not available (%s) – will try MTCNN/ArcFace", e)

# ---------------------------------------------------------------------------
# Attempt Level 2: MTCNN + ArcFace (facenet-pytorch)
# ---------------------------------------------------------------------------
_MTCNN_AVAILABLE = False
_ARCFACE_AVAILABLE = False
_mtcnn = None
_arcface_model = None

try:
    from facenet_pytorch import MTCNN, InceptionResnetV1
    import torch

    _MTCNN_AVAILABLE = True
    _ARCFACE_AVAILABLE = True
    _device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    _mtcnn = MTCNN(keep_all=True, device=_device)
    _arcface_model = InceptionResnetV1(pretrained="vggface2").eval().to(_device)
    logger.info("MTCNN + ArcFace loaded on %s", _device)
except Exception as e:
    logger.info("facenet-pytorch not available (%s) – will try face_recognition", e)

# ---------------------------------------------------------------------------
# Attempt Level 3: face_recognition
# ---------------------------------------------------------------------------
_FACE_REC_AVAILABLE = False
try:
    import face_recognition

    _FACE_REC_AVAILABLE = True
except Exception:
    pass

# ---------------------------------------------------------------------------
# Embedding helpers
# ---------------------------------------------------------------------------
_EMBEDDING_DIM = 512


def _get_embedding_insightface(image_path: str) -> Tuple[Optional[np.ndarray], Dict]:
    """InsightFace RetinaFace detect + ArcFace embed. Returns (embedding, details)."""
    try:
        from PIL import Image

        pil_img = Image.open(image_path).convert("RGB")
        img_bgr = np.array(pil_img)[:, :, ::-1]

        faces = _insightface_app.get(img_bgr)
        if not faces:
            return None, {"num_faces": 0, "note": "no face detected by RetinaFace"}

        embedding = faces[0].embedding
        return embedding, {
            "num_faces": len(faces),
            "face_detection": "retinaface",
            "embedding_model": "arcface_insightface",
        }
    except Exception as e:
        logger.warning("InsightFace embedding failed: %s", e)
        return None, {"num_faces": 0, "note": f"error: {e}"}


def _get_embedding_mtcnn_arcface(image_path: str) -> Tuple[Optional[np.ndarray], Dict]:
    """MTCNN detect + ArcFace embed. Returns (embedding, details)."""
    try:
        from PIL import Image
        import torch

        img = Image.open(image_path).convert("RGB")
        boxes, probs = _mtcnn.detect(img)
        if boxes is None or len(boxes) == 0:
            return None, {"num_faces": 0, "note": "no face detected by MTCNN"}

        faces = []
        for box in boxes:
            face = img.crop((max(0, int(box[0])), max(0, int(box[1])), int(box[2]), int(box[3])))
            face = face.resize((160, 160))
            faces.append(face)

        if not faces:
            return None, {"num_faces": 0, "note": "face crop failed"}

        face_tensor = torch.stack([_mtcnn(face) for face in faces]).to(_device)
        with torch.no_grad():
            embedding = _arcface_model(face_tensor).cpu().numpy()[0]

        return embedding, {
            "num_faces": len(boxes),
            "face_detection": "mtcnn",
            "embedding_model": "arcface",
        }
    except Exception as e:
        logger.warning("MTCNN+ArcFace embedding failed: %s", e)
        return None, {"num_faces": 0, "note": f"error: {e}"}


def _get_embedding_face_rec(image_path: str) -> Tuple[Optional[np.ndarray], Dict]:
    """face_recognition embedding. Returns (encoding, details)."""
    try:
        img = face_recognition.load_image_file(image_path)
        encodings = face_recognition.face_encodings(img)
        if not encodings:
            return None, {"num_faces": 0, "note": "no face detected by face_recognition"}
        return encodings[0], {
            "num_faces": len(encodings),
            "face_detection": "hog",
            "embedding_model": "face_recognition",
        }
    except Exception as e:
        logger.warning("face_recognition embedding failed: %s", e)
        return None, {"num_faces": 0, "note": f"error: {e}"}


# ---------------------------------------------------------------------------
# Liveness detection stub
# ---------------------------------------------------------------------------
def _liveness_check(image_path: str) -> Dict:
    """
    Liveness / anti-spoofing stub.
    Real implementation would analyse eye-blink patterns, texture depth, or
    use a CNN spoof detector. Here we return a neutral score.
    """
    return {"liveness_score": 0.8, "liveness_note": "stub – not implemented"}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
# Default threshold from report: FAR < 0.1% at 0.45
DEFAULT_THRESHOLD = 0.45


def run_face_match(id_image_path: str, selfie_path: str, threshold: float = DEFAULT_THRESHOLD) -> Dict:
    """
    Compare face in ID image with selfie.

    Pipeline:
      1. Detect faces and compute embeddings
         (insightface ArcFace preferred, then MTCNN+ArcFace, then face_recognition)
      2. Compute cosine similarity
      3. Liveness check on selfie
      4. Return combined score with details

    Returns:
      {
        "face_score": float (0..1, higher = more likely same person),
        "face_details": { ... },
        "liveness": { ... },
        "is_match": bool,
        "threshold_used": float,
        "note": "..."
      }
    """
    # ---- Embeddings ----
    _using_arcface = False

    if _INSIGHTFACE_AVAILABLE:
        id_emb, id_details = _get_embedding_insightface(id_image_path)
        selfie_emb, selfie_details = _get_embedding_insightface(selfie_path)
        method = "insightface_arcface"
        _using_arcface = True
    elif _MTCNN_AVAILABLE and _ARCFACE_AVAILABLE:
        id_emb, id_details = _get_embedding_mtcnn_arcface(id_image_path)
        selfie_emb, selfie_details = _get_embedding_mtcnn_arcface(selfie_path)
        method = "mtcnn_arcface"
        _using_arcface = True
    elif _FACE_REC_AVAILABLE:
        id_emb, id_details = _get_embedding_face_rec(id_image_path)
        selfie_emb, selfie_details = _get_embedding_face_rec(selfie_path)
        method = "face_recognition"
    else:
        return {
            "face_score": 0.0,
            "face_details": {},
            "liveness": {"liveness_score": 0.0},
            "is_match": False,
            "threshold_used": threshold,
            "note": "no face library available (install insightface, facenet-pytorch, or face_recognition)",
        }

    # ---- Check detection ----
    if id_emb is None or selfie_emb is None:
        return {
            "face_score": 0.0,
            "face_details": {"id": id_details, "selfie": selfie_details},
            "liveness": {"liveness_score": 0.0},
            "is_match": False,
            "threshold_used": threshold,
            "note": "face not detected in one or both images",
        }

    # ---- Cosine similarity ----
    id_norm = id_emb / (np.linalg.norm(id_emb) + 1e-12)
    selfie_norm = selfie_emb / (np.linalg.norm(selfie_emb) + 1e-12)
    cosine_sim = float(np.dot(id_norm, selfie_norm))

    # ArcFace threshold is on raw cosine similarity (range -1..1)
    # Map to 0..1 space for human-readable score
    if _using_arcface:
        scaled_threshold = (threshold + 1.0) / 2.0
        face_score = max(0.0, min(1.0, (cosine_sim + 1.0) / 2.0))
    else:
        scaled_threshold = threshold
        face_score = max(0.0, min(1.0, cosine_sim))

    is_match = face_score >= scaled_threshold

    # ---- Liveness ----
    liveness = _liveness_check(selfie_path)

    adjusted_score = face_score * liveness.get("liveness_score", 0.8)

    details = {
        "id": id_details,
        "selfie": selfie_details,
        "method": method,
        "cosine_similarity": round(cosine_sim, 4),
        "adjusted_score": round(adjusted_score, 4),
    }

    return {
        "face_score": round(face_score, 4),
        "adjusted_face_score": round(adjusted_score, 4),
        "face_details": details,
        "liveness": liveness,
        "is_match": is_match,
        "threshold_used": threshold,
        "note": "",
    }
