"""
Safely save uploads, sanitize filenames, encrypt at rest, and auto-delete.
"""
import os
import shutil
import re
from fastapi import UploadFile
from app.config import settings
from app.utils.encryption import encrypt_file
import logging
import threading
import time

logger = logging.getLogger("smartid")

_FILENAME_SANITIZE_RE = re.compile(r"[^a-zA-Z0-9_.-]")


def _sanitize_filename(filename: str) -> str:
    return _FILENAME_SANITIZE_RE.sub("_", filename)


def save_upload(upload: UploadFile, dest_dir: str, prefix: str, encrypt: bool = False) -> str:
    """
    Save UploadFile to dest_dir with sanitized name and prefix.
    If encrypt=True, also saves an encrypted copy (original kept for processing).
    Returns saved absolute path.
    """
    os.makedirs(dest_dir, exist_ok=True)
    filename = _sanitize_filename(upload.filename or "upload")
    dest_path = os.path.join(dest_dir, f"{prefix}_{filename}")
    with open(dest_path, "wb") as f:
        content = upload.file.read()
        f.write(content)
    logger.info("Saved upload to %s", dest_path)

    # Encrypt at rest if requested
    if encrypt or getattr(settings, "ENCRYPT_UPLOADS", False):
        enc_path = dest_path + ".enc"
        encrypt_file(dest_path, enc_path)
        logger.info("Encrypted copy saved to %s", enc_path)

    if settings.AUTO_DELETE_SECONDS and settings.AUTO_DELETE_SECONDS > 0:
        _schedule_delete(dest_path, settings.AUTO_DELETE_SECONDS)
    return dest_path


def _schedule_delete(path: str, seconds: int):
    def _del():
        time.sleep(seconds)
        try:
            if os.path.exists(path):
                os.remove(path)
                logger.info("Auto-deleted file %s after %s seconds", path, seconds)
            enc = path + ".enc"
            if os.path.exists(enc):
                os.remove(enc)
        except Exception as e:
            logger.exception("Auto-delete failed for %s: %s", path, e)
    t = threading.Thread(target=_del, daemon=True)
    t.start()


def safe_remove_dir(path: str):
    if os.path.exists(path):
        shutil.rmtree(path)
        logger.info("Removed directory %s", path)
