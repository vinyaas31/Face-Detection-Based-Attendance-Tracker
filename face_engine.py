"""
face_engine.py — shared InsightFace wrapper
All modules import get_app() from here; the model is loaded only once.

InsightFace replaces dlib entirely:
  - Detection  : RetinaFace (ONNX, CPU)
  - Recognition : ArcFace   (ONNX, CPU, 512-D embeddings)

Model files are downloaded automatically on first run to ~/.insightface/
"""

import insightface
from insightface.app import FaceAnalysis
import numpy as np

_app = None


def get_app() -> FaceAnalysis:
    """Return a singleton FaceAnalysis instance (loads models once)."""
    global _app
    if _app is None:
        _app = FaceAnalysis(
            name="buffalo_sc",          # lightweight: detector + recogniser
            providers=["CPUExecutionProvider"]
        )
        _app.prepare(ctx_id=0, det_size=(640, 640))
    return _app


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Return cosine similarity in [0, 1] — higher means more similar."""
    a, b = np.array(a, dtype=float), np.array(b, dtype=float)
    denom = np.linalg.norm(a) * np.linalg.norm(b)
    return float(np.dot(a, b) / denom) if denom else 0.0
