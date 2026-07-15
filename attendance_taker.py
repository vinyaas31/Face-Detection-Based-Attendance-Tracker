"""
Face Attendance Taker — Modernized (InsightFace)

Real-time face recognition via webcam.
Identified faces are marked present in MySQL (once per day).

Key changes vs original:
  - dlib → InsightFace (RetinaFace detector + ArcFace recogniser)
  - Similarity metric: cosine similarity (≥0.5 = match) instead of euclidean
  - mysql.connector → SQLAlchemy 2.x
  - winsound → pygame beep + terminal bell fallback
  - Named constants, type hints, PEP-8
"""

import cv2
import numpy as np
import os
import pandas as pd
import time
import logging
import datetime

from sqlalchemy import text
from db_config import get_engine
from face_engine import get_app, cosine_similarity

# ── Constants ─────────────────────────────────────────────────────────────────
FEATURES_CSV       = "data/features_all.csv"
SIMILARITY_THRESHOLD = 0.50      # cosine sim ≥ 0.50 → recognised
RECLASSIFY_INTERVAL  = 10        # frames before forcing re-identification


# ── Audio ─────────────────────────────────────────────────────────────────────

def _beep():
    try:
        import winsound
        winsound.Beep(1000, 300)  # frequency=1000Hz, duration=300ms
        return
    except Exception:
        pass
    try:
        import pygame
        pygame.mixer.init(frequency=44100, size=-16, channels=1, buffer=512)
        t = np.linspace(0, 0.3, int(44100 * 0.3), endpoint=False)
        wave = (32767 * np.sin(2 * np.pi * 1000 * t)).astype(np.int16)
        pygame.sndarray.make_sound(wave).play()
        pygame.time.wait(300)
    except Exception:
        pass
    print('\a', end='', flush=True)


# ── Database ──────────────────────────────────────────────────────────────────

def _mark_attendance(name: str) -> None:
    today = datetime.date.today().isoformat()
    engine = get_engine()
    with engine.begin() as conn:
        if conn.execute(
            text("SELECT 1 FROM attendance WHERE name=:n AND date=:d"),
            {"n": name, "d": today}
        ).fetchone():
            return   # already marked today

        row = conn.execute(
            text("SELECT roll_no FROM studentdetails WHERE name=:n"), {"n": name}
        ).fetchone()
        if not row:
            logging.warning("No roll_no for '%s'", name)
            return

        now_time = datetime.datetime.now().strftime('%H:%M:%S')
        conn.execute(
            text("INSERT INTO attendance (name,time,date,roll_no) VALUES (:n,:t,:d,:r)"),
            {"n": name, "t": now_time, "d": today, "r": row[0]}
        )
    logging.info("%s marked present at %s", name, now_time)
    _beep()


# ── Recognizer ────────────────────────────────────────────────────────────────

class FaceRecognizer:
    def __init__(self):
        self.font = cv2.FONT_ITALIC

        # Known-face database (loaded from CSV)
        self.known_embeddings: list[np.ndarray] = []
        self.known_names:      list[str]        = []

        # Per-frame tracking state
        self.last_face_names:        list[str] = []
        self.current_face_names:     list[str] = []
        self.last_face_centroids:    list       = []
        self.current_face_centroids: list       = []
        self.last_face_cnt     = 0
        self.current_face_cnt  = 0
        self.current_positions: list = []
        self.reclassify_cnt    = 0

        # FPS
        self.fps = 0.0
        self.fps_show = 0.0
        self.frame_start_time = time.time()
        self.start_time       = time.time()

    # ── Load CSV ──────────────────────────────────────────────────────────────

    def load_face_database(self) -> bool:
        if not os.path.exists(FEATURES_CSV):
            logging.warning("'%s' not found — register students first.", FEATURES_CSV)
            return False

        df = pd.read_csv(FEATURES_CSV, header=None)
        for i in range(len(df)):
            name = df.iloc[i][0]
            emb  = np.array(
                [float(v) if str(v) != '' else 0.0 for v in df.iloc[i][1:]],
                dtype=float
            )
            self.known_names.append(name)
            self.known_embeddings.append(emb)

        logging.info("Loaded %d known faces", len(self.known_names))
        return True

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _update_fps(self):
        now = time.time()
        if int(self.start_time) != int(now):
            self.fps_show = self.fps
            self.start_time = now
        elapsed = now - self.frame_start_time
        self.fps = 1.0 / elapsed if elapsed > 0 else 0.0
        self.frame_start_time = now

    @staticmethod
    def _dist(a, b) -> float:
        return float(np.linalg.norm(np.array(a) - np.array(b)))

    def _centroid_tracker(self):
        """Reuse last-frame names by nearest centroid."""
        for i, cur in enumerate(self.current_face_centroids):
            dists = [self._dist(cur, last) for last in self.last_face_centroids]
            self.current_face_names[i] = self.last_face_names[dists.index(min(dists))]

    def _identify(self, embedding: np.ndarray) -> str:
        """Return best matching name or 'unknown'."""
        if not self.known_embeddings:
            return 'unknown'
        sims = [cosine_similarity(embedding, k) for k in self.known_embeddings]
        best = int(np.argmax(sims))
        return self.known_names[best] if sims[best] >= SIMILARITY_THRESHOLD else 'unknown'

    # ── Main loop ─────────────────────────────────────────────────────────────

    def process(self, cap: cv2.VideoCapture):
        if not self.load_face_database():
            return

        fa = get_app()   # InsightFace analyser

        while cap.isOpened():
            ok, frame = cap.read()
            if not ok:
                break
            if cv2.waitKey(1) == ord('q'):
                break

            faces = fa.get(frame)   # list of Face objects

            self.last_face_cnt       = self.current_face_cnt
            self.current_face_cnt    = len(faces)
            self.last_face_names     = self.current_face_names[:]
            self.last_face_centroids = self.current_face_centroids[:]
            self.current_face_centroids = []

            for face in faces:
                x1, y1, x2, y2 = face.bbox.astype(int)
                cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
                self.current_face_centroids.append([cx, cy])
                cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 255, 255), 2)

            if (self.current_face_cnt == self.last_face_cnt
                    and self.reclassify_cnt != RECLASSIFY_INTERVAL):
                # ── Scene 1: count unchanged ───────────────────────────
                self.current_positions = []
                if 'unknown' in self.current_face_names:
                    self.reclassify_cnt += 1

                for face in faces:
                    x1, y1, x2, y2 = face.bbox.astype(int)
                    self.current_positions.append((x1, int(y2 + (y2 - y1) / 4)))

                if self.current_face_cnt != 1:
                    self._centroid_tracker()

            else:
                # ── Scene 2: count changed, re-identify ────────────────
                self.current_positions = []
                self.current_face_names = []
                self.reclassify_cnt = 0

                for face in faces:
                    x1, y1, x2, y2 = face.bbox.astype(int)
                    self.current_positions.append((x1, int(y2 + (y2 - y1) / 4)))

                    name = self._identify(face.normed_embedding)
                    self.current_face_names.append(name)
                    if name != 'unknown':
                        _mark_attendance(name)

            # Draw names
            for i, pos in enumerate(self.current_positions):
                label = self.current_face_names[i] if i < len(self.current_face_names) else ''
                cv2.putText(frame, label, pos,
                            self.font, 0.8, (0, 255, 255), 1, cv2.LINE_AA)

            cv2.putText(frame, "Q: Quit", (20, 450),
                        self.font, 0.8, (255, 255, 255), 1, cv2.LINE_AA)
            self._update_fps()
            cv2.imshow("camera", frame)

    def run(self):
        cap = cv2.VideoCapture(0)
        self.process(cap)
        cap.release()
        cv2.destroyAllWindows()


def main():
    logging.basicConfig(level=logging.INFO)
    FaceRecognizer().run()


if __name__ == '__main__':
    main()
