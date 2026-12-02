import json
import os
import sqlite3
from pathlib import Path
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "training.db"
with (BASE_DIR / "catalog_data.json").open(encoding="utf-8") as f:
    CATALOG = json.load(f)
COURSES = CATALOG["courses"]
COURSE_BY_ID = {course["id"]: course for course in COURSES}
QUIZ_SPECS = CATALOG["quiz_specs"]
CHALLENGES = CATALOG["coding_challenges"]
CHALLENGE_BY_ID = {challenge["id"]: challenge for challenge in CHALLENGES}

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "local-development-only-change-before-deployment")
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with get_db() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            score INTEGER NOT NULL,
            total INTEGER NOT NULL,
            topic TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS lesson_progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            course_id TEXT NOT NULL,
            lesson_id TEXT NOT NULL,
            completed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, course_id, lesson_id),
            FOREIGN KEY(user_id) REFERENCES users(id)
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS coding_submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            challenge_id TEXT NOT NULL,
            language TEXT NOT NULL,
            code TEXT NOT NULL,
            notes TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )""")
        db.execute("CREATE INDEX IF NOT EXISTS idx_results_user_created ON results(user_id, created_at)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_progress_user ON lesson_progress(user_id)")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to save training progress.", "info")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def user_progress(user_id):
    with get_db() as db:
        lessons = db.execute("SELECT course_id, lesson_id FROM lesson_progress WHERE user_id=?", (user_id,)).fetchall()
        results = db.execute("SELECT * FROM results WHERE user_id=? ORDER BY id DESC", (user_id,)).fetchall()
        submissions = db.execute("SELECT COUNT(*) FROM coding_submissions WHERE user_id=?", (user_id,)).fetchone()[0]
    done = {(row["course_id"], row["lesson_id"]) for row in lessons}
    per_course = {}
    for course in COURSES:
        count = sum(1 for lesson in course["lessons"] if (course["id"], lesson["id"]) in done)
        per_course[course["id"]] = {"done": count, "total": len(course["lessons"]), "percent": round(100*count/max(1,len(course["lessons"]))) }
    return done, per_course, results, submissions


def recommendations(results, per_course):
    # Transparent rule-based recommendation engine: uses recent topic accuracy and course completion.
    scores = {}
    for row in results:
        if row["topic"] in ("Overall", "Coding Lab"):
            continue
        scores.setdefault(row["topic"], []).append(100 * row["score"] / max(1, row["total"]))
    weak = sorted(((sum(vals)/len(vals), topic) for topic, vals in scores.items()), key=lambda x: x[0])
    recs = [f"Review {topic}: recent assessment average {avg:.0f}%" for avg, topic in weak if avg < 75][:3]
    if len(recs) < 3:
        for course in sorted(COURSES, key=lambda c: per_course[c["id"]]["percent"]):
            if per_course[course["id"]]["percent"] < 100 and course["title"] not in " ".join(recs):
                recs.append(f"Continue {course['title']}: {per_course[course['id']]['done']}/{per_course[course['id']]['total']} lessons complete")
            if len(recs) >= 3:
                break
    return recs or ["Try an advanced coding challenge", "Take a course assessment", "Review your learning analytics"]


def make_questions(course_id=None, level=None):
    questions = []
    for topic, items in QUIZ_SPECS.items():
        if course_id and topic != course_id:
            continue
        for idx, item in enumerate(items):
            qlevel, prompt, options, answer_idx, explanation = item
            if level and qlevel != level:
                continue
            questions.append({"id": f"{topic}-{idx}", "topic": COURSE_BY_ID[topic]["title"], "course_id": topic,
                             "difficulty": qlevel, "question": prompt, "options": options,
                             "answer": options[answer_idx], "explanation": explanation})
    return questions


@app.route("/")
def home():
    # Original landing page template is intentionally retained from the user's supplied project.
    return render_template("index.html", courses=COURSES)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 8:
            flash("Enter your name and email, and use a password of at least 8 characters.", "error")
            return render_template("register.html")
        try:
            with get_db() as db:
                cur = db.execute("INSERT INTO users(name,email,password_hash) VALUES(?,?,?)", (name, email, generate_password_hash(password)))
                session.clear(); session["user_id"] = cur.lastrowid; session["user_name"] = name
            flash("Account created successfully.", "success")
            return redirect(url_for("dashboard"))
        except sqlite3.IntegrityError:
            flash("An account with that email already exists. Please log in.", "error")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        with get_db() as db:
            user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear(); session["user_id"] = user["id"]; session["user_name"] = user["name"]
            next_url = request.args.get("next", "")
            if next_url.startswith("/") and not next_url.startswith("//"):
                return redirect(next_url)
            return redirect(url_for("dashboard"))
        flash("Incorrect email or password.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear(); flash("You have been logged out.", "info")
    return redirect(url_for("home"))

@app.route("/dashboard")
@login_required
def dashboard():
    done, per_course, results, submissions = user_progress(session["user_id"])
    scored = [r for r in results if r["topic"] == "Overall" or r["topic"] == "Coding Lab"]
    attempts = len(scored)
    avg = round(sum(100*r["score"]/max(1,r["total"]) for r in scored)/attempts) if attempts else 0
    best = max((round(100*r["score"]/max(1,r["total"])) for r in scored), default=0)
    return render_template("dashboard.html", user=session.get("user_name", "Learner"), courses=COURSES,
        per_course=per_course, total_attempts=attempts, avg=avg, best=best, recs=recommendations(results,per_course),
        completed_lessons=len(done), coding_submissions=submissions)

@app.route("/training")
@login_required
def training():
    return redirect(url_for("courses"))

@app.route("/courses")
@login_required
def courses():
    done, per_course, results, submissions = user_progress(session["user_id"])
    categories = sorted(set(c["category"] for c in COURSES))
    return render_template("courses.html", courses=COURSES, per_course=per_course, categories=categories)

@app.route("/course/<course_id>")
@login_required
def course_detail(course_id):
    course = COURSE_BY_ID.get(course_id)
    if not course: abort(404)
    done, per_course, results, submissions = user_progress(session["user_id"])
    lessons = []
    for lesson in course["lessons"]:
        lessons.append({**lesson, "completed": (course_id, lesson["id"]) in done})
    return render_template("course_detail.html", course=course, lessons=lessons, progress=per_course[course_id])

@app.route("/lesson/<course_id>/<lesson_id>", methods=["GET", "POST"])
@login_required
def lesson_detail(course_id, lesson_id):
    course = COURSE_BY_ID.get(course_id)
    if not course: abort(404)
    lesson = next((l for l in course["lessons"] if l["id"] == lesson_id), None)
    if not lesson: abort(404)
    if request.method == "POST":
        with get_db() as db:
            db.execute("INSERT OR IGNORE INTO lesson_progress(user_id,course_id,lesson_id) VALUES(?,?,?)", (session["user_id"], course_id, lesson_id))
        flash("Lesson marked complete. Your learning progress has been saved.", "success")
        next_lesson = next((l for l in course["lessons"] if l["id"] != lesson_id and int(l["id"].split('-')[-1]) > int(lesson_id.split('-')[-1])), None)
        return redirect(url_for("lesson_detail", course_id=course_id, lesson_id=next_lesson["id"]) if next_lesson else url_for("course_detail", course_id=course_id))
    done, per_course, results, submissions = user_progress(session["user_id"])
    idx = next(i for i,l in enumerate(course["lessons"]) if l["id"] == lesson_id)
    prev_lesson = course["lessons"][idx-1] if idx > 0 else None
    next_lesson = course["lessons"][idx+1] if idx+1 < len(course["lessons"]) else None
    return render_template("lesson.html", course=course, lesson=lesson, prev_lesson=prev_lesson, next_lesson=next_lesson,
                           completed=(course_id, lesson_id) in done, lesson_number=idx+1, lesson_total=len(course["lessons"]))

@app.route("/assessment")
@login_required
def assessment():
    return redirect(url_for("assessments"))

@app.route("/assessments")
@login_required
def assessments():
    done, per_course, results, submissions = user_progress(session["user_id"])
    return render_template("assessments.html", courses=COURSES, per_course=per_course, challenge_count=len(CHALLENGES), question_count=sum(len(v) for v in QUIZ_SPECS.values()))

@app.route("/assessment/<course_id>", methods=["GET", "POST"])
@login_required
def course_assessment(course_id):
    course = COURSE_BY_ID.get(course_id)
    if not course or course_id not in QUIZ_SPECS: abort(404)
    level = request.args.get("level", "All")
    if level not in ("All", "Beginner", "Intermediate", "Advanced"): level = "All"
    questions = make_questions(course_id, None if level == "All" else level)
    if request.method == "POST":
        score = 0; topic_totals = {}
        review = []
        for q in questions:
            selected = request.form.get(q["id"], "")
            correct = selected == q["answer"]
            score += int(correct)
            topic_totals.setdefault(q["difficulty"], [0,0]); topic_totals[q["difficulty"]][1] += 1
            topic_totals[q["difficulty"]][0] += int(correct)
            review.append({**q, "selected": selected, "correct": correct})
        with get_db() as db:
            db.execute("INSERT INTO results(user_id,score,total,topic) VALUES(?,?,?,?)", (session["user_id"], score, len(questions), course["title"]))
        return render_template("assessment_result.html", score=score, total=len(questions), percent=round(100*score/max(1,len(questions))), topic_totals=topic_totals, review=review, course=course)
    return render_template("course_assessment.html", course=course, questions=questions, level=level)

@app.route("/coding-lab")
@login_required
def coding_lab():
    return render_template("coding_lab.html", challenges=CHALLENGES, courses=COURSE_BY_ID)

@app.route("/coding-lab/<challenge_id>", methods=["GET", "POST"])
@login_required
def coding_challenge(challenge_id):
    challenge = CHALLENGE_BY_ID.get(challenge_id)
    if not challenge: abort(404)
    submitted = False
    code = challenge["starter"]
    notes = ""
    if request.method == "POST":
        code = request.form.get("code", "")[:20000]
        notes = request.form.get("notes", "").strip()[:3000]
        with get_db() as db:
            db.execute("INSERT INTO coding_submissions(user_id,challenge_id,language,code,notes) VALUES(?,?,?,?,?)",
                       (session["user_id"], challenge_id, challenge["language"], code, notes))
        submitted = True
        flash("Your solution draft has been saved. Review the reference solution and test cases below.", "success")
    with get_db() as db:
        history = db.execute("SELECT created_at, notes FROM coding_submissions WHERE user_id=? AND challenge_id=? ORDER BY id DESC LIMIT 5", (session["user_id"], challenge_id)).fetchall()
    return render_template("coding_challenge.html", challenge=challenge, code=code, notes=notes, submitted=submitted, history=history)

@app.route("/progress")
@login_required
def progress():
    done, per_course, results, submissions = user_progress(session["user_id"])
    return render_template("progress.html", results=results, recs=recommendations(results,per_course), courses=COURSES, per_course=per_course,
                           completed_lessons=len(done), total_lessons=sum(len(c["lessons"]) for c in COURSES), coding_submissions=submissions)

@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", code=404, message="The page or course you requested could not be found."), 404

@app.errorhandler(500)
def server_error(error):
    return render_template("error.html", code=500, message="Something went wrong. Check the terminal for details and try again."), 500

init_db()

if __name__ == "__main__":
    # Local development only. For deployment, use a production WSGI server and set SECRET_KEY.
    app.run(debug=os.environ.get("FLASK_DEBUG", "0") == "1")
