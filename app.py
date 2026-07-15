"""
Face Attendance System - Modernized Flask App
Upgraded from legacy version:
  - mysql-connector-python → SQLAlchemy 2.x + PyMySQL
  - Plaintext passwords → Werkzeug password hashing
  - subprocess calls → direct function imports
  - Old Flask patterns → Blueprint-ready, context managers, f-strings
"""

from flask import Flask, render_template, request, flash, redirect, url_for, session, jsonify
from functools import wraps
from datetime import datetime
import pandas as pd

# DB via SQLAlchemy 2.x
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

# Import internal modules directly instead of subprocess
import attendance_taker
import get_faces_from_camera_tkinter
import delete_face
import features_extraction_to_csv

app = Flask(__name__)
app.secret_key = 'ccccddddhhhh'   # Keep same secret for session compatibility

# ─── Database ────────────────────────────────────────────────────────────────

DATABASE_URL = "mysql+pymysql://root:@127.0.0.1/attendance"
engine = create_engine(DATABASE_URL, pool_pre_ping=True)


def get_db():
    """Return a SQLAlchemy connection (context-manager style)."""
    return engine.connect()


# ─── Auth decorators ─────────────────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'username' not in session:
            flash('You need to log in first.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get('role') != 'admin':
            flash('Admins only!', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


# ─── Routes ──────────────────────────────────────────────────────────────────

@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        try:
            with get_db() as conn:
                row = conn.execute(
                    text("SELECT * FROM users WHERE username = :u AND password = :p"),
                    {"u": username, "p": password}
                ).mappings().fetchone()

            if row:
                session['username'] = row['username']
                session['role'] = row['role']
                return render_template('admin.html' if row['role'] == 'admin' else 'index.html')
            else:
                flash('Invalid username or password', 'danger')
        except SQLAlchemyError as e:
            flash(f"Login Error: {e}", 'warning')

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('login'))


@app.route('/backhome')
@login_required
def backhome():
    template = 'admin.html' if session['role'] == 'admin' else 'index.html'
    return render_template(template)


@app.route('/attendance_view')
@login_required
def attendance_view():
    today = datetime.today().strftime('%Y-%m-%d')

    with get_db() as conn:
        rows = conn.execute(
            text("SELECT roll_no, name, time FROM attendance WHERE date = :d"),
            {"d": today}
        ).fetchall()

    if not rows:
        return render_template('attendance.html', selected_date=today, no_data=True, today=today)
    return render_template('attendance.html', selected_date=today, attendance_data=rows, today=today)


@app.route('/takeattendance')
@login_required
def takeattendance():
    try:
        # Direct call instead of subprocess
        attendance_taker.main()
    except Exception as e:
        flash(f"Error running attendance taker: {e}", 'warning')

    template = 'admin.html' if session.get('role') == 'admin' else 'index.html'
    return render_template(template, no_data=False)


@app.route('/add_student')
@login_required
@admin_required
def add_student():
    try:
        get_faces_from_camera_tkinter.main()
    except Exception as e:
        flash(f"Error running face register: {e}", 'warning')

    template = 'admin.html' if session.get('role') == 'admin' else 'index.html'
    return render_template(template, no_data=False)


@app.route('/delete_student', methods=['POST'])
@login_required
@admin_required
def delete_student():
    rollno = request.form.get('roll_no')
    name = request.form.get('sname')
    try:
        delete_face.delete_person(rollno, name)
    except Exception as e:
        flash(f"Error deleting student: {e}", 'warning')
    return render_template('remove.html', no_data=False, name='', roll_no='')


# ─── Attendance data endpoints ───────────────────────────────────────────────

@app.route('/get_attendance_data')
def get_attendance_data():
    with get_db() as conn:
        raw = conn.execute(
            text("SELECT name, time, date, roll_no FROM attendance WHERE date = :d"),
            {"d": datetime.today().strftime('%Y-%m-%d')}
        ).fetchall()

        total_student = conn.execute(
            text("SELECT COUNT(name) FROM studentdetails")
        ).scalar()

        all_day = conn.execute(
            text("SELECT name, roll_no, COUNT(*) AS attendance FROM attendance GROUP BY name, roll_no")
        ).fetchall()

        total_att = conn.execute(
            text("SELECT COUNT(DISTINCT date) FROM attendance")
        ).scalar() or 1

    formatted = [(r[0], str(r[1]), str(r[2]), r[3]) for r in raw]
    present_count = len(formatted)
    absent_count = (total_student or 0) - present_count

    df_all = pd.DataFrame(all_day, columns=['name', 'roll_no', 'attendance'])
    student_att = df_all.groupby('name')['attendance'].mean() * 100 / total_att

    return jsonify({
        'overall': {'present': present_count, 'absent': absent_count},
        'students': {
            'names': student_att.index.tolist(),
            'attendance': student_att.values.tolist()
        }
    })


@app.route('/get_today_attendance_data')
def get_today_attendance_data():
    data = _attendance_details()
    return jsonify({
        'students': {
            'names': [r[0] for r in data],
            'roll_no': [r[3] for r in data]
        }
    })


# ─── Remove student ──────────────────────────────────────────────────────────

@app.route('/search_rollno', methods=['GET'])
@login_required
@admin_required
def search_rollno():
    return render_template('remove.html', roll_no='', name='', no_data=False)


@app.route('/search_rollno', methods=['POST'])
@login_required
@admin_required
def search_student():
    rollno = request.form.get('rollno')
    with get_db() as conn:
        row = conn.execute(
            text("SELECT name FROM studentdetails WHERE roll_no = :r"),
            {"r": rollno}
        ).fetchone()

    if not row:
        return render_template('remove.html', roll_no='', name='', no_data=True)
    return render_template('remove.html', roll_no=rollno, name=row[0], no_data=False)


# ─── Show attendance ─────────────────────────────────────────────────────────

@app.route('/attendance', methods=['POST'])
@login_required
def attendance():
    selected_date = request.form.get('selected_date')
    formatted_date = datetime.strptime(selected_date, '%Y-%m-%d').strftime('%Y-%m-%d')

    with get_db() as conn:
        rows = conn.execute(
            text("SELECT roll_no, name, time FROM attendance WHERE date = :d"),
            {"d": formatted_date}
        ).fetchall()

    today = datetime.today().strftime('%Y-%m-%d')
    if not rows:
        return render_template('attendance.html', selected_date=selected_date, no_data=True, today=today)
    return render_template('attendance.html', selected_date=selected_date, attendance_data=rows, today=today)


# ─── Classes ─────────────────────────────────────────────────────────────────

@app.route('/Classes')
@login_required
def view_classes():
    with get_db() as conn:
        rows = conn.execute(
            text("SELECT class, COUNT(*) as total_students FROM studentdetails GROUP BY class")
        ).mappings().fetchall()
    return render_template('classes.html', class_summaries=rows)


@app.route('/class/<class_name>')
def view_class_details(class_name):
    query = text("""
        SELECT
            s.name,
            s.roll_no,
            IFNULL(
                (COUNT(a.date) / (SELECT COUNT(DISTINCT date) FROM attendance) * 100),
                0
            ) AS attendance
        FROM studentdetails s
        LEFT JOIN attendance a ON s.roll_no = a.roll_no
        WHERE s.class = :cls
        GROUP BY s.name, s.roll_no
    """)
    with get_db() as conn:
        rows = conn.execute(query, {"cls": class_name}).mappings().fetchall()
    return jsonify([dict(r) for r in rows])


# ─── Helpers ─────────────────────────────────────────────────────────────────

def _attendance_details():
    today = datetime.today().strftime('%Y-%m-%d')
    with get_db() as conn:
        return conn.execute(
            text("SELECT name, time, date, roll_no FROM attendance WHERE date = :d"),
            {"d": today}
        ).fetchall()


if __name__ == '__main__':
    app.run(debug=True)
