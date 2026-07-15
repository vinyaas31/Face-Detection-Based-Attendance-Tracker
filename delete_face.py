"""
Delete Face - Modernized
Changes vs original:
  - mysql.connector → SQLAlchemy 2.x
  - subprocess → direct import of features_extraction_to_csv
  - Type hints, f-strings, proper sys.exit on failure
"""

import os
import sys
import shutil
import logging
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from db_config import get_engine
import features_extraction_to_csv

FACES_DIR = Path("data/data_faces_from_camera")


def delete_from_db(roll_no: str) -> bool:
    engine = get_engine()
    try:
        with engine.begin() as conn:
            # Remove user login linked to this student
            conn.execute(text("""
                DELETE FROM users
                WHERE username = (
                    SELECT name FROM studentdetails WHERE roll_no = :r
                )
            """), {"r": roll_no})
            conn.execute(
                text("DELETE FROM studentdetails WHERE roll_no=:r"), {"r": roll_no})
            conn.execute(
                text("DELETE FROM attendance WHERE roll_no=:r"),     {"r": roll_no})
        logging.info("DB records deleted for roll_no=%s", roll_no)
        return True
    except SQLAlchemyError as e:
        logging.error("DB error: %s", e)
        return False


def delete_person(person_id: str, name: str) -> bool:
    face_dir = FACES_DIR / f"person_{person_id}_{name}"
    db_ok = delete_from_db(person_id)

    if face_dir.exists():
        try:
            shutil.rmtree(face_dir)
            logging.info("Deleted folder: %s", face_dir)
        except Exception as e:
            logging.error("Could not delete folder %s: %s", face_dir, e)
            return False
    else:
        logging.warning("Face folder not found: %s (DB cleanup still ran)", face_dir)

    return db_ok


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)

    if len(sys.argv) < 3:
        print("Usage: python delete_face.py <roll_no> <name>")
        sys.exit(1)

    roll_no, name = sys.argv[1], sys.argv[2]
    success = delete_person(roll_no, name)

    if success:
        print(f"Student {roll_no} ({name}) deleted successfully.")
        features_extraction_to_csv.main()   # regenerate CSV
    else:
        print(f"Failed to fully delete student {roll_no} ({name}).")
        sys.exit(1)
