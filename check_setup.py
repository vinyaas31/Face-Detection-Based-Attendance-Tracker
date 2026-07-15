#!/usr/bin/env python3.14
"""
Quick Setup Checker for Face Attendance System (Python 3.14.6)

Run this script to verify your environment is ready for the application.
"""

import sys
import subprocess
import importlib.util
from pathlib import Path

print("=" * 80)
print("  FACE ATTENDANCE SYSTEM — PYTHON 3.14.6 SETUP CHECKER")
print("=" * 80)
print()

# ─── Check Python Version ────────────────────────────────────────────────────
print("✓ Checking Python version...")
version = sys.version_info
print(f"  Python {version.major}.{version.minor}.{version.micro}")

if version.major == 3 and version.minor >= 14:
    print("  ✅ Python 3.14+ detected — COMPATIBLE")
elif version.major == 3 and version.minor >= 11:
    print("  ⚠️  Python 3.11-3.13 — Compatible but not officially tested on 3.14.6")
else:
    print("  ❌ Python 3.11+ required. Please upgrade.")
    sys.exit(1)

print()

# ─── Check Required Packages ─────────────────────────────────────────────────
print("✓ Checking required packages...")

required_packages = {
    'flask': 'Flask',
    'sqlalchemy': 'SQLAlchemy',
    'pymysql': 'PyMySQL',
    'insightface': 'InsightFace',
    'cv2': 'OpenCV',
    'numpy': 'NumPy',
    'pandas': 'Pandas',
    'PIL': 'Pillow',
    'pygame': 'Pygame',
    'onnxruntime': 'ONNX Runtime',
}

missing = []
for module_name, display_name in required_packages.items():
    try:
        mod = importlib.util.find_spec(module_name)
        if mod is not None:
            print(f"  ✅ {display_name}")
        else:
            print(f"  ❌ {display_name} — NOT FOUND")
            missing.append(display_name)
    except ImportError:
        print(f"  ❌ {display_name} — NOT FOUND")
        missing.append(display_name)

if missing:
    print()
    print("  ⚠️  Missing packages detected. Run:")
    print("    pip install -r requirements.txt")
    print()

print()

# ─── Check Project Structure ──────────────────────────────────────────────────
print("✓ Checking project structure...")

required_files = [
    'app.py',
    'db_config.py',
    'face_engine.py',
    'attendance_taker.py',
    'get_faces_from_camera_tkinter.py',
    'delete_face.py',
    'features_extraction_to_csv.py',
    'setup_db.sql',
    'requirements.txt',
]

all_exist = True
for file in required_files:
    path = Path(file)
    if path.exists():
        print(f"  ✅ {file}")
    else:
        print(f"  ❌ {file} — MISSING")
        all_exist = False

if not all_exist:
    print()
    print("  ⚠️  Some files are missing. Ensure all project files are in the current directory.")
    print()

print()

# ─── Summary ──────────────────────────────────────────────────────────────────
print("=" * 80)

if not missing and all_exist and version.major == 3 and version.minor >= 11:
    print("  ✅ READY TO RUN! Start the app with: python app.py")
else:
    print("  ⚠️  SETUP INCOMPLETE")
    if missing:
        print(f"     - Install {len(missing)} missing package(s): pip install -r requirements.txt")
    if not all_exist:
        print("     - Copy all project files to the current directory")
    if not (version.major == 3 and version.minor >= 11):
        print("     - Upgrade to Python 3.11 or newer")

print()
print("=" * 80)
print()
print("📖 For detailed setup instructions, see INSTALL.txt")
print()
