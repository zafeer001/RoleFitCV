from datetime import timedelta
from email.message import EmailMessage
from functools import wraps
from io import BytesIO
import os
import re
import smtplib

from flask import (
    Flask,
    Response,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from pypdf import PdfReader
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from werkzeug.security import check_password_hash

from database import (
    authenticate_user,
    create_user,
    init_db,
    save_scan,
    update_user_password,
)
from scorer import evaluate_ats

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-local-only-change-on-render")
app.permanent_session_lifetime = timedelta(days=30)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
if os.environ.get("RENDER"):
    app.config["SESSION_COOKIE_SECURE"] = True

init_db()


def get_serializer():
    return URLSafeTimedSerializer(app.secret_key)


def send_reset_email(to_email, reset_url):
    smtp_host = (os.environ.get("SMTP_HOST") or "smtp.gmail.com").strip()
    smtp_port = int((os.environ.get("SMTP_PORT") or "587").strip())
    smtp_user = (
        os.environ.get("MAIL_USERNAME") or os.environ.get("SMTP_USER") or ""
    ).strip()
    smtp_pass = (
        os.environ.get("MAIL_APP_PASSWORD") or os.environ.get("SMTP_PASS") or ""
    ).strip()
    smtp_from = (
        os.environ.get("SMTP_FROM") or smtp_user or "noreply@rolefitcv.app"
    ).strip()

    if not smtp_user or not smtp_pass:
        print(f"[RoleFitCV Password Reset Link for {to_email}]: {reset_url}")
        return False

    msg = EmailMessage()
    msg["Subject"] = "RoleFitCV — Reset Your Password"
    msg["From"] = smtp_from
    msg["To"] = to_email
    msg.set_content(
        f"Hi,\n\nUse this link to reset your RoleFitCV password (valid for 30 minutes):\n"
        f"{reset_url}\n\n"
        "If you did not request this, you can ignore this email."
    )

    with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
        server.starttls()
        server.login(smtp_user, smtp_pass)
        server.send_message(msg)
    return True


def is_same_as_current_password(email, new_password):
    """Returns True if new_password matches the user's currently stored password."""
    # Checks via authenticate_user so we don't need direct SQL in app.py;
    # ensure database.py also blocks reusing old password hashes in update_user_password.
    existing_user = authenticate_user(email, new_password)
    return existing_user is not None


def login_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapped


def extract_pdf_text(file_storage):
    reader = PdfReader(BytesIO(file_storage.read()))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(pages).strip()


def build_resume_pdf_bytes(cv_text):
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=11 * mm,
        bottomMargin=11 * mm,
    )
    styles = getSampleStyleSheet()
    name_style = ParagraphStyle(
        "CvName",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=14,
        leading=16.5,
        spaceAfter=2,
    )
    heading_style = ParagraphStyle(
        "CvHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=12.5,
        spaceBefore=6,
        spaceAfter=2,
    )
    body_style = ParagraphStyle(
        "CvBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=11.5,
        spaceAfter=1.5,
    )
    bullet_style = ParagraphStyle(
        "CvBullet",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.9,
        leading=11.2,
        leftIndent=10,
        spaceAfter=1.5,
    )

    section_re = re.compile(
        r"^(education|projects?|academic projects?|personal projects?|technical skills(?:\s*&\s*certifications)?|skills|experience|work experience|leadership|extracurricular|hobbies)\s*:?\s*$",
        re.IGNORECASE,
    )

    story = []
    lines = [line.rstrip() for line in (cv_text or "").splitlines()]
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            story.append(Spacer(1, 2.5))
            continue
        cleaned_line = re.sub(r"[^\x20-\x7E\u2014–-]", " ", stripped)
        cleaned_line = re.sub(r"\s{2,}", " ", cleaned_line).strip()
        safe = (
            cleaned_line.replace("&", "&")
            .replace("<", "<")
            .replace(">", ">")
        )
        if idx == 0:
            story.append(Paragraph(safe, name_style))
        elif section_re.match(cleaned_line):
            story.append(Paragraph(f"<u>{safe}</u>", heading_style))
        elif cleaned_line.startswith(("- ", "* ")):
            story.append(Paragraph(f"• {safe[2:]}", bullet_style))
        else:
            story.append(Paragraph(safe, body_style))

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


def start_user_session(user_id, email, remember_me):
    session.clear()
    session["user_id"] = user_id
    session["email"] = email
    session.permanent = bool(remember_me)


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    email_val = ""
    remember_val = True

    if request.method == "POST":
        email_val = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        remember_val = bool(request.form.get("remember_me"))

        user = authenticate_user(email_val, password)
        if user:
            start_user_session(user["id"], user["email"], remember_val)
            return redirect(url_for("index"))
        error = "Invalid email or password."

    return render_template(
        "login.html",
        mode="login",
        error=error,
        email=email_val,
        remember_me=remember_val,
    )


@app.route("/register", methods=["GET", "POST"])
def register():
    error = None
    email_val = ""
    remember_val = True

    if request.method == "POST":
        email_val = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        remember_val = bool(request.form.get("remember_me"))

        user_id, err = create_user(email_val, password)
        if err:
            error = err
        else:
            start_user_session(user_id, email_val.lower(), remember_val)
            return redirect(url_for("index"))

    return render_template(
        "login.html",
        mode="register",
        error=error,
        email=email_val,
        remember_me=remember_val,
    )


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    error = None
    info = None
    email_val = ""

    if request.method == "POST":
        email_val = request.form.get("email", "").strip().lower()
        if not email_val or "@" not in email_val:
            error = "Please enter a valid email address."
        else:
            token = get_serializer().dumps(email_val, salt="rolefitcv-pw-reset")
            reset_url = url_for("reset_password", token=token, _external=True)
            try:
                sent = send_reset_email(email_val, reset_url)
                if sent:
                    info = (
                        "If an account exists for that email, a password reset link "
                        "has been sent."
                    )
                else:
                    info = (
                        "Reset link generated (check your terminal console for local "
                        f"testing): {reset_url}"
                    )
            except Exception as exc:
                app.logger.error("Failed to send reset email: %s", exc)
                error = "Could not send reset email right now. Please try again later."

    return render_template(
        "forgot_password.html", error=error, info=info, email=email_val
    )


@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    error = None
    success = None

    try:
        email = get_serializer().loads(token, salt="rolefitcv-pw-reset", max_age=1800)
    except SignatureExpired:
        return render_template(
            "reset_password.html",
            error="This reset link has expired. Request a new one.",
            invalid_token=True,
        )
    except BadSignature:
        return render_template(
            "reset_password.html",
            error="This reset link is invalid.",
            invalid_token=True,
        )

    if request.method == "POST":
        new_pw = request.form.get("password", "")
        confirm_pw = request.form.get("confirm_password", "")
        if len(new_pw) < 6:
            error = "Password must be at least 6 characters."
        elif new_pw != confirm_pw:
            error = "Passwords do not match."
        elif is_same_as_current_password(email, new_pw):
            error = "New password cannot be the same as your old password."
        else:
            ok, err = update_user_password(email, new_pw)
            if ok:
                success = (
                    "Password updated. You can now sign in with your new password."
                )
            else:
                error = err or "Could not update password."

    return render_template(
        "reset_password.html",
        email=email,
        error=error,
        success=success,
        invalid_token=False,
    )


@app.route("/logout", methods=["GET"])
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/", methods=["GET"])
@login_required
def index():
    return render_template("home.html", username=session.get("email"))


@app.route("/jobs", methods=["GET", "POST"])
@login_required
def jobs_view():
    result = None
    error = None
    target_role = (request.form.get("target_role") or "").strip()
    years_of_exp = (request.form.get("years_of_exp") or "0").strip()
    resume_text = (request.form.get("resume_text") or "").strip()
    user_inputs_text = (request.form.get("user_inputs_text") or "").strip()
    location_pref = (
        request.form.get("location_pref") or "Navi Mumbai / Mumbai"
    ).strip()
    posted_within = (request.form.get("posted_within") or "7d").strip().lower()

    if posted_within not in {"24h", "7d", "30d"}:
        posted_within = "7d"

    if request.form.get("reset_page") == "1":
        page = 1
    else:
        try:
            page = max(1, int(request.form.get("page") or 1))
        except ValueError:
            page = 1

    if request.method == "POST":
        if not target_role:
            target_role = "Python Developer"

        uploaded_file = request.files.get("resume_pdf")
        if uploaded_file and uploaded_file.filename:
            try:
                pdf_extracted = extract_pdf_text(uploaded_file)
                if pdf_extracted:
                    resume_text = pdf_extracted
            except Exception:
                error = (
                    "Could not read that PDF file. Try pasting your resume text "
                    "instead."
                )

        if not error and not resume_text and not target_role:
            error = "Please enter a target role or upload/paste your resume."
        elif not error:
            effective_jd = f"{target_role} {user_inputs_text} {location_pref}".strip()
            result = evaluate_ats(
                resume_text
                or f"Target Role: {target_role}\nSkills: {user_inputs_text}",
                effective_jd,
                user_inputs_text=user_inputs_text,
                target_role=target_role,
                years_of_exp=years_of_exp,
                location_pref=location_pref,
                posted_within=posted_within,
                page=page,
                per_page=4,
            )

    return render_template(
        "jobs.html",
        username=session.get("email"),
        result=result,
        error=error,
        target_role=target_role,
        years_of_exp=years_of_exp,
        resume_text=resume_text,
        user_inputs_text=user_inputs_text,
        location_pref=location_pref,
        posted_within=posted_within,
        page=page,
    )


@app.route("/create-cv", methods=["GET", "POST"])
@login_required
def create_cv_view():
    result = None
    error = None
    target_role = ""
    years_of_exp = "0"
    resume_text = ""
    jd_text = ""
    user_inputs_text = ""
    location_pref = "Navi Mumbai / Mumbai"
    posted_within = "7d"

    if request.method == "POST":
        target_role = (request.form.get("target_role") or "General Role").strip()
        years_of_exp = (request.form.get("years_of_exp") or "0").strip()
        jd_text = (request.form.get("jd_text") or "").strip()
        resume_text = (request.form.get("resume_text") or "").strip()
        user_inputs_text = (request.form.get("user_inputs_text") or "").strip()
        location_pref = (
            request.form.get("location_pref") or "Navi Mumbai / Mumbai"
        ).strip()
        posted_within = (request.form.get("posted_within") or "7d").strip().lower()
        if posted_within not in {"24h", "7d", "30d"}:
            posted_within = "7d"

        uploaded_file = request.files.get("resume_pdf")
        if uploaded_file and uploaded_file.filename:
            try:
                pdf_extracted = extract_pdf_text(uploaded_file)
                if pdf_extracted:
                    resume_text = pdf_extracted
            except Exception:
                error = (
                    "Could not read that PDF file. Try pasting your resume text "
                    "instead."
                )

        if not error and (not resume_text or not jd_text):
            error = (
                "Please provide both resume content (PDF or text) and a job "
                "description."
            )
        elif not error:
            result = evaluate_ats(
                resume_text,
                jd_text,
                user_inputs_text=user_inputs_text,
                target_role=target_role,
                years_of_exp=years_of_exp,
                location_pref=location_pref,
                posted_within=posted_within,
                page=1,
                per_page=4,
            )
            session["last_merged_cv"] = result["merged_cv"]["merged_cv_text"]
            session["last_target_role"] = target_role
            save_scan(
                user_id=session["user_id"],
                target_role=target_role,
                score=result["score"],
                matched_count=result["matched_count"],
                total_keywords=result["total_keywords"],
            )

    return render_template(
        "create_cv.html",
        username=session.get("email"),
        result=result,
        error=error,
        target_role=target_role,
        years_of_exp=years_of_exp,
        resume_text=resume_text,
        jd_text=jd_text,
        user_inputs_text=user_inputs_text,
        location_pref=location_pref,
        posted_within=posted_within,
    )


@app.route("/download-cv", methods=["GET", "POST"])
@login_required
def download_cv():
    fmt = (request.values.get("format") or "pdf").lower()
    content = (
        request.form.get("edited_cv_text") or session.get("last_merged_cv") or ""
    ).strip()
    role_slug = (
        "".join(
            c if c.isalnum() else "_"
            for c in (session.get("last_target_role") or "RoleFitCV").lower()
        ).strip("_")
        or "rolefitcv"
    )

    if fmt == "pdf":
        pdf_bytes = build_resume_pdf_bytes(content)
        return Response(
            pdf_bytes,
            mimetype="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{role_slug}_cv.pdf"'
            },
        )
    if fmt == "md":
        return Response(
            content,
            mimetype="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="{role_slug}_cv.md"'
            },
        )
    return Response(
        content,
        mimetype="text/plain; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{role_slug}_cv.txt"'
        },
    )


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200


if __name__ == "__main__":
    debug_mode = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(debug=debug_mode)
