"""MediaPipe face + hand landmarker loader.

Downloads model files on first run into ~/Library/Application Support/
handsfree-menubar/models/. Keeps state in plain objects for easy testing.
"""
from __future__ import annotations

import urllib.request
from pathlib import Path

from mediapipe import Image, ImageFormat
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision

MODELS_DIR = Path.home() / (
    "Library/Application Support/handsfree-menubar/models"
)

FACE_URL = (
    "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
    "face_landmarker/float16/latest/face_landmarker.task"
)
HAND_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/latest/hand_landmarker.task"
)


def _ensure(url: str, path: Path) -> Path:
    if path.exists():
        return path
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[detection] downloading {path.name}...", flush=True)
    urllib.request.urlretrieve(url, path)
    return path


def load_face() -> mp_vision.FaceLandmarker:
    p = _ensure(FACE_URL, MODELS_DIR / "face_landmarker.task")
    opts = mp_vision.FaceLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=str(p)),
        output_face_blendshapes=True,
        output_facial_transformation_matrixes=False,
        num_faces=1,
        running_mode=mp_vision.RunningMode.VIDEO,
    )
    return mp_vision.FaceLandmarker.create_from_options(opts)


def load_hand() -> mp_vision.HandLandmarker:
    p = _ensure(HAND_URL, MODELS_DIR / "hand_landmarker.task")
    opts = mp_vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=str(p)),
        num_hands=1,
        running_mode=mp_vision.RunningMode.VIDEO,
    )
    return mp_vision.HandLandmarker.create_from_options(opts)


def to_mp_image(rgb_array):
    return Image(image_format=ImageFormat.SRGB, data=rgb_array)
