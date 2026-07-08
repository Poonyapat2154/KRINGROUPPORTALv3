import os
import uuid
from datetime import datetime, date
from functools import wraps

import segno
from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory, abort
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import or_
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "kringroup-portal-v2-change-this")
database_url = os.environ.get("DATABASE_URL", "sqlite:///kringroup_portal_v2.db")
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024

ALLOWED_EXTENSIONS = {"pdf", "doc", "docx", "xls", "xlsx", "png", "jpg", "jpeg", "gif", "txt"}

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message_category = "warning"

ORGANIZATIONS = ["Army", "Navy", "Air Force", "Police", "Government", "Private Company", "Other"]
DEPARTMENTS = ["Sales", "Engineering", "Procurement", "Finance", "HR", "Logistics", "IT", "Admin"]
PRIORITIES = ["Low", "Medium", "High", "Critical"]
STATUSES = ["Planning", "Active", "On Hold", "Completed", "Delayed"]

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), default="Admin")
    department = db.Column(db.String(80), default="Admin")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    project_name = db.Column(db.String(200), nullable=False)
    contract_number = db.Column(db.String(120), nullable=True)
    organization = db.Column(db.String(80), nullable=False)
    stakeholder = db.Column(db.String(200), nullable=True)
    project_value = db.Column(db.String(80), nullable=True)
    department = db.Column(db.String(80), nullable=False)
    project_manager = db.Column(db.String(120), nullable=True)
    priority = db.Column(db.String(50), default="Medium")
    status = db.Column(db.String(50), default="Planning")
    progress = db.Column(db.Integer, default=0)
    start_date = db.Column(db.Date, nullable=True)
    end_date = db.Column(db.Date, nullable=True)
    description = db.Column(db.Text, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.relationship("User", backref="projects")

class Attachment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("project.id"), nullable=False)
    original_name = db.Column(db.String(255), nullable=False)
    stored_name = db.Column(db.String(255), nullable=False)
    uploaded_by_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    project = db.relationship("Project", backref=db.backref("attachments", cascade="all, delete-orphan"))
    uploaded_by = db.relationship("User")

class Activity(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    actor = db.Column(db.String(150), nullable=False)
    action = db.Column(db.String(255), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey("project.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    project = db.relationship("Project")

class Bulletin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_by = db.Column(db.String(120), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

def parse_date(value):
    if not value:
        return None
    return datetime.strptime(value, "%Y-%m-%d").date()

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def log_activity(action, project=None):
    actor = current_user.name if current_user.is_authenticated else "System"
    db.session.add(Activity(actor=actor, action=action, project=project))
    db.session.commit()

def admin_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "Admin":
            abort(403)
        return func(*args, **kwargs)
    return wrapper

@app.context_processor
def inject_globals():
    return dict(today=date.today(), organizations=ORGANIZATIONS, departments=DEPARTMENTS, priorities=PRIORITIES, statuses=STATUSES)

@app.route("/")
def index():
    return redirect(url_for("dashboard") if current_user.is_authenticated else url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    organization = request.args.get("organization", "")
    priority = request.args.get("priority", "")
    status = request.args.get("status", "")
    query = request.args.get("q", "").strip()

    projects_q = Project.query
    if organization:
        projects_q = projects_q.filter_by(organization=organization)
    if priority:
        projects_q = projects_q.filter_by(priority=priority)
    if status:
        projects_q = projects_q.filter_by(status=status)
    if query:
        like = f"%{query}%"
        projects_q = projects_q.filter(or_(Project.project_name.ilike(like), Project.contract_number.ilike(like), Project.stakeholder.ilike(like)))

    projects = projects_q.order_by(Project.updated_at.desc()).all()
    all_projects = Project.query.all()
    stats = {
        "total": len(all_projects),
        "active": sum(1 for p in all_projects if p.status == "Active"),
        "completed": sum(1 for p in all_projects if p.status == "Completed"),
        "high": sum(1 for p in all_projects if p.priority in ["High", "Critical"]),
        "delayed": sum(1 for p in all_projects if p.status == "Delayed"),
    }
    recent_activity = Activity.query.order_by(Activity.created_at.desc()).limit(8).all()
    bulletins = Bulletin.query.order_by(Bulletin.created_at.desc()).limit(4).all()
    due_soon = Project.query.filter(Project.end_date != None, Project.status != "Completed").order_by(Project.end_date.asc()).limit(6).all()
    return render_template("dashboard.html", projects=projects, stats=stats, recent_activity=recent_activity, bulletins=bulletins, due_soon=due_soon)

@app.route("/projects")
@login_required
def projects():
    organization = request.args.get("organization", "")
    department = request.args.get("department", "")
    priority = request.args.get("priority", "")
    status = request.args.get("status", "")
    query = request.args.get("q", "").strip()
    q = Project.query
    if organization: q = q.filter_by(organization=organization)
    if department: q = q.filter_by(department=department)
    if priority: q = q.filter_by(priority=priority)
    if status: q = q.filter_by(status=status)
    if query:
        like = f"%{query}%"
        q = q.filter(or_(Project.project_name.ilike(like), Project.contract_number.ilike(like), Project.stakeholder.ilike(like)))
    return render_template("projects.html", projects=q.order_by(Project.updated_at.desc()).all())

@app.route("/projects/new", methods=["GET", "POST"])
@login_required
def add_project():
    if request.method == "POST":
        progress = max(0, min(100, int(request.form.get("progress") or 0)))
        project = Project(
            project_name=request.form.get("project_name"),
            contract_number=request.form.get("contract_number"),
            organization=request.form.get("organization"),
            stakeholder=request.form.get("stakeholder"),
            project_value=request.form.get("project_value"),
            department=request.form.get("department"),
            project_manager=request.form.get("project_manager"),
            priority=request.form.get("priority"),
            status=request.form.get("status"),
            progress=progress,
            start_date=parse_date(request.form.get("start_date")),
            end_date=parse_date(request.form.get("end_date")),
            description=request.form.get("description"),
            notes=request.form.get("notes"),
            created_by=current_user,
        )
        db.session.add(project)
        db.session.commit()
        handle_uploads(project)
        log_activity(f"created project {project.project_name}", project)
        flash("Project created successfully.", "success")
        return redirect(url_for("project_detail", project_id=project.id))
    return render_template("project_form.html", project=None, title="Add New Project")

@app.route("/projects/<int:project_id>")
@login_required
def project_detail(project_id):
    project = db.session.get(Project, project_id) or abort(404)
    qr_path = generate_project_qr(project)
    return render_template("project_detail.html", project=project, qr_path=qr_path)

@app.route("/projects/<int:project_id>/edit", methods=["GET", "POST"])
@login_required
def edit_project(project_id):
    project = db.session.get(Project, project_id) or abort(404)
    if request.method == "POST":
        project.project_name = request.form.get("project_name")
        project.contract_number = request.form.get("contract_number")
        project.organization = request.form.get("organization")
        project.stakeholder = request.form.get("stakeholder")
        project.project_value = request.form.get("project_value")
        project.department = request.form.get("department")
        project.project_manager = request.form.get("project_manager")
        project.priority = request.form.get("priority")
        project.status = request.form.get("status")
        project.progress = max(0, min(100, int(request.form.get("progress") or 0)))
        project.start_date = parse_date(request.form.get("start_date"))
        project.end_date = parse_date(request.form.get("end_date"))
        project.description = request.form.get("description")
        project.notes = request.form.get("notes")
        db.session.commit()
        handle_uploads(project)
        log_activity(f"updated project {project.project_name}", project)
        flash("Project updated successfully.", "success")
        return redirect(url_for("project_detail", project_id=project.id))
    return render_template("project_form.html", project=project, title="Edit Project")

@app.route("/projects/<int:project_id>/delete", methods=["POST"])
@login_required
@admin_required
def delete_project(project_id):
    project = db.session.get(Project, project_id) or abort(404)
    name = project.project_name
    db.session.delete(project)
    db.session.commit()
    log_activity(f"deleted project {name}")
    flash("Project deleted.", "success")
    return redirect(url_for("projects"))

@app.route("/attachments/<int:attachment_id>/download")
@login_required
def download_attachment(attachment_id):
    attachment = db.session.get(Attachment, attachment_id) or abort(404)
    return send_from_directory(app.config["UPLOAD_FOLDER"], attachment.stored_name, as_attachment=True, download_name=attachment.original_name)

@app.route("/bulletins", methods=["GET", "POST"])
@login_required
def bulletins():
    if request.method == "POST":
        b = Bulletin(title=request.form.get("title"), body=request.form.get("body"), created_by=current_user.name)
        db.session.add(b)
        db.session.commit()
        log_activity(f"posted bulletin {b.title}")
        return redirect(url_for("bulletins"))
    return render_template("bulletins.html", bulletins=Bulletin.query.order_by(Bulletin.created_at.desc()).all())

@app.route("/calendar")
@login_required
def calendar():
    items = Project.query.filter(Project.end_date != None).order_by(Project.end_date.asc()).all()
    return render_template("calendar.html", projects=items)

@app.route("/reports")
@login_required
def reports():
    projects = Project.query.order_by(Project.organization, Project.priority).all()
    return render_template("reports.html", projects=projects)

@app.route("/employees")
@login_required
@admin_required
def employees():
    return render_template("employees.html", users=User.query.order_by(User.name).all())

def handle_uploads(project):
    files = request.files.getlist("files")
    for file in files:
        if file and file.filename and allowed_file(file.filename):
            original = secure_filename(file.filename)
            stored = f"{uuid.uuid4().hex}_{original}"
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], stored))
            db.session.add(Attachment(project=project, original_name=original, stored_name=stored, uploaded_by=current_user))
    db.session.commit()

def generate_project_qr(project):
    qr_dir = os.path.join(BASE_DIR, "static", "qr")
    os.makedirs(qr_dir, exist_ok=True)
    filename = f"project_{project.id}.svg"
    path = os.path.join(qr_dir, filename)
    public_url = os.environ.get("PUBLIC_BASE_URL", request.url_root.rstrip("/"))
    url = f"{public_url}{url_for('project_detail', project_id=project.id)}"
    segno.make(url).save(path, scale=8, border=2)
    return f"qr/{filename}"

def seed_data():
    if not User.query.filter_by(email="admin@kringroup.com").first():
        admin = User(name="Admin User", email="admin@kringroup.com", password_hash=generate_password_hash("admin123"), role="Admin", department="Admin")
        db.session.add(admin)
        db.session.commit()
    if Project.query.count() == 0:
        admin = User.query.filter_by(email="admin@kringroup.com").first()
        samples = [
            ("KAT UAV System", "KAT-2026-001", "Army", "Royal Thai Army", "12,500,000", "Engineering", "Admin User", "High", "Active", 65),
            ("Dronix ISR Demo", "DRX-2026-014", "Air Force", "Air Force Procurement", "8,200,000", "Sales", "Admin User", "Critical", "Delayed", 40),
            ("Naval Surveillance Package", "NAV-2026-022", "Navy", "Royal Thai Navy", "15,000,000", "Procurement", "Admin User", "Medium", "Planning", 20),
            ("Logistics Tracking Portal", "LOG-2026-006", "Private Company", "KRIN Logistics", "2,500,000", "IT", "Admin User", "Low", "Completed", 100),
        ]
        for name, contract, org, stake, value, dept, manager, prio, status, prog in samples:
            db.session.add(Project(project_name=name, contract_number=contract, organization=org, stakeholder=stake, project_value=value, department=dept, project_manager=manager, priority=prio, status=status, progress=prog, start_date=date(2026,7,1), end_date=date(2026,8,15), created_by=admin))
        db.session.add(Bulletin(title="Welcome to KRINGROUP PORTAL v2", body="Project management dashboard is ready. Add projects, track progress, and generate QR codes.", created_by="System"))
        db.session.commit()

with app.app_context():
    db.create_all()
    seed_data()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
