"""
Feature Extraction to CSV — Modernized (InsightFace)

Walks data/data_faces_from_camera/<person_*>/ folders,
computes the mean 512-D ArcFace embedding per person,
and writes data/features_all.csv.
"""

import os
import csv
import logging
import numpy as np
import cv2
from pathlib import Path

from face_engine import get_app

FACES_DIR  = Path("data/data_faces_from_camera")
OUTPUT_CSV = Path("data/features_all.csv")


def get_512d_embedding(img_path: str) -> np.ndarray | None:
    """Return 512-D ArcFace embedding for the largest face in image, or None."""
    img = cv2.imread(img_path)
    if img is None:
        logging.warning("Could not read: %s", img_path)
        return None

    faces = get_app().get(img)
    if not faces:
        logging.warning("No face detected in: %s", img_path)
        return None

    # Pick the largest face by bounding-box area
    face = max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
    return face.normed_embedding   # unit-norm 512-D vector


def mean_embedding_for_person(face_dir: str) -> np.ndarray:
    """Average 512-D embedding across all face images in *face_dir*."""
    images = [
        f for f in os.listdir(face_dir)
        if f.lower().endswith(('.jpg', '.jpeg', '.png'))
    ]
    embeddings = []
    for img_file in images:
        emb = get_512d_embedding(os.path.join(face_dir, img_file))
        if emb is not None:
            embeddings.append(emb)

    if embeddings:
        mean = np.mean(embeddings, axis=0)
        norm = np.linalg.norm(mean)
        return mean / norm if norm else mean    # keep unit-norm
    return np.zeros(512, dtype=float)


def main():
    logging.basicConfig(level=logging.INFO)

    if not FACES_DIR.exists():
        logging.error("Faces directory not found: %s", FACES_DIR)
        return

    persons = sorted(p for p in FACES_DIR.iterdir() if p.is_dir())
    if not persons:
        logging.warning("No person folders in %s", FACES_DIR)
        return

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_CSV, "w", newline="") as f:
        writer = csv.writer(f)
        for person_path in persons:
            logging.info("Processing: %s", person_path.name)
            emb = mean_embedding_for_person(str(person_path))

            # Folder format: person_<roll>_<name>
            parts = person_path.name.split('_', 2)
            display_name = parts[2] if len(parts) == 3 else person_path.name

            writer.writerow([display_name] + emb.tolist())

    logging.info("Features saved to: %s (%d people)", OUTPUT_CSV, len(persons))


if __name__ == '__main__':
    main()
