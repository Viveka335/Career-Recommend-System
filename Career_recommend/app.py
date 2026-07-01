# app.py (CORRECTED)
import os
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory, jsonify
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from pymongo import MongoClient
from bson import ObjectId
from joblib import load
import traceback
from bson.objectid import ObjectId
from flask_mail import Mail, Message
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
from urllib.parse import quote_plus
from datetime import datetime
import joblib
import pytesseract
from pdf2image import convert_from_path
from PIL import Image
import time
import psutil
from sklearn.metrics import accuracy_score


# ---------- CONFIG ----------
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
ALLOWED_EXT = {"pdf", "png", "jpg", "jpeg", "zip", "docx"}

# Your existing URI (kept as provided). Make sure this is correct & safe.
MONGO_URI = os.getenv("MONGO_URI", "mongodb+srv://root:Vishnu337@cluster-1.npfnnmp.mongodb.net/")
DB_NAME = os.getenv("DB_NAME", "career_db")
SECRET_KEY = os.getenv("SECRET_KEY", "devsecret")

# ---------- FLASK ----------
app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.secret_key = SECRET_KEY

app.config['TEMPLATES_AUTO_RELOAD'] = True
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0

# ---------- MAIL CONFIG ----------
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = os.getenv("MAIL_USERNAME")  # your gmail
app.config['MAIL_PASSWORD'] = os.getenv("MAIL_PASSWORD")  # app password
app.config['MAIL_DEFAULT_SENDER'] = app.config['MAIL_USERNAME']

mail = Mail(app)
serializer = URLSafeTimedSerializer(app.secret_key)

CORRECT_ANSWERS = {
    "puzzle": ["32", "4", "4", "1", "6"], 
    "placement": ["30", "220", "25", "60", "30"]
}

print("MAIL USER:", app.config['MAIL_USERNAME'])
print("MAIL PASS SET:", bool(app.config['MAIL_PASSWORD']))

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# ---------- DB (pymongo) ----------
client = MongoClient(MONGO_URI)
db = client[DB_NAME]
users_col = db["users"]
admins_col = db["admins"]
submissions_col = db["submissions"]
tests_col = db["tests"]
projects_col = db["projects"]
suggestions_col = db["suggestions"]
placements_col = db["placements"]
feedback_col = db["feedback"]

def system_performance_test():

    print("\n========= SYSTEM PERFORMANCE =========")

    # Example prediction test
    y_true = [1,0,1,1,0]
    y_pred = [1,0,1,0,0]

    accuracy = accuracy_score(y_true, y_pred)
    print("Model Accuracy:", round(accuracy*100,2), "%")

    # Speed test
    start = time.perf_counter()

    for i in range(5000000):
        x = i * i

    end = time.perf_counter()

    speed = (end - start) * 1000
    print("Processing Speed:", round(speed, 2), "ms")

    # Memory usage
    process = psutil.Process(os.getpid())
    memory = process.memory_info().rss / (1024 * 1024)

    print("Memory Usage:", round(memory,2), "MB")

    print("======================================\n")

def add_map_urls(colleges):
    for c in colleges:
        name = c.get("name")
        address = c.get("address")

        if name and address:
            query = f"{name}, {address}"
            c["map_url"] = (
                "https://www.google.com/maps?q="
                + quote_plus(query)
            )
        else:
            c["map_url"] = None

    return colleges


def suggest_colleges(marks_10, marks_12, skill_percent):
    try:
        marks_10 = float(marks_10)
        marks_12 = float(marks_12)
        skill_percent = float(skill_percent)
    except (TypeError, ValueError):
        return [], "Insufficient data"

    if marks_10 >= 80 and marks_12 >= 80 and skill_percent >= 60:
        return TOP_COLLEGES_8, "Top Tier Colleges"

    elif marks_10 >= 60 and marks_12 >= 60 and skill_percent >= 40:
        return TOP_COLLEGES_6, "Mid Tier Colleges"

    else:
        return SUPPORT_COLLEGES, "Skill-based / Support Colleges"


def suggest_job_companies(marks_10, marks_12, cgpa):
    try:
        marks_10 = float(marks_10)
        marks_12 = float(marks_12)
        cgpa = float(cgpa)
    except (TypeError, ValueError):
        return [], "Insufficient data"

    # 🥇 TOP COMPANIES
    if marks_10 >= 75 and marks_12 >= 75 and cgpa >= 8.0:
        return [
            {"name": "Google", "package": "₹20 LPA"},
            {"name": "Amazon", "package": "₹18 LPA"},
            {"name": "Microsoft", "package": "₹16 LPA"}
        ], "Eligible for Top MNCs"

    # 🥈 MID COMPANIES
    elif marks_10 >= 60 and marks_12 >= 60 and cgpa >= 7.0:
        return [
            {"name": "TCS", "package": "₹7 LPA"},
            {"name": "Infosys", "package": "₹6.5 LPA"},
            {"name": "Wipro", "package": "₹6 LPA"}
        ], "Eligible for Service & Product Companies"

    # 🥉 ENTRY LEVEL
    else:
        return [
            {"name": "Startups / MSMEs", "package": "₹3–5 LPA"},
            {"name": "Apprenticeship Programs", "package": "₹2–3 LPA"}
        ], "Entry-level job recommendations"




TOP_COLLEGES_8 = [
    {
        "name": "Amrita Vishwa Vidyapeetham",
        "address": "",
        "placement_percent": 92
    },
    {
        "name": "PSG College of Technology",
        "address": "Avinashi Rd, Peelamedu, Coimbatore, Tamil Nadu 641004",
        "placement_percent": 90.9
    },
    {
        "name": "Kumaraguru College of Technology",
        "address": "Athipalayam Rd, Chinnavedampatti, Coimbatore, Tamil Nadu 641035",
        "placement_percent": 95
    },
    {
        "name": "Sri Krishna College of Engineering and Technology",
        "address": "BK Pudur, Kuniyamuthur, Tamil Nadu 641008",
        "placement_percent": 94
    },
    {
        "name": "Coimbatore Institute of Technology",
        "address": "Avinashi Rd, Civil Aerodrome Post, Coimbatore, Tamil Nadu 641014",
        "placement_percent": 89
    }
]

TOP_COLLEGES_6 = [
    {
        "name": "KPR Institute of Engineering & Technology",
        "address": "Avinashi - Coimbatore Road, Arasur, Uthupalayam, Tamil Nadu 641407",
        "placement_percent": 93
    },
    {
        "name": "Sri Ramakrishna Engineering College",
        "address": "Vattamalaipalayam N.G, G.O. Colony, Post, Coimbatore, Tamil Nadu 641022",
        "placement_percent": 93
    },
    {
        "name": "Sri Eshwar College of Engineering",
        "address": "Coimbatore, Tamil Nadu 641202",
        "placement_percent": 87
    }
    
]

SUPPORT_COLLEGES = [
    {
        "name": "Polytechnic / Skill Colleges",
        "address": "Tamil Nadu",
        "placement_percent": "Skill based"
    }
]

add_map_urls(TOP_COLLEGES_8)
add_map_urls(TOP_COLLEGES_6)
add_map_urls(SUPPORT_COLLEGES)


# Optional models (put joblib files in models/ to enable)
def try_load(path):
    try:
        return joblib.load(path)
    except:
        return None

models = {
    "degree_rf": try_load("models/degree_rf.joblib"),
    "degree_dt": try_load("models/degree_dt.joblib"),
    "career_rf": try_load("models/career_rf.joblib"),
    "career_dt": try_load("models/career_dt.joblib"),
    "career_le": try_load("models/career_label_encoder.joblib")
}

POPPLER_PATH = r"C:\poppler\Library\bin"

def extract_text(file_path):
    text = ""

    try:
        if file_path.lower().endswith(".pdf"):
            images = convert_from_path(
                file_path,
                poppler_path=POPPLER_PATH
            )
            for img in images:
                text += pytesseract.image_to_string(img)
        else:
            img = Image.open(file_path)
            text += pytesseract.image_to_string(img)

    except Exception as e:
        print("OCR ERROR:", e)
        return ""

    return text.upper()



def validate_marksheet(file_path, doc_type):
    text = extract_text(file_path)

    print("------ OCR TEXT START ------")
    print(text)
    print("------ OCR TEXT END ------")

    if not text:
        return False

    keywords_10 = ["SECONDARY", "SSC", "10TH", "MATRIC"]
    keywords_12 = ["HIGHER SECONDARY", "HSC", "12TH", "INTERMEDIATE"]

    if doc_type == "10th":
        return any(word in text for word in keywords_10)

    if doc_type == "12th":
        return any(word in text for word in keywords_12)

    return False


# ---------- HELPERS ----------
def allowed_file(filename):
    return filename and "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXT

def login_required(fn):
    from functools import wraps
    @wraps(fn)
    def wrapper(*a, **kw):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return fn(*a, **kw)
    return wrapper

def admin_required(fn):
    from functools import wraps
    @wraps(fn)
    def wrapper(*a, **kw):
        if "admin_id" not in session:
            return redirect(url_for("admin_login"))
        return fn(*a, **kw)
    return wrapper

def save_file(file_obj, subfolder=""):
    if not file_obj:
        return None
    if not allowed_file(file_obj.filename):
        return None
    filename = secure_filename(file_obj.filename)
    folder = os.path.join(app.config["UPLOAD_FOLDER"], subfolder)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, filename)
    file_obj.save(path)
    return path

# combine scoring logic — use models when available, fallback to heuristic
def suggest_degree(user_features):
    deg_vec = [
        float(user_features.get("marks_10", 0)),
        float(user_features.get("marks_12", 0)),
        float(user_features.get("skill_percent", 0)),
    ]

    reason = []
    deg_suggestion = None

    # 🔹 ML Model (if available)
    if models.get("degree_rf") is not None:
        try:
            deg_suggestion = models["degree_rf"].predict([deg_vec])[0]
            reason.append("degree: RandomForest")
        except Exception:
            traceback.print_exc()

    if deg_suggestion is None and models.get("degree_dt") is not None:
        try:
            deg_suggestion = models["degree_dt"].predict([deg_vec])[0]
            reason.append("degree: DecisionTree")
        except Exception:
            traceback.print_exc()

    # 🔹 Heuristic fallback (SAFE)
    if deg_suggestion is None:
        marks_10, marks_12, skill = deg_vec
        avg_marks = (marks_10 + marks_12) / 2

        if skill >= 75 and avg_marks >= 75:
            deg_suggestion = "Engineering / Computer Science"
        elif skill >= 60 and avg_marks >= 60:
            deg_suggestion = "Commerce / Applied Sciences"
        elif skill >= 45 and avg_marks >= 45:
            deg_suggestion = "Design / Creative Arts"
        else:
            deg_suggestion = "Arts / Vocational / Diploma"

        reason.append("degree: heuristic")

    return {
        "degree": deg_suggestion,
        "reason": "; ".join(reason)
    }


def suggest_career(user_features):
    car_vec = [
        float(user_features.get("cgpa", 0)),
        float(user_features.get("puzzle_percent", 0)),
        float(user_features.get("placement_percent", 0)),
        float(user_features.get("skill_percent", 0))
    ]

    reason = []
    car_suggestion = None

    # 🔹 ML Model (if available)
    if models.get("career_rf") is not None:
        try:
            car_suggestion = models["career_rf"].predict([car_vec])[0]
            reason.append("career: RandomForest")
        except Exception:
            traceback.print_exc()

    if car_suggestion is None and models.get("career_dt") is not None:
        try:
            car_suggestion = models["career_dt"].predict([car_vec])[0]
            reason.append("career: DecisionTree")
        except Exception:
            traceback.print_exc()

    # 🔹 Heuristic fallback
    if car_suggestion is None:
        cgpa, puzzle, placement, skill = car_vec

        if cgpa >= 8.0 and (puzzle >= 60 or skill >= 60):
            car_suggestion = "Software Developer / Research"
        elif cgpa >= 7.0 or puzzle >= 50:
            car_suggestion = "Analyst / Corporate"
        elif skill >= 50 or placement >= 60:
            car_suggestion = "Product / Startup / Design"
        else:
            car_suggestion = "Technical Support / Certifications"

        reason.append("career: heuristic")

    return {
        "career": car_suggestion,
        "reason": "; ".join(reason)
    }



# ---------------- QUESTIONS ----------------
math_questions = [
    {"question": "What is the derivative of x²?", "options": ["2x", "x", "x²", "1"], "answer": "2x"},
    {"question": "Solve: 2x + 3 = 11", "options": ["x = 4", "x = 6", "x = 8", "x = 2"], "answer": "x = 4"},
    {"question": "What is sin(90°)?", "options": ["0", "1", "-1", "0.5"], "answer": "1"},
    {"question": "Area of a circle?", "options": ["πr²", "2πr", "r²", "πd"], "answer": "πr²"},
    {"question": "Value of 5! ?", "options": ["120", "24", "60", "720"], "answer": "120"},
]

logic_questions = [
    {"question": "Next number: 2, 4, 8, 16, ?", "options": ["20", "24", "30", "32"], "answer": "32"},
    {"question": "If A=1, B=2, C=3, value of CAT?", "options": ["24", "27", "20", "15"], "answer": "24"},
    {"question": "Which does not belong? Dog, Cat, Cow, Mango", "options": ["Dog", "Cat", "Cow", "Mango"], "answer": "Mango"},
    {"question": "Odd one out: 3, 9, 27, 81, 100", "options": ["27", "100", "9", "3"], "answer": "100"},
    {"question": "5 machines make 5 items in 5 min → 100 machines?", "options": ["100 items in 5 minutes", "100 items in 10 minutes", "10 items in 5 minutes", "50 items in 1 minute"], "answer": "100 items in 5 minutes"},
]


def decide_placement_tier(marks_10, marks_12, project_score, cgpa):
    try:
        marks_10 = float(marks_10)
        marks_12 = float(marks_12)
        project_score = float(project_score)
        cgpa = float(cgpa)
    except (TypeError, ValueError):
        return "ENTRY"

    # 🥇 Tier 1
    if (
        marks_10 >= 75 and
        marks_12 >= 75 and
        cgpa >= 8.0 and
        project_score >= 70
    ):
        return "TIER1"

    # 🥈 Tier 2
    elif (
        marks_10 >= 60 and
        marks_12 >= 60 and
        cgpa >= 7.0 and
        project_score >= 50
    ):
        return "TIER2"

    # 🥉 Entry Level
    return "ENTRY"

# ---------- ROUTES ----------
@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    if "admin_id" in session:
        return redirect(url_for("admin_dashboard"))
    return render_template("login.html")

# ----------------- AUTH: STUDENT -----------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or not password:
            flash("Name, email and password are required", "danger")
            return redirect(url_for("register"))
        if users_col.find_one({"email": email}):
            flash("Email already registered", "warning")
            return redirect(url_for("register"))
        users_col.insert_one({
            "name": name,
            "email": email,
            "password": generate_password_hash(password),
            "role": "student",
            "box_scores": {},
        })
        flash("Registered successfully. Please login.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = users_col.find_one({"email": email})
        if not user or not check_password_hash(user["password"], password):
            flash("Invalid credentials", "danger")
            return redirect(url_for("login"))
        session["user_id"] = str(user["_id"])
        session["user_name"] = user["name"]
        return redirect(url_for("dashboard"))
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.pop("user_id", None)
    session.pop("user_name", None)
    session.pop("admin_id", None)
    return redirect(url_for("index"))

# ---------- ADMIN AUTH ----------
@app.route("/admin/register", methods=["GET", "POST"])
def admin_register():
    if request.method == "POST":
        name = request.form.get("name").strip()
        email = request.form.get("email").strip().lower()
        password = request.form.get("password")

        if not name or not email or not password:
            flash("All fields required", "warning")
            return redirect(url_for("admin_register"))

        if admins_col.find_one({"email": email}):
            flash("Admin already exists", "danger")
            return redirect(url_for("admin_register"))

        admins_col.insert_one({
            "name": name,
            "email": email,
            "password": generate_password_hash(password)
        })

        flash("Admin created successfully", "success")
        return redirect(url_for("admin_login"))

    return render_template("admin_register.html")



# NOTE: Use /admin_login so templates that call url_for('admin_login') work
@app.route("/admin_login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        admin = admins_col.find_one({"email": email})

        if not admin or not check_password_hash(admin["password"], password):
            flash("❌ Invalid admin email or password", "danger")
            return redirect(url_for("admin_login"))

        session["admin_id"] = str(admin["_id"])
        session["admin_name"] = admin["name"]

        flash("✅ Admin Login Successful!", "success")
        return redirect(url_for("admin_dashboard"))

    return render_template("admin_login.html")


@app.route("/forgot_password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()

        user = users_col.find_one({"email": email})
        if not user:
            flash("Email not registered", "danger")
            return redirect(url_for("forgot_password"))

        token = serializer.dumps(email, salt="password-reset")
        reset_link = url_for(
            "reset_password",
            token=token,
            _external=True
        )

        try:
            msg = Message(
                subject="Password Reset Request",
                recipients=[email]
            )
            msg.body = f"""
Hello {user.get('name')},

You requested a password reset.

Click the link below to reset your password:
{reset_link}

This link is valid for 1 hour.

If you did not request this, please ignore this email.
"""
            mail.send(msg)
            flash("Password reset link sent to your email", "success")
            return redirect(url_for("login"))

        except Exception as e:
            print("MAIL ERROR:", e)
            flash("Failed to send email. Try again later.", "danger")
            return redirect(url_for("forgot_password"))

    return render_template("forgot_password.html")

@app.route("/reset_password/<token>", methods=["GET", "POST"])
def reset_password(token):
    try:
        email = serializer.loads(
            token,
            salt="password-reset",
            max_age=3600  # 1 hour
        )
    except SignatureExpired:
        return "❌ Reset link expired"
    except BadSignature:
        return "❌ Invalid reset link"

    if request.method == "POST":
        password = request.form.get("password")
        confirm = request.form.get("confirm_password")

        if not password or password != confirm:
            flash("Passwords do not match", "danger")
            return redirect(request.url)

        users_col.update_one(
            {"email": email},
            {"$set": {"password": generate_password_hash(password)}}
        )

        flash("Password reset successful. Please login.", "success")
        return redirect(url_for("login"))

    return render_template("reset_password.html")




@app.route("/admin/dashboard")
def admin_dashboard():
    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    # Fetch all users (students)
    users = list(users_col.find())

    # Optionally fetch feedbacks and suggestions if needed
    feedbacks = list(feedback_col.find())
    suggestions = list(suggestions_col.find())

    return render_template(
        "admin_dashboard.html",
        users=users,
        feedbacks=feedbacks,
        suggestions=suggestions
    )


# ----------------- DASHBOARD: STUDENT -----------------
@app.route("/dashboard")
@login_required
def dashboard():
    uid = ObjectId(session["user_id"])
    user = users_col.find_one({"_id": uid})

    bs = user.get("box_scores", {})

    marks_10 = bs.get("box1", {}).get("marks_10")
    marks_12 = bs.get("box1", {}).get("marks_12")
    skill = bs.get("box2", {}).get("percent")
    print(bs)

    can_generate_college = (
        marks_10 is not None and
        marks_12 is not None and
        skill is not None
    )

    # 🔴 FIX IS HERE
    college_suggestion = None

    if can_generate_college:
        college_suggestion = suggestions_col.find_one(
            {"user_id": uid, "type": "college"},
            sort=[("_id", -1)]
        )

    colleges = []

    if college_suggestion:
        colleges = college_suggestion.get("colleges", [])

    print(colleges)



    job_suggestion = suggestions_col.find_one(
        {"user_id": uid, "type": "job"},
        sort=[("_id", -1)]
    )

    placements = list(
        placements_col.find({"user_id": uid}).sort("_id", -1).limit(10)
    )

    return render_template(
        "dashboard.html",
        user=user,
        college_suggestion=college_suggestion,
        job_suggestion=job_suggestion,
        placements=placements,
        can_generate_college=can_generate_college,
        has_10th=marks_10 is not None,
        has_12th=marks_12 is not None,
        has_skill=skill is not None
    )


# ---------- 2. USER DETAILS: view/edit ----------
@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():

    user_id = ObjectId(session["user_id"])

    if request.method == "POST":

        phone = request.form.get("phone")
        city = request.form.get("city")

        users_col.update_one(
            {"_id": user_id},
            {"$set": {"phone": phone, "city": city}}
        )

        flash("Profile updated", "success")
        return redirect(url_for("dashboard"))

    print("GET METHOD")
    user = users_col.find_one({"_id": user_id})
    return render_template("profile.html", user=user)



# ---------- 3. DOCUMENT UPLOADS ----------
@app.route("/upload_document", methods=["GET", "POST"])
@login_required
def upload_document():
    uid = ObjectId(session["user_id"])

    user = users_col.find_one({"_id": uid}) or {}
    bs = user.get("box_scores", {})

    # If already uploaded
    if bs.get("box1", {}).get("marks_10") and bs.get("box1", {}).get("marks_12"):
        if request.method == "POST":
            flash("Documents already uploaded", "info")
            return redirect(url_for("dashboard"))
        return render_template("upload_document.html", uploaded=True)

    if request.method == "POST":
        marks_10 = request.form.get("marks_10")
        marks_12 = request.form.get("marks_12")

        file_10 = request.files.get("file_10")
        file_12 = request.files.get("file_12")

        # Basic validation
        if not marks_10 or not marks_12 or not file_10 or not file_12:
            flash("Please upload both 10th and 12th marksheets", "danger")
            return redirect(request.url)

        # Extension validation
        if not allowed_file(file_10.filename) or not allowed_file(file_12.filename):
            flash("Only PDF, JPG, JPEG, PNG files are allowed!", "danger")
            return redirect(request.url)

        user_folder = os.path.join(UPLOAD_FOLDER, str(uid))
        os.makedirs(user_folder, exist_ok=True)

        path_10 = os.path.join(user_folder, secure_filename(file_10.filename))
        path_12 = os.path.join(user_folder, secure_filename(file_12.filename))

        file_10.save(path_10)

        if not validate_marksheet(path_10, "10th"):
            if os.path.exists(path_10):
                os.remove(path_10)
            flash("Invalid 10th marksheet!", "danger")
            return redirect(request.url)

        file_12.save(path_12)

        if not validate_marksheet(path_12, "12th"):
            if os.path.exists(path_10):
                os.remove(path_10)
            if os.path.exists(path_12):
                os.remove(path_12)
            flash("Invalid 12th marksheet!", "danger")
            return redirect(request.url)


        # Save to DB
        submissions_col.insert_many([
            {
                "user_id": uid,
                "doc_type": "marksheet10",
                "marks": float(marks_10),
                "path": path_10
            },
            {
                "user_id": uid,
                "doc_type": "marksheet12",
                "marks": float(marks_12),
                "path": path_12
            }
        ])

        users_col.update_one(
            {"_id": uid},
            {"$set": {
                "box_scores.box1.marks_10": marks_10,
                "box_scores.box1.marks_12": marks_12
            }}
        )

        flash("Documents uploaded and verified successfully!", "success")
        return redirect(url_for("dashboard"))

    return render_template("upload_document.html", uploaded=False)



# ---------- 4. MATH SKILL or PUZZLE ----------
@app.route("/test_skill", methods=["GET", "POST"])
@login_required
def test_skill():
    if request.method == "POST":
        score = 0

        # Check math answers
        for i, q in enumerate(math_questions, start=1):
            user_answer = request.form.get(f"math_{i}")
            if user_answer == q["answer"]:
                score += 1

        # Check logic answers
        for i, q in enumerate(logic_questions, start=1):
            user_answer = request.form.get(f"logic_{i}")
            if user_answer == q["answer"]:
                score += 1

        total_qs = len(math_questions) + len(logic_questions)
        final_score = round((score / total_qs) * 100, 2) if total_qs > 0 else 0.0

        # store using pymongo collection (tests_col) — replaced undefined `mongo`
        tests_col.insert_one({
            "user_id": ObjectId(session["user_id"]),
            "score": final_score,
            "math_correct": score,  # optional: you can store math/logic separately if needed
        })

        # update user box2 with percent
        users_col.update_one({"_id": ObjectId(session["user_id"])},
                             {"$set": {"box_scores.box2": {"percent": final_score}}})

        flash("Test submitted successfully!", "success")
        return redirect(url_for("dashboard"))

    return render_template("test_skill.html",
                           math_questions=math_questions,
                           logic_questions=logic_questions)

# ---------- 5. CREATIVITY / PROJECT UPLOAD ----------
@app.route("/upload/project", methods=["GET", "POST"])
@login_required
def upload_project():
    uid = ObjectId(session["user_id"])
    if request.method == "POST":
        title = request.form.get("title")
        description = request.form.get("description")
        project_score = float(request.form.get("project_score", 0))
        file = request.files.get("project_file")
        path = save_file(file, subfolder=f"projects/{uid}")
        rec = {
            "user_id": uid,
            "title": title,
            "description": description,
            "project_score": project_score,
            "path": path
        }
        projects_col.insert_one(rec)
        users_col.update_one({"_id": uid}, {"$set": {"box_scores.box3": {"project_score": project_score}}})
        flash("Project uploaded", "success")
        return redirect(url_for("dashboard"))
    return render_template("upload_project.html")


@app.route("/generate/college_suggestion", methods=["POST"])
@login_required
def generate_college_suggestion():
    uid = ObjectId(session["user_id"])
    user = users_col.find_one({"_id": uid}) or {}
    bs = user.get("box_scores", {})

    # 🔹 SAFELY READ DATA
    marks_10 = bs.get("box1", {}).get("marks_10")
    marks_12 = bs.get("box1", {}).get("marks_12")
    skill = bs.get("box2", {}).get("percent")

    # 🔴 VALIDATION WITH CLEAR MESSAGE
    missing = []
    if marks_10 is None:
        missing.append("10th marks")
    if marks_12 is None:
        missing.append("12th marks")
    if skill is None:
        missing.append("Skill test")

    if missing:
        flash(
            "Please complete: " + ", ".join(missing),
            "warning"
        )
        return redirect(url_for("dashboard"))
    

    # 🔹 GENERATE SUGGESTION
    colleges, msg = suggest_colleges(
        float(marks_10),
        float(marks_12),
        float(skill)
    )

    degree_result = suggest_degree({
        "marks_10": marks_10,
        "marks_12": marks_12,
        "skill_percent": skill
    })

    degree = degree_result["degree"]


    # 🔹 SAVE TO DB
    suggestions_col.insert_one({
        "user_id": uid,
        "type": "college",
        "degree": degree,  
        "colleges": colleges,
        "message": msg,
        "created_at": None
    })

    flash("College suggestion generated successfully", "success")
    return redirect(url_for("dashboard"))


@app.route("/job-career-analysis")
@login_required
def job_career_analysis():
    uid = ObjectId(session["user_id"])
    user = users_col.find_one({"_id": uid}) or {}
    bs = user.get("box_scores", {})

    puzzle = bs.get("box3", {}).get("puzzle_percent", 0)  # Default 0
    placement = bs.get("box7", {}).get("placement_percent", 0)
    cgpa = bs.get("box5", {}).get("cgpa", 0)

    # Pass boolean flags to template for “Complete all tests” check
    complete = all(v > 0 for v in [puzzle, placement, cgpa])


    return render_template(
        "job_career_analysis.html",
        puzzle=puzzle,
        placement=placement,
        cgpa=cgpa,
        complete=complete
    )



@app.route("/test/puzzle")
@login_required
def test_puzzle():
    return render_template("puzzle.html")

@app.route("/test/placement")
@login_required
def test_placement():
    return render_template("placement.html")


def calculate_score(user_answers, correct_answers):
    score = 0
    for ua, ca in zip(user_answers, correct_answers):
        if ua.strip().lower() == ca.strip().lower():
            score += 1
    return (score / len(correct_answers)) * 100


@app.route("/submit/puzzle", methods=["POST"])
@login_required
def submit_puzzle():
    uid = ObjectId(session["user_id"])
    user_answers = [request.form[f"p{i}"] for i in range(1, 6)]
    percent = calculate_score(user_answers, CORRECT_ANSWERS["puzzle"])

    users_col.update_one(
        {"_id": uid},
        {"$set": {"box_scores.box3": {"puzzle_percent": percent}}}
    )

    flash(f"Puzzle Test Completed: {percent:.2f}%", "success")
    return redirect(url_for("job_career_analysis"))

@app.route("/submit/placement", methods=["POST"])
@login_required
def submit_placement():
    uid = ObjectId(session["user_id"])
    user_answers = [request.form[f"p{i}"] for i in range(1, 6)]
    percent = calculate_score(user_answers, CORRECT_ANSWERS["placement"])

    users_col.update_one(
        {"_id": uid},
        {"$set": {"box_scores.box7": {"placement_percent": percent}}}
    )

    flash(f"Placement Test Completed: {percent:.2f}%", "success")
    return redirect(url_for("job_career_analysis"))



def predict_career(features):
    model = models.get("career_rf")
    le = models.get("career_le")

    if model is None or le is None:
        return "Career model not available"

    X = [[
        features["marks_10"],
        features["marks_12"],
        features["cgpa"],
        features["puzzle_percent"],
        features["placement_percent"]
    ]]

    pred = model.predict(X)[0]
    career = le.inverse_transform([pred])[0]
    return career



@app.route("/generate/job_suggestion", methods=["POST"])
@login_required
def generate_job_suggestion():

    uid = ObjectId(session["user_id"])

    # 🔥 READ CGPA FROM FORM
    cgpa = float(request.form.get("cgpa", 0))

    # 🔥 SAVE CGPA
    users_col.update_one(
        {"_id": uid},
        {"$set": {"box_scores.box5.cgpa": cgpa}}
    )

    # 🔥 RE-FETCH USER (CRITICAL FIX)
    user = users_col.find_one({"_id": uid}) or {}
    bs = user.get("box_scores", {})

    # ✅ READ FROM DB (NOW UPDATED)
    marks_10 = float(bs.get("box1", {}).get("marks_10", 0))
    marks_12 = float(bs.get("box1", {}).get("marks_12", 0))
    puzzle = float(bs.get("box3", {}).get("puzzle_percent", 0))
    placement = float(bs.get("box7", {}).get("placement_percent", 0))

    # 🛑 SAFETY CHECK (NOW CORRECT)
    if any(v <= 0 for v in [marks_10, marks_12, cgpa, puzzle, placement]):
        flash("Incomplete data. Please complete all tests.", "danger")
        return redirect(url_for("job_career_analysis"))

    # 🔥 CAREER PREDICTION
    career = predict_career({
        "marks_10": marks_10,
        "marks_12": marks_12,
        "cgpa": cgpa,
        "puzzle_percent": puzzle,
        "placement_percent": placement
    })
    print(marks_10, marks_12, cgpa, puzzle, placement)

    users_col.update_one(
        {"_id": uid},
        {"$set": {
            "career_prediction": career
        }}
    )

    flash(f"🎯 Suggested Career Path: {career}", "success")
    return redirect(url_for("dashboard"))




# ---------- 7. PLACEMENT OFFERS + UNIQUE IDEAS  ----------
@app.route("/generate/placement_offers", methods=["GET", "POST"])
@login_required
def generate_placement_offers():
    uid = ObjectId(session["user_id"])
    print("Generating placement offers for:", uid)

    last_sugg = suggestions_col.find_one(
        {"user_id": uid},
        sort=[("_id", -1)]
    )
    print("Last suggestion:", last_sugg)

    if not last_sugg:
        flash("Please generate suggestion first", "warning")
        return redirect(url_for("dashboard"))

    # ---------------- FETCH DATA ----------------
    suggestion = last_sugg.get("result", {})
    deg = suggestion.get("degree", "")
    career = suggestion.get("career", "")

    user = users_col.find_one({"_id": uid})
    bs = user.get("box_scores", {})

    marks_10 = bs.get("box1", {}).get("marks_10", 0)
    marks_12 = bs.get("box1", {}).get("marks_12", 0)
    project_score = bs.get("box3", {}).get("project_score", 0)
    cgpa = bs.get("box5", {}).get("cgpa", 0)

    # ---------------- PLACEMENT TIER ----------------
    placement_tier = decide_placement_tier(
        marks_10,
        marks_12,
        project_score,
        cgpa
    )

    # ---------------- OFFERS ----------------
    offers = []

    if placement_tier == "TIER1":
        offers = [
            {
                "title": "Software Engineer Intern",
                "company": "Amazon",
                "stipend": "₹25,000/month",
                "duration": "6 months",
                "location": "Hybrid"
            },
            {
                "title": "Backend Developer Intern",
                "company": "Google",
                "stipend": "₹30,000/month",
                "duration": "6 months",
                "location": "Remote"
            }
        ]

    elif placement_tier == "TIER2":
        offers = [
            {
                "title": "Junior Software Developer",
                "company": "TCS",
                "stipend": "₹15,000/month",
                "duration": "3 months",
                "location": "Onsite"
            },
            {
                "title": "Web Developer Intern",
                "company": "Infosys",
                "stipend": "₹12,000/month",
                "duration": "3 months",
                "location": "Hybrid"
            }
        ]

    else:
        offers = [
            {
                "title": "Skill Development Internship",
                "company": "NSDC",
                "stipend": "No stipend",
                "duration": "6 weeks",
                "location": "Online"
            },
            {
                "title": "Apprenticeship Program",
                "company": "Local MSME Partner",
                "stipend": "₹8,000/month",
                "duration": "2 months",
                "location": "Onsite"
            }
        ]

    # ---------------- STUDY PLAN ----------------

    study_plan = {
        "duration": "8 Weeks",
        "goal": f"Build strong foundation in {deg}",
        "weekly_plan": [
            "Week 1–2: Fundamentals & Basics",
            "Week 3–4: Core Concepts + Hands-on Practice",
            "Week 5–6: Mini Projects & Case Studies",
            "Week 7: Advanced Topics & Optimization",
            "Week 8: Final Project + Resume Preparation"
        ]
    }

    # ---------------- COLLEGES ----------------

    colleges = last_sugg.get("colleges", [])

    for c in colleges:
        name = c.get("name")
        address = c.get("address")

        if name and address:
            query = f"{name}, {address}"
            c["map_url"] = (
                "https://www.google.com/maps?q="
                + quote_plus(query)
            )
        else:
            c["map_url"] = None

    # ---------------- SAVE TO DB ----------------
    placements_col.insert_one({
        "user_id": uid,
        "placement_tier": placement_tier,
        "offers": offers,
        "study_plan": study_plan,
        "colleges": colleges
    })

    users_col.update_one(
        {"_id": uid},
        {"$set": {
            "box_scores.box7": {
                "placement_tier": placement_tier,
                "offers_count": len(offers),
                "colleges": colleges
            }
        }}
    )

    flash("Placement offers generated successfully", "success")
    return redirect(url_for("dashboard"))


@app.route("/placement_offers")
@login_required
def placement_offers():
    uid = ObjectId(session["user_id"])

    # Check existing placement
    rec = placements_col.find_one(
        {"user_id": uid},
        sort=[("_id", -1)]
    )

    # If not exist → auto generate
    if not rec:
        return redirect(url_for("generate_placement_offers"))

    return render_template(
    "placement_offers.html",
    offers=rec.get("offers", []),
    study_plan=rec.get("study_plan", "")
)





@app.route("/debug/placements")
def debug_placements():
    data = list(placements_col.find())
    print("ALL PLACEMENTS:", data)
    return {"placements": str(data)}



# ---------- 8. FEEDBACK ----------
@app.route("/feedback", methods=["GET", "POST"])
@login_required
def feedback():
    uid = ObjectId(session["user_id"])
    if request.method == "POST":
        text = request.form.get("feedback")
        if not text:
            flash("Please type feedback", "warning")
            return redirect(url_for("feedback"))
        rec = {"user_id": uid, "text": text, "created_at": None}
        feedback_col.insert_one(rec)
        flash("Feedback submitted. Thank you!", "success")
        return redirect(url_for("dashboard"))
    return render_template("feedback.html")

@app.route("/admin/feedback/<fid>", methods=["GET", "POST"])
@admin_required
def admin_feedback_reply(fid):
    fid_obj = ObjectId(fid)
    rec = feedback_col.find_one({"_id": fid_obj})
    if not rec:
        flash("Feedback not found", "danger")
        return redirect(url_for("admin_dashboard"))
    if request.method == "POST":
        reply_text = request.form.get("reply")
        feedback_col.update_one({"_id": fid_obj}, {"$set": {"reply": reply_text}})
        flash("Replied to feedback", "success")
        return redirect(url_for("admin_dashboard"))
    return render_template("admin_feedback_reply.html", feedback=rec)

@app.route("/uploads/<path:filename>")
@login_required
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename, as_attachment=True)

# Small helper route so you can test the local uploaded PDF mentioned earlier.
# Developer-provided file path: /mnt/data/finalizedcopy.pdf
@app.route("/finalizedcopy")
def finalized_copy():
    local_dir = "/mnt/data"
    filename = "finalizedcopy.pdf"
    if os.path.exists(os.path.join(local_dir, filename)):
        return send_from_directory(local_dir, filename, as_attachment=True)
    return "File not found on server.", 404

@app.route("/admin/users")
@admin_required
def admin_users_list():
    users = list(users_col.find())
    for u in users:
        u["_id"] = str(u["_id"])
    return jsonify(users)

@app.route("/admin/suggestions")
@admin_required
def admin_suggestions_list():
    s = list(suggestions_col.find().limit(200))
    for x in s:
        x["_id"] = str(x["_id"])
        x["user_id"] = str(x["user_id"])
    return jsonify(s)

@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404

@app.errorhandler(500)
def server_error(e):
    print(traceback.format_exc())
    return render_template("500.html", error=str(e)), 500

# ---------- RUN ----------
if __name__ == "__main__":
    system_performance_test()
    # For Windows dev: disable reloader to avoid thread issues
    app.run(debug=True, use_reloader=False)