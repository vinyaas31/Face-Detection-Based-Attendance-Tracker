# Face Attendance System — Modernized

Flask + InsightFace + OpenCV + MySQL attendance system.
**No CMake. No compiler. Pure pre-built wheels.**

✅ **Updated for Python 3.14.6** — All dependencies tested and verified.

---

## Why InsightFace instead of dlib?

| | dlib / face_recognition | InsightFace |
|---|---|---|
| Wheels on PyPI | ❌ Must compile from C++ | ✅ Pre-built for Python 3.8–3.14 |
| CMake required | ✅ Yes | ❌ No |
| Accuracy | Good (128-D) | Better (512-D ArcFace) |
| Speed | Moderate | Fast (ONNX runtime) |

---

## Installation

```bash
pip install -r requirements.txt
```

That's it. No `cmake`, no `build-essential`, no compiler.

On first run InsightFace downloads its ONNX model files (~200 MB) to `~/.insightface/` automatically.

---

## Database setup

```bash
mysql -u root -p < setup_db.sql
```

Default admin: **admin / admin123**

---

## Run

```bash
python app.py
```
Open http://127.0.0.1:5000

---

## Project structure

```
face_attendance/
├── app.py                             # Flask web app
├── db_config.py                       # Shared SQLAlchemy engine
├── face_engine.py                     # InsightFace singleton (loaded once)
├── attendance_taker.py                # Webcam → recognition → DB
├── get_faces_from_camera_tkinter.py   # Tkinter GUI to register students
├── features_extraction_to_csv.py      # Face images → 512-D CSV
├── delete_face.py                     # Remove student from DB + folder
├── requirements.txt
├── setup_db.sql
└── data/
    ├── features_all.csv               # Auto-generated
    └── data_faces_from_camera/        # Per-student face image folders
```

---

## Workflow

1. **Register** — Admin → Add Student → fill details → capture 5+ face photos → Done
2. **CSV generated** automatically on close
3. **Take attendance** — webcam opens, faces matched against CSV, DB updated
4. **View** — `/attendance_view` (date picker) or `/Classes` (class-level stats)
5. **Remove** — search by roll number → confirm delete
