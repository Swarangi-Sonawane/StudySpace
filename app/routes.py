from email_validator import validate_email, EmailNotValidError
from flask import Blueprint, render_template, request,  redirect, url_for, flash, current_app
from flask_login import login_user, logout_user, login_required, current_user
from app import db
import os
import uuid
from werkzeug.utils import secure_filename
from app.models import User, Note
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from flask import send_from_directory

main = Blueprint("main", __name__)

YEAR_SEMESTERS = {
    "FY": [1, 2],
    "SY": [3, 4],
    "TY": [5, 6]
}

SUBJECTS = {
    "FY": {
        1: [
            "C Programming",
            "Matrix Algebra",
            "Principles of Analog Electronics",
            "Generic IKS",
            "English",
            "EVS-1"
        ],
        2: [
            "Advanced C Programming",
            "Graph Theory",
            "Principles of Digital Electronics",
            "English",
            "EVS-2"
        ]
    },

    "SY": {
        3: [
            "Data Structure-1",
            "Database Management Systems-1",
            "Software Engineering",
            "IKS",
            "Mathematics",
            "Electronics"
        ],
        4: [
            "Data Structure-2",
            "Database Management Systems-2",
            "Mathematics",
            "Electronics"
        ]
    },

    "TY": {
        5: [
            "Core Java",
            "Operating Systems",
            "Web Technology-1",
            "Theory of Computer Science",
            "Data Science and Analytics",
            "Mathematics",
            "Electronics"
        ],
        6: [
            "Advanced Java",
            "Design Framework",
            "Web Technology-2",
            "Compiler Construction",
            "Software Testing Tools"
        ]
    }
}

@main.route("/")
def home():
    return render_template("home.html")

@main.route("/explore")
def explore():
    return render_template("explore.html")
@main.route("/explore/<academic_year>")
def explore_year(academic_year):

    academic_year = academic_year.upper()

    if academic_year not in YEAR_SEMESTERS:
        return "Invalid academic year", 404

    semesters = YEAR_SEMESTERS[academic_year]

    return render_template(
        "semester.html",
        academic_year=academic_year,
        semesters=semesters
    )

@main.route("/explore/<academic_year>/<int:semester>")
def explore_semester(academic_year, semester):

    academic_year = academic_year.upper()

    if academic_year not in YEAR_SEMESTERS:
        return "Invalid academic year", 404

    if semester not in YEAR_SEMESTERS[academic_year]:
        return "Invalid semester", 404

    search_query = request.args.get("q", "").strip()
    selected_subject = request.args.get("subject", "").strip()

    # Get official subjects for the selected year and semester
    subjects = [
        (subject,)
        for subject in SUBJECTS[academic_year][semester]
    ]

    # Get notes for the selected semester
    notes_query = Note.query.filter_by(
        academic_year=academic_year,
        semester=semester
    )

    # Filter by search text
    if search_query:
        notes_query = notes_query.filter(
            db.or_(
                Note.title.ilike(f"%{search_query}%"),
                Note.subject.ilike(f"%{search_query}%"),
                Note.description.ilike(f"%{search_query}%")
            )
        )

    # Filter by selected subject
    if selected_subject:
        notes_query = notes_query.filter(
            Note.subject == selected_subject
        )

    notes = notes_query.order_by(
        Note.created_at.desc()
    ).all()

    return render_template(
        "notes.html",
        academic_year=academic_year,
        semester=semester,
        notes=notes,
        search_query=search_query,
        subjects=subjects,
        selected_subject=selected_subject
    )


@main.route("/search")
def search_notes():
    search_query = request.args.get("q", "").strip()

    if not search_query:
        flash("Please enter something to search.", "warning")
        return redirect(url_for("main.home"))

    notes = Note.query.filter(
        db.or_(
            Note.title.ilike(f"%{search_query}%"),
            Note.subject.ilike(f"%{search_query}%"),
            Note.description.ilike(f"%{search_query}%")
        )
    ).order_by(Note.created_at.desc()).all()

    return render_template(
        "search_results.html",
        notes=notes,
        search_query=search_query
    )


@main.route("/note/<int:note_id>")
def note_details(note_id):

    note = Note.query.get_or_404(note_id)

    return render_template(
        "note_details.html",
        note=note
    )

@main.route("/download/<int:note_id>")
@login_required
def download_note(note_id):

    note = Note.query.get_or_404(note_id)

    return send_from_directory(
        current_app.config["UPLOAD_FOLDER"],
        note.file_path,
        as_attachment=True
    )

@main.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":

        # 1. Retrieve form data
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        # 2. Check for empty fields
        if not full_name or not email or not password or not confirm_password:
            flash("Please fill in all fields.", "error")
            return redirect(url_for("main.register"))
        
        # 3. Validate email format
        try:
            validate_email(email, check_deliverability=False)
        except EmailNotValidError:
            flash("Please enter a valid email address.", "error")
            return redirect(url_for("main.register"))

        # 4. Validate password length
        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "error")
            return redirect(url_for("main.register"))
        
        # 5. Check password confirmation
        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return redirect(url_for("main.register"))

        # 6. Check whether email already exists
        existing_user = User.query.filter_by(email=email).first()

        if existing_user:
            flash("An account with this email already exists.", "error")
            return redirect(url_for("main.register"))

        # 7. Create and save the new user
        new_user = User(
            full_name=full_name,
            email=email
        )

        new_user.set_password(password)

        db.session.add(new_user)
        db.session.commit()
        login_user(new_user)

        flash("Account created successfully!", "success")
        return redirect(url_for("main.login"))

    return render_template("register.html")



@main.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":

        # 1. Retrieve form data
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # 2. Validate empty fields
        if not email or not password:
            flash("Please enter both email and password.", "error")
            return redirect(url_for("main.login"))

        # 3. Find user by email
        user = User.query.filter_by(email=email).first()

        # 4. Verify password
        if user and user.check_password(password):

            login_user(user)

            flash("Welcome back! You are logged in.", "success")
            return redirect(url_for("main.home"))

        # 5. Invalid credentials
        flash("Invalid email or password.", "error")
        return redirect(url_for("main.login"))

    return render_template("login.html")

@main.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out successfully.", "success")
    return redirect(url_for("main.login"))

@main.route("/my-uploads")
@login_required
def my_uploads():
    notes = Note.query.filter_by(
        uploaded_by=current_user.id
    ).order_by(Note.created_at.desc()).all()

    return render_template(
        "my_uploads.html",
        notes=notes
    )

@main.route("/profile")
@login_required
def profile():
    total_uploads = Note.query.filter_by(
        uploaded_by=current_user.id
    ).count()

    return render_template(
        "profile.html",
        total_uploads=total_uploads
    )


@main.route("/delete-note/<int:note_id>", methods=["POST"])
@login_required
def delete_note(note_id):
    note = Note.query.get_or_404(note_id)

    # Check whether the logged-in user owns this note
    if note.uploaded_by != current_user.id:
        flash("You are not authorized to delete this note.", "danger")
        return redirect(url_for("main.my_uploads"))

    # Save the PDF filename before deleting the database record
    filename = note.file_path

    # Delete the note from the database first
    db.session.delete(note)
    db.session.commit()

    # Safely locate and delete the associated PDF
    try:
        if filename and os.path.basename(filename) == filename:
            upload_folder = os.path.abspath(
                current_app.config["UPLOAD_FOLDER"]
            )
            file_path = os.path.abspath(
                os.path.join(upload_folder, filename)
            )

            if os.path.commonpath([upload_folder, file_path]) == upload_folder:
                if os.path.isfile(file_path):
                    os.remove(file_path)
                else:
                    current_app.logger.warning(
                        "PDF file not found during note deletion: %s",
                        filename
                    )
            else:
                current_app.logger.warning(
                    "Unsafe PDF path encountered: %s",
                    filename
                )
        else:
            current_app.logger.warning(
                "Invalid PDF filename encountered: %s",
                filename
            )

    except OSError:
        current_app.logger.exception(
            "Could not delete PDF file: %s",
            filename
        )
        flash(
            "Note deleted, but its PDF file could not be removed.",
            "warning"
        )
        return redirect(url_for("main.my_uploads"))

    flash("Note deleted successfully.", "success")
    return redirect(url_for("main.my_uploads"))


@main.route("/upload", methods=["GET", "POST"])
@login_required
def upload():

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        academic_year = request.form.get("academic_year", "").strip()
        semester = request.form.get("semester", "").strip()
        subject = request.form.get("subject", "").strip()

        pdf_file = request.files.get("pdf_file")

        # Validate required fields
        if not all([title, academic_year, semester, subject]):
            flash("Please fill in all required fields.", "error")
            return redirect(url_for("main.upload"))

        # Validate academic year
        if academic_year not in ["FY", "SY", "TY"]:
            flash("Please select a valid academic year.", "error")
            return redirect(url_for("main.upload"))

        # Convert semester to an integer
        try:
            semester = int(semester)
        except ValueError:
            flash("Please select a valid semester.", "error")
            return redirect(url_for("main.upload"))

        # Validate year-semester combination
        if semester not in YEAR_SEMESTERS[academic_year]:
            flash("This semester does not belong to the selected year.", "error")
            return redirect(url_for("main.upload"))

        # Validate subject
        if subject not in SUBJECTS[academic_year][semester]:
            flash("Please select a valid subject for this semester.", "error")
            return redirect(url_for("main.upload"))

        # Validate PDF selection
        if not pdf_file or pdf_file.filename == "":
            flash("Please select a PDF file.", "error")
            return redirect(url_for("main.upload"))

        # Validate file extension
        if not pdf_file.filename.lower().endswith(".pdf"):
            flash("Only PDF files are allowed.", "error")
            return redirect(url_for("main.upload"))
        
        # Validate actual PDF content
        try:
            pdf_file.stream.seek(0)
            PdfReader(pdf_file.stream, strict=True)
            pdf_file.stream.seek(0)

        except (PdfReadError, ValueError, OSError):
            flash("The uploaded file is not a valid PDF.", "error")
            return redirect(url_for("main.upload"))

        # Generate a unique filename
        original_filename = secure_filename(pdf_file.filename)

        if not original_filename:
            flash("Invalid filename.", "error")
            return redirect(url_for("main.upload"))

        unique_filename = f"{uuid.uuid4().hex}.pdf"

        upload_folder = current_app.config["UPLOAD_FOLDER"]

        os.makedirs(upload_folder, exist_ok=True)

        file_path = os.path.join(upload_folder, unique_filename)

        # Save PDF
        pdf_file.save(file_path)

        # Create database record
        new_note = Note(
            title=title,
            description=description,
            academic_year=academic_year,
            semester=int(semester),
            subject=subject,
            file_path=unique_filename,
            uploaded_by=current_user.id
        )

        db.session.add(new_note)
        db.session.commit()

        flash("Your notes have been uploaded successfully!", "success")

        return redirect(url_for("main.upload"))

    return render_template(
    "upload.html",
    subject_catalog=SUBJECTS
)