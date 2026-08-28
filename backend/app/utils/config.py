# backend/utils/config.py
"""
Configuration constants and helper getters.
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_DIR = os.path.join(ROOT, "..", "models")
DATA_DIR = os.path.join(ROOT, "..", "data")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploaded")

def get_models_dir():
    os.makedirs(MODELS_DIR, exist_ok=True)
    return MODELS_DIR
