"""
Text recognition module. CRNN recognition with Tesseract fallback.

Interface:
  recognize_text(image_path, regions) -> List[Dict]  # bbox + recognised text + confidence

CRNN model (meijieru/crnn.pytorch) must be placed at models/crnn.pth.
"""

import logging
import os
import re
from typing import List, Dict, Optional

import numpy as np
import pytesseract
import torch
import torch.nn as nn
from PIL import Image

if os.name == "nt":
    possible_paths = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]
    for p in possible_paths:
        if os.path.exists(p):
            pytesseract.pytesseract.tesseract_cmd = p
            break

logger = logging.getLogger("smartid")

ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyz"
CHAR_MAP = {c: i for i, c in enumerate(ALPHABET)}
BLANK_IDX = 0  # CTC blank is at index 0 in this model; chars shifted by 1


class BidirectionalLSTM(nn.Module):
    def __init__(self, nIn: int, nHidden: int, nOut: int):
        super().__init__()
        self.rnn = nn.LSTM(nIn, nHidden, bidirectional=True)
        self.embedding = nn.Linear(nHidden * 2, nOut)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        self.rnn.flatten_parameters()
        x, _ = self.rnn(x)
        return self.embedding(x)


class CRNN(nn.Module):
    """CRNN architecture matching meijieru/crnn.pytorch."""

    def __init__(self):
        super().__init__()
        cnn = nn.Sequential()

        def _conv(i, batch_norm=False):
            n_in = 1 if i == 0 else [64, 128, 256, 256, 512, 512, 512][i - 1]
            n_out = [64, 128, 256, 256, 512, 512, 512][i]
            ks, ss, ps = [3, 3, 3, 3, 3, 3, 2][i], [1, 1, 1, 1, 1, 1, 1][i], [1, 1, 1, 1, 1, 1, 0][i]
            cnn.add_module(f"conv{i}", nn.Conv2d(n_in, n_out, ks, ss, ps))
            if batch_norm:
                cnn.add_module(f"batchnorm{i}", nn.BatchNorm2d(n_out))
            cnn.add_module(f"relu{i}", nn.ReLU(inplace=True))

        _conv(0)
        cnn.add_module("pooling0", nn.MaxPool2d(2, 2))
        _conv(1)
        cnn.add_module("pooling1", nn.MaxPool2d(2, 2))
        _conv(2, True)
        _conv(3)
        cnn.add_module("pooling2", nn.MaxPool2d((2, 2), (2, 1), (0, 1)))
        _conv(4, True)
        _conv(5)
        cnn.add_module("pooling3", nn.MaxPool2d((2, 2), (2, 1), (0, 1)))
        _conv(6, True)

        self.cnn = cnn
        self.rnn = nn.Sequential(
            BidirectionalLSTM(512, 256, 256),
            BidirectionalLSTM(256, 256, len(ALPHABET) + 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.cnn(x)
        b, c, h, w = x.size()
        assert h == 1, f"Expected h=1 after CNN, got {h}"
        x = x.squeeze(2).permute(2, 0, 1)
        return self.rnn(x)


_CRNN_AVAILABLE = False
_crnn_model: Optional[CRNN] = None
_crnn_device = torch.device("cpu")


def _load_crnn() -> bool:
    global _CRNN_AVAILABLE, _crnn_model, _crnn_device
    model_path = os.path.join(os.path.dirname(__file__), "..", "..", "..", "models", "crnn.pth")
    if not os.path.exists(model_path):
        logger.warning("CRNN model not found at %s", model_path)
        return False
    try:
        model = CRNN()
        state = torch.load(model_path, map_location="cpu", weights_only=True)
        model.load_state_dict(state)
        model.eval()
        _crnn_model = model
        _crnn_device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        _crnn_model.to(_crnn_device)
        _CRNN_AVAILABLE = True
        logger.info("CRNN loaded (device=%s)", _crnn_device)
        return True
    except Exception as e:
        logger.warning("Failed to load CRNN: %s", e)
        return False


def _preprocess_crop(crop: np.ndarray) -> torch.Tensor:
    """Resize to height 32, keep aspect ratio, width multiple of 4, normalize."""
    pil = Image.fromarray(crop).convert("L")
    h, w = pil.size[1], pil.size[0]
    target_h = 32
    scale = h / float(target_h)
    target_w = int(w / scale)
    target_w -= target_w % 4
    target_w = max(target_w, 4)
    pil = pil.resize((target_w, target_h), Image.BILINEAR)
    arr = np.array(pil, dtype=np.float32) / 255.0
    arr = (arr - 0.5) / 0.5
    return torch.from_numpy(arr).unsqueeze(0)


def _ctc_greedy_decode(output: torch.Tensor) -> str:
    """Greedy CTC decoding: blank=0, chars shifted by 1."""
    preds = output.argmax(dim=2).squeeze(1)
    chars = []
    prev = -1
    for p in preds:
        p_idx = p.item()
        if p_idx != prev and p_idx != BLANK_IDX:
            idx = p_idx - 1
            if 0 <= idx < len(ALPHABET):
                chars.append(ALPHABET[idx])
        prev = p_idx
    return "".join(chars)


def _ctc_confidence(output: torch.Tensor, text: str) -> float:
    """Estimate confidence from softmax at argmax positions (non-blank only)."""
    probs = torch.softmax(output, dim=2).squeeze(1)
    if not text or probs.size(0) == 0:
        return 0.0
    preds = output.argmax(dim=2).squeeze(1)
    char_probs = []
    for t_idx, p in enumerate(preds):
        p_idx = p.item()
        if p_idx != BLANK_IDX:
            idx = p_idx - 1
            if 0 <= idx < len(ALPHABET):
                char_probs.append(probs[t_idx, p_idx].item())
    if not char_probs:
        return 0.0
    return float(np.mean(char_probs))


def _recognize_crnn(region_crops: List[np.ndarray]) -> List[Dict]:
    if _crnn_model is None:
        return []
    results = []
    model = _crnn_model
    device = _crnn_device
    with torch.no_grad():
        for crop in region_crops:
            try:
                tensor = _preprocess_crop(crop)
                tensor = tensor.unsqueeze(0).to(device)
                output = model(tensor)
                text = _ctc_greedy_decode(output)
                conf = _ctc_confidence(output, text)
                results.append({"text": text, "confidence": round(conf, 4)})
            except Exception as e:
                logger.debug("CRNN recognition failed: %s", e)
                results.append({"text": "", "confidence": 0.0})
    return results


def _recognize_tesseract(region_crops: List[np.ndarray]) -> List[Dict]:
    results = []
    for crop in region_crops:
        try:
            pil_img = Image.fromarray(crop)
            text = pytesseract.image_to_string(pil_img, config="--psm 7").strip()
            conf_data = pytesseract.image_to_data(pil_img, output_type=pytesseract.Output.DICT)
            confs = [int(c) for c in conf_data.get("conf", []) if c and c != "-1"]
            avg_conf = float(sum(confs) / len(confs)) / 100.0 if confs else 0.0
            results.append({"text": text, "confidence": round(avg_conf, 4)})
        except Exception as e:
            logger.debug("Tesseract recognition failed: %s", e)
            results.append({"text": "", "confidence": 0.0})
    return results


def recognize_text(image_path: str, regions: List[Dict]) -> List[Dict]:
    if not regions:
        return []

    img = Image.open(image_path).convert("RGB")
    crops = []
    for r in regions:
        x1, y1, x2, y2 = r["bbox"]
        crop = np.array(img.crop((x1, y1, x2, y2)))
        crops.append(crop)

    if _CRNN_AVAILABLE:
        results = _recognize_crnn(crops)
        if not results or all(r["text"] == "" for r in results):
            results = _recognize_tesseract(crops)
    else:
        results = _recognize_tesseract(crops)

    for i, r in enumerate(regions):
        if i < len(results):
            r["text"] = results[i]["text"]
            r["confidence"] = results[i]["confidence"]
        else:
            r["text"] = ""
            r["confidence"] = 0.0
    return regions


_load_crnn()
