"""Optional local GPU Vision-Language Model (VLM) study checker via Ollama."""

from __future__ import annotations

import base64
import json
import urllib.error
import urllib.request

import cv2
import numpy as np

VLM_PROMPT = (
    "You are monitoring a student's study desk webcam. "
    "Is the person actively studying, reading, or working at the desk "
    "(and NOT holding/looking at a smartphone, sleeping, or absent)? "
    "Reply with ONLY 'YES: <short reason>' or 'NO: <short reason>'."
)


def parse_vlm_response(text: str) -> tuple[bool, str]:
    """Parse a VLM 'YES: ...' / 'NO: ...' reply into (is_studying, reason)."""
    cleaned = text.strip()
    upper = cleaned.upper()
    if upper.startswith("NO"):
        detail = cleaned.split(":", 1)[1].strip() if ":" in cleaned else "Distracted (VLM)"
        return False, f"VLM: {detail}"
    if upper.startswith("YES"):
        detail = cleaned.split(":", 1)[1].strip() if ":" in cleaned else "Studying (VLM)"
        return True, f"VLM: {detail}"
    # Ambiguous reply -> do not falsely pause
    return True, f"VLM: {cleaned[:40]}" if cleaned else "VLM: OK"


def check_frame_with_ollama(
    frame_bgr: np.ndarray,
    model: str = "moondream",
    endpoint: str = "http://localhost:11434/api/generate",
    timeout_seconds: float = 4.0,
) -> tuple[bool, str] | None:
    """Send a downscaled JPEG frame to local Ollama; returns None if unreachable."""
    h, w = frame_bgr.shape[:2]
    if w > 384:
        scale = 384.0 / w
        small = cv2.resize(frame_bgr, (384, max(1, int(h * scale))))
    else:
        small = frame_bgr

    ok, buf = cv2.imencode(".jpg", small, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
    if not ok:
        return None

    img_b64 = base64.b64encode(buf.tobytes()).decode("ascii")
    payload = json.dumps(
        {
            "model": model,
            "prompt": VLM_PROMPT,
            "images": [img_b64],
            "stream": False,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        endpoint,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return parse_vlm_response(str(data.get("response", "")))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return None
