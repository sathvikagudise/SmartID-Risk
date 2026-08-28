"""
Configure logging with rotating file handler, console output, and PII redaction filter.
"""
import logging
from logging.handlers import RotatingFileHandler
import os
from app.utils.privacy import redact_log_message

LOG_DIR = "./logs"
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "smartid.log")


class PIIRedactFilter(logging.Filter):
    """Filter that redacts PII from log records."""

    def filter(self, record):
        if hasattr(record, "msg") and isinstance(record.msg, str):
            record.msg = redact_log_message(record.msg)
        if hasattr(record, "args") and record.args:
            new_args = tuple(
                redact_log_message(str(a)) if isinstance(a, str) else a
                for a in record.args
            )
            record.args = new_args
        return True


def setup_logging():
    logger = logging.getLogger("smartid")
    logger.setLevel(logging.INFO)
    logger.addFilter(PIIRedactFilter())

    # console
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    formatter = logging.Formatter("[%(asctime)s] %(levelname)s - %(name)s - %(message)s")
    ch.setFormatter(formatter)
    logger.addHandler(ch)

    # rotating file
    fh = RotatingFileHandler(LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=3)
    fh.setLevel(logging.INFO)
    fh.setFormatter(formatter)
    logger.addHandler(fh)
