"""
AES-256 encryption/decryption for data at rest.

Uses cryptography library (Fernet) which provides authenticated encryption.
Key derived from SECRET_KEY via PBKDF2.
"""
import base64
import os
import logging
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

logger = logging.getLogger("smartid")

_SALT = b"smartid-verification-salt-2024"  # fixed salt for deterministic key derivation
_CACHE = {}


def _get_cipher(secret_key: str) -> Fernet:
    """Derive a Fernet cipher from the secret key."""
    if secret_key in _CACHE:
        return _CACHE[secret_key]
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=_SALT, iterations=100000)
    key = base64.urlsafe_b64encode(kdf.derive(secret_key.encode()))
    cipher = Fernet(key)
    _CACHE[secret_key] = cipher
    return cipher


def encrypt_file(input_path: str, output_path: str = None, secret_key: str = None) -> str:
    """
    Encrypt a file with AES-256.
    Returns path to encrypted file.
    """
    if secret_key is None:
        from app.config import settings
        secret_key = settings.SECRET_KEY
    cipher = _get_cipher(secret_key)
    with open(input_path, "rb") as f:
        data = f.read()
    encrypted = cipher.encrypt(data)
    out = output_path or input_path + ".enc"
    with open(out, "wb") as f:
        f.write(encrypted)
    logger.info("Encrypted %s -> %s", input_path, out)
    return out


def decrypt_file(input_path: str, output_path: str = None, secret_key: str = None) -> str:
    """
    Decrypt a file that was encrypted with encrypt_file.
    Returns path to decrypted file.
    """
    if secret_key is None:
        from app.config import settings
        secret_key = settings.SECRET_KEY
    cipher = _get_cipher(secret_key)
    with open(input_path, "rb") as f:
        data = f.read()
    decrypted = cipher.decrypt(data)
    out = output_path or input_path.replace(".enc", ".dec")
    with open(out, "wb") as f:
        f.write(decrypted)
    logger.info("Decrypted %s -> %s", input_path, out)
    return out


def encrypt_bytes(data: bytes, secret_key: str = None) -> bytes:
    """Encrypt raw bytes."""
    if secret_key is None:
        from app.config import settings
        secret_key = settings.SECRET_KEY
    cipher = _get_cipher(secret_key)
    return cipher.encrypt(data)


def decrypt_bytes(data: bytes, secret_key: str = None) -> bytes:
    """Decrypt raw bytes."""
    if secret_key is None:
        from app.config import settings
        secret_key = settings.SECRET_KEY
    cipher = _get_cipher(secret_key)
    return cipher.decrypt(data)
