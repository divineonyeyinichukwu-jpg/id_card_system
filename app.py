"""
app.py
Online Student ID Card Processing System — Application Tier

Southern Delta University (SDU), Ozoro, Delta State.
Three-Tier Client-Server Architecture:
    Presentation Tier  -> templates/ (HTML5, CSS3, Bootstrap, JS)
    Application Tier   -> this file (Flask, Python)
    Data Tier          -> database.py (SQLite, 3NF schema)

Implements the component design from Chapter 3, Section 3.10.3:
    - Authentication & Access Control
    - Profile & Image Ingestion
    - Administrative Auditing
    - Layout Generation Engine (PDF card batch)
"""

import os
import re
import uuid
from functools import wraps
from datetime import datetime

from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, send_file, abort
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from PIL import Image

from database import get_connection, init_db, DB_PATH
from pdf_engine import generate_batch_pdf

# --------------------------------------------------------------------------
# App configuration
# --------------------------------------------------------------------------
BASE_DIR = os.path.dirname(__file__)
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads", "passports")
BATCH_FOLDER = os.path.join(BASE_DIR, "static", "uploads", "batches")
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}
MAX_FILE_SIZE = 2 * 1024 * 1024  # 2MB, per Section 3.10.2 input constraint

MATRIC_REGEX = re.compile(r"^SDU/\d{4}/[A-Z]{3}/\d{3}$")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SDU_SECRET_KEY", "dev-key-change-in-production")
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE + (1 * 1024 * 1024)  # small buffer for form fields

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(BATCH_FOLDER, exist_ok=True)


# --------------------------------------------------------------------------
# Access control decorators (Security Handshake Layer — Section 3.9)
# --------------------------------------------------------------------------
def login_required(f):
    @wraps(f)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapped


def role_required(role):
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            if session.get("role_type") != role:
                abort(403)
            return f(*args, **kwargs)
        return wrapped
    return decorator


# --------------------------------------------------------------------------
# Validation helpers (Section 3.10.5 — Algorithmic Design and Validation Logic)
# --------------------------------------------------------------------------
def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def is_genuine_image(filepath):
    """MIME/content check beyond extension — opens the file with Pillow
    to confirm it is a real image, not a renamed malicious payload."""
    try:
        with Image.open(filepath) as img:
            img.verify()
        return True
    except Exception:
        return False


# --------------------------------------------------------------------------
# Public routes
# --------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        matric_no = request.form.get("matric_no", "").strip().upper()
        full_name = request.form.get("full_name", "").strip()
        department = request.form.get("department", "").strip()
        faculty = request.form.get("faculty", "").strip()
        blood_group = request.form.get("blood_group", "").strip()

        # --- Validation Logic (mirrors Section 3.10.5 pseudocode) ---
        if not MATRIC_REGEX.match(matric_no):
            flash("Invalid matriculation number format. Expected SDU/YYYY/DEPT/XXX.", "danger")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password must be at least 8 characters.", "danger")
            return redirect(url_for("register"))

        if not all([email, full_name, department, faculty, blood_group]):
            flash("All fields are required.", "danger")
            return redirect(url_for("register"))

        conn = get_connection()
        try:
            cur = conn.execute(
                "INSERT INTO user_accounts (email, password_hash, role_type) VALUES (?, ?, 'student')",
                (email, generate_password_hash(password)),
            )
            user_id = cur.lastrowid
            conn.execute(
                """INSERT INTO student_profiles
                   (matric_no, full_name, department, faculty, blood_group, user_id)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (matric_no, full_name, department, faculty, blood_group, user_id),
            )
            conn.commit()
        except Exception as exc:
            conn.rollback()
            flash(f"Registration failed: an account with that email or matric number already exists.", "danger")
            return redirect(url_for("register"))
        finally:
            conn.close()

        flash("Registration successful. Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_connection()
        user = conn.execute(
            "SELECT * FROM user_accounts WHERE email = ?", (email,)
        ).fetchone()
        conn.close()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "danger")
            return redirect(url_for("login"))

        session["user_id"] = user["user_id"]
        session["email"] = user["email"]
        session["role_type"] = user["role_type"]

        if user["role_type"] == "admin":
            return redirect(url_for("admin_dashboard"))
        return redirect(url_for("student_dashboard"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


# --------------------------------------------------------------------------
# Student portal (Profile & Image Ingestion component)
# --------------------------------------------------------------------------
@app.route("/student/dashboard", methods=["GET", "POST"])
@login_required
@role_required("student")
def student_dashboard():
    conn = get_connection()
    profile = conn.execute(
        "SELECT * FROM student_profiles WHERE user_id = ?", (session["user_id"],)
    ).fetchone()

    application = conn.execute(
        "SELECT * FROM id_card_applications WHERE matric_no = ?", (profile["matric_no"],)
    ).fetchone()

    if request.method == "POST":
        # Editing is only permitted when Unregistered or Rejected (state design, Section 3.10.4)
        if application and application["application_status"] in ("pending", "approved"):
            flash("Your application is currently locked for editing.", "warning")
            conn.close()
            return redirect(url_for("student_dashboard"))

        payment_token = request.form.get("payment_token", "").strip()
        photo = request.files.get("passport_photo")

        if not payment_token:
            flash("Payment token is required.", "danger")
            conn.close()
            return redirect(url_for("student_dashboard"))

        if not photo or photo.filename == "":
            flash("A passport photograph is required.", "danger")
            conn.close()
            return redirect(url_for("student_dashboard"))

        if not allowed_file(photo.filename):
            flash("Invalid image format. Only JPG, JPEG, PNG are accepted.", "danger")
            conn.close()
            return redirect(url_for("student_dashboard"))

        filename = f"{uuid.uuid4().hex}_{secure_filename(photo.filename)}"
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        photo.save(filepath)

        if os.path.getsize(filepath) > MAX_FILE_SIZE:
            os.remove(filepath)
            flash("File exceeds the 2MB limit.", "danger")
            conn.close()
            return redirect(url_for("student_dashboard"))

        if not is_genuine_image(filepath):
            os.remove(filepath)
            flash("Uploaded file is not a valid image.", "danger")
            conn.close()
            return redirect(url_for("student_dashboard"))

        relative_path = f"uploads/passports/{filename}"

        if application:
            conn.execute(
                """UPDATE id_card_applications
                   SET photo_path = ?, payment_token = ?, application_status = 'pending',
                       rejection_reason = NULL, updated_at = CURRENT_TIMESTAMP
                   WHERE matric_no = ?""",
                (relative_path, payment_token, profile["matric_no"]),
            )
        else:
            conn.execute(
                """INSERT INTO id_card_applications
                   (matric_no, photo_path, payment_token, application_status)
                   VALUES (?, ?, ?, 'pending')""",
                (profile["matric_no"], relative_path, payment_token),
            )
        conn.commit()
        flash("Application submitted. Awaiting administrative review.", "success")
        conn.close()
        return redirect(url_for("student_dashboard"))

    conn.close()
    return render_template("student_dashboard.html", profile=profile, application=application)


# --------------------------------------------------------------------------
# Admin dashboard (Administrative Auditing + Layout Generation Engine)
# --------------------------------------------------------------------------
@app.route("/admin/dashboard")
@login_required
@role_required("admin")
def admin_dashboard():
    status_filter = request.args.get("status", "all")
    department_filter = request.args.get("department", "")

    query = """
        SELECT a.*, s.full_name, s.department, s.faculty
        FROM id_card_applications a
        JOIN student_profiles s ON a.matric_no = s.matric_no
        WHERE 1=1
    """
    params = []
    if status_filter != "all":
        query += " AND a.application_status = ?"
        params.append(status_filter)
    if department_filter:
        query += " AND s.department = ?"
        params.append(department_filter)
    query += " ORDER BY a.updated_at DESC"

    conn = get_connection()
    applications = conn.execute(query, params).fetchall()

    counts = conn.execute("""
        SELECT
            SUM(CASE WHEN application_status='pending' THEN 1 ELSE 0 END) AS pending,
            SUM(CASE WHEN application_status='approved' THEN 1 ELSE 0 END) AS approved,
            SUM(CASE WHEN application_status='rejected' THEN 1 ELSE 0 END) AS rejected
        FROM id_card_applications
    """).fetchone()
    conn.close()

    return render_template(
        "admin_dashboard.html",
        applications=applications,
        counts=counts,
        status_filter=status_filter,
    )


@app.route("/admin/application/<int:application_id>/approve", methods=["POST"])
@login_required
@role_required("admin")
def approve_application(application_id):
    conn = get_connection()
    conn.execute(
        """UPDATE id_card_applications
           SET application_status = 'approved', reviewed_by = ?, updated_at = CURRENT_TIMESTAMP
           WHERE application_id = ?""",
        (session["user_id"], application_id),
    )
    conn.commit()
    conn.close()
    flash("Application approved and added to the print queue.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/application/<int:application_id>/reject", methods=["POST"])
@login_required
@role_required("admin")
def reject_application(application_id):
    reason = request.form.get("rejection_reason", "").strip() or "No reason provided."
    conn = get_connection()
    conn.execute(
        """UPDATE id_card_applications
           SET application_status = 'rejected', rejection_reason = ?, reviewed_by = ?,
               updated_at = CURRENT_TIMESTAMP
           WHERE application_id = ?""",
        (reason, session["user_id"], application_id),
    )
    conn.commit()
    conn.close()
    flash("Application rejected. The student can now correct and resubmit.", "info")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/print-batch")
@login_required
@role_required("admin")
def print_batch():
    """Layout Generation Engine: compiles all approved applications into
    a single print-ready PDF sheet (Section 3.10.3, 3.7)."""
    conn = get_connection()
    approved = conn.execute("""
        SELECT a.*, s.full_name, s.matric_no, s.department, s.faculty
        FROM id_card_applications a
        JOIN student_profiles s ON a.matric_no = s.matric_no
        WHERE a.application_status = 'approved'
    """).fetchall()
    conn.close()

    if not approved:
        flash("No approved applications are currently in the print queue.", "warning")
        return redirect(url_for("admin_dashboard"))

    output_path = os.path.join(
        BATCH_FOLDER, f"batch_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    )
    generate_batch_pdf(approved, output_path, BASE_DIR)

    return send_file(output_path, as_attachment=True, download_name=os.path.basename(output_path))


if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="0.0.0.0", port=5000)
