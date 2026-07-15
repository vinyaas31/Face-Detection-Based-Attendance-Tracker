"""
Face Register (Tkinter GUI) — Modernized (InsightFace)

Registers a new student:
  1. Saves details to MySQL
  2. Captures face photos via webcam
  3. On close, triggers features_extraction_to_csv.main()

Key changes vs original:
  - dlib → InsightFace for face detection
  - mysql.connector → SQLAlchemy 2.x
  - subprocess → direct module import
"""

import cv2
import numpy as np
import os
import time
import logging
import tkinter as tk
from tkinter import font as tkFont
from PIL import Image, ImageTk

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from db_config import get_engine
from face_engine import get_app
import features_extraction_to_csv

CLASSES = [
    "1stMCA", "2ndMCA",
    "1stMBA", "2ndMBA",
]
CAMERA_W, CAMERA_H = 640, 480
FACES_DIR = "data/data_faces_from_camera/"


class FaceRegister:
    def __init__(self):
        self.current_frame_faces_cnt = 0
        self.ss_cnt = 0
        self.face_folder_ready = False
        self.out_of_range = False
        self.current_face_dir = ""
        self.current_frame = np.zeros((CAMERA_H, CAMERA_W, 3), dtype=np.uint8)
        self.face_bbox = None   # (x1, y1, x2, y2) of current face

        # FPS
        self.fps = 0.0
        self.fps_show = 0.0
        self.frame_start_time = time.time()
        self.start_time = time.time()

        # ── Window ────────────────────────────────────────────────────────────
        self.win = tk.Tk()
        self.win.title("Face Register")
        self.win.geometry("1020x560")

        self.font_title = tkFont.Font(family='Helvetica', size=20, weight='bold')
        self.font_step  = tkFont.Font(family='Helvetica', size=15, weight='bold')

        self.label_video = tk.Label(self.win)
        self.label_video.pack(side=tk.LEFT)

        self.frame_right    = tk.Frame(self.win)
        self.label_fps      = tk.Label(self.frame_right, text="")
        self.label_face_cnt = tk.Label(self.frame_right, text="0")
        self.label_warning  = tk.Label(self.frame_right, text="", fg="red")
        self.label_log      = tk.Label(self.frame_right, text="", wraplength=320, justify=tk.LEFT)

        self.entry_rollno   = tk.Entry(self.frame_right)
        self.entry_name     = tk.Entry(self.frame_right)
        self.entry_password = tk.Entry(self.frame_right, show='*')
        self.var_class      = tk.StringVar(self.frame_right, value=CLASSES[0])

        self.cap = cv2.VideoCapture(0)

    # ── GUI ───────────────────────────────────────────────────────────────────

    def build_gui(self):
        f = self.frame_right

        tk.Label(f, text="Face Register", font=self.font_title).grid(
            row=0, column=0, columnspan=3, sticky=tk.W, padx=2, pady=20)

        tk.Label(f, text="FPS:").grid(row=1, column=0, sticky=tk.W, padx=5)
        self.label_fps.grid(row=1, column=1, sticky=tk.W)

        tk.Label(f, text="Faces in frame:").grid(row=2, column=0, sticky=tk.W, padx=5)
        self.label_face_cnt.grid(row=2, column=1, sticky=tk.W)

        self.label_warning.grid(row=3, column=0, columnspan=3, sticky=tk.W, padx=5, pady=2)

        tk.Label(f, text="Step 1: Enter Student Details",
                 font=self.font_step).grid(row=4, column=0, columnspan=3,
                                           sticky=tk.W, padx=5, pady=15)

        for row, (label, widget) in enumerate([
            ("Roll No:",  self.entry_rollno),
            ("Name:",     self.entry_name),
            ("Password:", self.entry_password),
        ], start=5):
            tk.Label(f, text=label).grid(row=row, column=0, sticky=tk.W, padx=5, pady=2)
            widget.grid(row=row, column=1, sticky=tk.W, pady=2)

        tk.Label(f, text="Class:").grid(row=8, column=0, sticky=tk.W, padx=5)
        tk.OptionMenu(f, self.var_class, *CLASSES).grid(row=8, column=1, sticky=tk.W)
        tk.Button(f, text='Save to DB', command=self._on_input,
                  bg='#4CAF50', fg='white').grid(row=8, column=2, padx=5)

        tk.Label(f, text="Step 2: Save face images",
                 font=self.font_step).grid(row=9, column=0, columnspan=3,
                                           sticky=tk.W, padx=5, pady=15)

        tk.Button(f, text='📷  Save current face',
                  command=self.save_current_face).grid(row=10, column=0,
                                                       columnspan=2, sticky=tk.W, padx=5)
        tk.Button(f, text='✔  Done',
                  command=self._close, bg='#2196F3', fg='white').grid(
                      row=10, column=2, padx=5)

        self.label_log.grid(row=11, column=0, columnspan=3, sticky=tk.W, padx=5, pady=15)
        f.pack(side=tk.RIGHT, fill=tk.Y, padx=10, pady=10)

    # ── DB ────────────────────────────────────────────────────────────────────

    def _add_to_db(self, rollno, name, password, class_val):
        engine = get_engine()
        try:
            with engine.begin() as conn:
                if conn.execute(
                    text("SELECT 1 FROM studentdetails WHERE roll_no=:r"), {"r": rollno}
                ).fetchone():
                    self.label_log["text"] = f"Roll No {rollno} already in database."
                    return
                conn.execute(
                    text("INSERT INTO studentdetails (name,roll_no,class) VALUES (:n,:r,:c)"),
                    {"n": name, "r": rollno, "c": class_val}
                )
                conn.execute(
                    text("INSERT INTO users (username,password,role) VALUES (:u,:p,'user')"),
                    {"u": name, "p": password}
                )
            self.label_log["text"] = f"'{name}' saved to database ✓"
        except SQLAlchemyError as e:
            self.label_log["text"] = f"DB error: {e}"
            logging.error("DB error: %s", e)

    # ── Handlers ─────────────────────────────────────────────────────────────

    def _on_input(self):
        rollno   = self.entry_rollno.get().strip()
        name     = self.entry_name.get().strip()
        password = self.entry_password.get().strip()

        if not rollno or not name:
            self.label_log["text"] = "Roll No and Name are required."
            return

        self._add_to_db(rollno, name, password, self.var_class.get())
        self._create_face_folder(rollno, name)

    def _close(self):
        self.win.destroy()

    # ── Face folder ───────────────────────────────────────────────────────────

    def _create_face_folder(self, rollno, name):
        self.current_face_dir = os.path.join(FACES_DIR, f"person_{rollno}_{name}")
        os.makedirs(self.current_face_dir, exist_ok=True)
        self.ss_cnt = 0
        self.face_folder_ready = True
        self.label_log["text"] = (
            f"Folder ready: {self.current_face_dir}\n"
            "Now capture at least 5 face photos using the button below."
        )

    def save_current_face(self):
        if not self.face_folder_ready:
            self.label_log["text"] = "Complete Step 1 first."
            return
        if self.current_frame_faces_cnt != 1:
            self.label_log["text"] = "Exactly one face must be visible."
            return
        if self.out_of_range:
            self.label_log["text"] = "Face is out of range — move closer to centre."
            return

        if self.face_bbox is None:
            self.label_log["text"] = "No face bounding box available."
            return

        x1, y1, x2, y2 = self.face_bbox
        w, h = x2 - x1, y2 - y1
        # Expand crop by 50% on each side
        pad_x, pad_y = w // 2, h // 2
        crop_x1 = max(x1 - pad_x, 0)
        crop_y1 = max(y1 - pad_y, 0)
        crop_x2 = min(x2 + pad_x, CAMERA_W)
        crop_y2 = min(y2 + pad_y, CAMERA_H)

        crop = self.current_frame[crop_y1:crop_y2, crop_x1:crop_x2]
        crop_bgr = cv2.cvtColor(crop, cv2.COLOR_RGB2BGR)

        self.ss_cnt += 1
        path = os.path.join(self.current_face_dir, f"img_face_{self.ss_cnt}.jpg")
        cv2.imwrite(path, crop_bgr)
        self.label_log["text"] = f"Saved ({self.ss_cnt}): {os.path.basename(path)}"

    # ── FPS ───────────────────────────────────────────────────────────────────

    def _update_fps(self):
        now = time.time()
        if int(self.start_time) != int(now):
            self.fps_show = self.fps
            self.start_time = now
        elapsed = now - self.frame_start_time
        self.fps = 1.0 / elapsed if elapsed > 0 else 0.0
        self.frame_start_time = now
        self.label_fps["text"] = f"{self.fps_show:.1f}"

    # ── Video loop ────────────────────────────────────────────────────────────

    def _get_frame(self):
        if self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret:
                frame = cv2.resize(frame, (CAMERA_W, CAMERA_H))
                return True, cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        return False, None

    def process(self):
        ret, frame = self._get_frame()
        if not ret or frame is None:
            self.win.after(20, self.process)
            return

        self.current_frame = frame
        frame_bgr = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)

        faces = get_app().get(frame_bgr)
        self.current_frame_faces_cnt = len(faces)
        self.label_face_cnt["text"] = str(len(faces))
        self.face_bbox = None

        draw = frame.copy()
        for face in faces:
            x1, y1, x2, y2 = face.bbox.astype(int)
            w, h = x2 - x1, y2 - y1
            pad_x, pad_y = w // 2, h // 2

            out = (x2 + pad_x > CAMERA_W or y2 + pad_y > CAMERA_H
                   or x1 - pad_x < 0    or y1 - pad_y < 0)
            self.out_of_range = out
            color = (255, 0, 0) if out else (255, 255, 255)
            self.label_warning["text"] = "OUT OF RANGE — move closer to centre" if out else ""

            cv2.rectangle(draw, (x1, y1), (x2, y2), color, 2)
            self.face_bbox = (x1, y1, x2, y2)

        self._update_fps()
        img_tk = ImageTk.PhotoImage(Image.fromarray(draw))
        self.label_video.img_tk = img_tk
        self.label_video.configure(image=img_tk)
        self.win.after(20, self.process)

    # ── Run ───────────────────────────────────────────────────────────────────

    def run(self):
        os.makedirs(FACES_DIR, exist_ok=True)
        self.build_gui()
        self.process()
        self.win.mainloop()
        # Regenerate feature CSV after GUI closes
        features_extraction_to_csv.main()


def main():
    logging.basicConfig(level=logging.INFO)
    FaceRegister().run()


if __name__ == '__main__':
    main()
