"""Software Engineering Quiz Game - Flask application.

Roles: student (takes quizzes), faculty (manages questions, views reports),
admin (manages users, topics and settings; also has faculty rights).
"""
import os
import random
import secrets
from datetime import datetime, timezone
from functools import wraps

from flask import (Blueprint, Flask, abort, flash, g, jsonify, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import db
from db import get_db

bp = Blueprint("main", __name__)
ROLES = ("student", "faculty", "admin")
STAFF = ("faculty", "admin")


# ----------------------------------------------------------------------------- helpers
def now():
    return datetime.now(timezone.utc)


def now_iso():
    return now().isoformat(timespec="seconds")


def performance_label(pct):
    if pct >= 90:
        return "Excellent performance"
    if pct >= 70:
        return "Good performance"
    if pct >= 50:
        return "Average performance"
    return "Needs improvement"


def percentage(score, total):
    return round(100.0 * (score or 0) / total, 1) if total else 0.0


def setting_int(key, default):
    row = get_db().execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    try:
        return int(row["value"]) if row else default
    except ValueError:
        return default


def safe_next(target):
    """Only allow redirects to local paths (prevents open redirects)."""
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return url_for("main.index")


def login_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                return redirect(url_for("main.login", next=request.path))
            if roles and g.user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def api_login_required(*roles):
    """Like login_required, but answers with JSON errors instead of redirects."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                return jsonify(error="authentication required"), 401
            if roles and g.user["role"] not in roles:
                return jsonify(error="forbidden"), 403
            return view(*args, **kwargs)
        return wrapped
    return decorator


@bp.before_app_request
def load_user_and_check_csrf():
    user_id = session.get("user_id")
    g.user = None
    if user_id:
        g.user = get_db().execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
    if request.method == "POST":
        token = session.get("csrf_token")
        if not token or token != request.form.get("csrf_token"):
            abort(400, "Invalid or missing CSRF token.")


@bp.app_context_processor
def inject_globals():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return {"csrf_token": session["csrf_token"], "current_user": g.get("user")}


# ----------------------------------------------------------------------------- authentication
@bp.route("/")
def index():
    return redirect(url_for("main.dashboard" if g.user else "main.login"))


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        error = None
        if not name or not email or "@" not in email:
            error = "Enter your name and a valid email address."
        elif len(password) < 6:
            error = "Password must be at least 6 characters."
        elif get_db().execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            error = "An account with this email already exists."
        if error:
            flash(error, "danger")
        else:
            get_db().execute(
                "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'student')",
                (name, email, generate_password_hash(password)))
            get_db().commit()
            flash("Account created. Please log in.", "success")
            return redirect(url_for("main.login"))
    return render_template("register.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "danger")
        else:
            session.clear()
            session["user_id"] = user["user_id"]
            session["csrf_token"] = secrets.token_hex(16)
            return redirect(safe_next(request.args.get("next")))
    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.login"))


# ----------------------------------------------------------------------------- student: dashboard
@bp.route("/dashboard")
@login_required()
def dashboard():
    conn = get_db()
    topics = conn.execute(
        """SELECT t.topic_id, t.topic_name, t.description, COUNT(q.question_id) AS n_questions
           FROM topics t LEFT JOIN questions q ON q.topic_id = t.topic_id
           GROUP BY t.topic_id ORDER BY t.topic_name""").fetchall()
    recent = conn.execute(
        """SELECT a.attempt_id, t.topic_name, a.score, a.total, a.start_time
           FROM quiz_attempts a JOIN topics t ON t.topic_id = a.topic_id
           WHERE a.user_id = ? AND a.end_time IS NOT NULL
           ORDER BY a.attempt_id DESC LIMIT 5""", (g.user["user_id"],)).fetchall()
    return render_template("dashboard.html", topics=topics, recent=recent, percentage=percentage,
                           per_quiz=setting_int("questions_per_quiz", 5),
                           minutes=setting_int("time_limit_minutes", 10))


@bp.route("/history")
@login_required("student")
def history():
    conn = get_db()
    attempts = conn.execute(
        """SELECT a.attempt_id, t.topic_name, a.score, a.total, a.start_time
           FROM quiz_attempts a JOIN topics t ON t.topic_id = a.topic_id
           WHERE a.user_id = ? AND a.end_time IS NOT NULL ORDER BY a.attempt_id DESC""",
        (g.user["user_id"],)).fetchall()
    summary = conn.execute(
        """SELECT t.topic_name, COUNT(*) AS attempts,
                  ROUND(AVG(100.0 * a.score / a.total), 1) AS avg_pct,
                  ROUND(MAX(100.0 * a.score / a.total), 1) AS best_pct
           FROM quiz_attempts a JOIN topics t ON t.topic_id = a.topic_id
           WHERE a.user_id = ? AND a.end_time IS NOT NULL
           GROUP BY t.topic_id ORDER BY avg_pct ASC""", (g.user["user_id"],)).fetchall()
    return render_template("history.html", attempts=attempts, summary=summary,
                           percentage=percentage)


# ----------------------------------------------------------------------------- quiz engine
def seconds_left(attempt):
    started = datetime.fromisoformat(attempt["start_time"])
    return attempt["time_limit_sec"] - int((now() - started).total_seconds())


def finalize_attempt(attempt_id):
    """Evaluate answers, store score and close the attempt (safe to call more than once)."""
    conn = get_db()
    attempt = conn.execute("SELECT * FROM quiz_attempts WHERE attempt_id = ?",
                           (attempt_id,)).fetchone()
    if attempt is None or attempt["end_time"] is not None:
        return
    rows = conn.execute(
        """SELECT a.answer_id, o.is_correct FROM attempt_answers a
           LEFT JOIN options o ON o.option_id = a.selected_option_id
           WHERE a.attempt_id = ?""", (attempt_id,)).fetchall()
    correct = 0
    for row in rows:
        is_correct = 1 if row["is_correct"] else 0
        correct += is_correct
        conn.execute("UPDATE attempt_answers SET is_correct = ? WHERE answer_id = ?",
                     (is_correct, row["answer_id"]))
    conn.execute("UPDATE quiz_attempts SET score = ?, end_time = ? WHERE attempt_id = ?",
                 (correct * attempt["marks_per_question"], now_iso(), attempt_id))
    conn.commit()


def owned_attempt(attempt_id):
    attempt = get_db().execute("SELECT * FROM quiz_attempts WHERE attempt_id = ?",
                               (attempt_id,)).fetchone()
    if attempt is None:
        abort(404)
    if attempt["user_id"] != g.user["user_id"]:
        abort(403)
    return attempt


@bp.route("/quiz/start/<int:topic_id>", methods=["POST"])
@login_required("student")
def start_quiz(topic_id):
    conn = get_db()
    if conn.execute("SELECT 1 FROM topics WHERE topic_id = ?", (topic_id,)).fetchone() is None:
        abort(404)
    ids = [r["question_id"] for r in conn.execute(
        """SELECT q.question_id FROM questions q WHERE q.topic_id = ?
           AND (SELECT COUNT(*) FROM options o WHERE o.question_id = q.question_id) >= 2
           AND (SELECT COUNT(*) FROM options o
                WHERE o.question_id = q.question_id AND o.is_correct = 1) = 1""", (topic_id,))]
    if not ids:
        flash("This topic has no questions yet.", "warning")
        return redirect(url_for("main.dashboard"))
    chosen = random.sample(ids, min(setting_int("questions_per_quiz", 5), len(ids)))
    marks = setting_int("marks_per_question", 1)
    attempt_id = conn.execute(
        """INSERT INTO quiz_attempts (user_id, topic_id, start_time, total, marks_per_question,
                                      time_limit_sec) VALUES (?, ?, ?, ?, ?, ?)""",
        (g.user["user_id"], topic_id, now_iso(), len(chosen) * marks, marks,
         setting_int("time_limit_minutes", 10) * 60)).lastrowid
    conn.executemany(
        "INSERT INTO attempt_answers (attempt_id, question_id, position) VALUES (?, ?, ?)",
        [(attempt_id, qid, i + 1) for i, qid in enumerate(chosen)])
    conn.commit()
    return redirect(url_for("main.quiz", attempt_id=attempt_id, q=1))


@bp.route("/quiz/<int:attempt_id>")
@login_required("student")
def quiz(attempt_id):
    attempt = owned_attempt(attempt_id)
    if attempt["end_time"] is not None:
        return redirect(url_for("main.result", attempt_id=attempt_id))
    left = seconds_left(attempt)
    if left <= 0:
        finalize_attempt(attempt_id)
        flash("Time is up. Your quiz was submitted automatically.", "warning")
        return redirect(url_for("main.result", attempt_id=attempt_id))
    conn = get_db()
    count = conn.execute("SELECT COUNT(*) FROM attempt_answers WHERE attempt_id = ?",
                         (attempt_id,)).fetchone()[0]
    pos = min(max(request.args.get("q", 1, type=int), 1), count)
    row = conn.execute(
        """SELECT a.question_id, a.selected_option_id, q.question_text
           FROM attempt_answers a JOIN questions q ON q.question_id = a.question_id
           WHERE a.attempt_id = ? AND a.position = ?""", (attempt_id, pos)).fetchone()
    # is_correct is deliberately NOT selected: answers are never sent before submission.
    options = conn.execute("SELECT option_id, option_text FROM options WHERE question_id = ? "
                           "ORDER BY option_id", (row["question_id"],)).fetchall()
    answered = conn.execute("SELECT COUNT(*) FROM attempt_answers WHERE attempt_id = ? "
                            "AND selected_option_id IS NOT NULL", (attempt_id,)).fetchone()[0]
    topic = conn.execute("SELECT topic_name FROM topics WHERE topic_id = ?",
                         (attempt["topic_id"],)).fetchone()
    return render_template("quiz.html", attempt=attempt, row=row, options=options,
                           pos=pos, count=count, answered=answered, left=left, topic=topic)


@bp.route("/quiz/answer/<int:attempt_id>", methods=["POST"])
@login_required("student")
def answer(attempt_id):
    attempt = owned_attempt(attempt_id)
    if attempt["end_time"] is not None:
        return redirect(url_for("main.result", attempt_id=attempt_id))
    if seconds_left(attempt) <= 0:
        finalize_attempt(attempt_id)
        return redirect(url_for("main.result", attempt_id=attempt_id))
    pos = request.form.get("q", type=int)
    action = request.form.get("action", "next")
    conn = get_db()
    row = conn.execute(
        "SELECT answer_id, question_id FROM attempt_answers WHERE attempt_id = ? AND position = ?",
        (attempt_id, pos)).fetchone()
    if row is None:
        abort(400, "Invalid question position.")
    option_id = request.form.get("option_id", type=int)
    if option_id is not None:
        valid = conn.execute("SELECT 1 FROM options WHERE option_id = ? AND question_id = ?",
                             (option_id, row["question_id"])).fetchone()
        if valid is None:
            abort(400, "Selected option does not belong to this question.")
    conn.execute("UPDATE attempt_answers SET selected_option_id = ? WHERE answer_id = ?",
                 (option_id, row["answer_id"]))
    conn.commit()
    if action == "submit":
        finalize_attempt(attempt_id)
        return redirect(url_for("main.result", attempt_id=attempt_id))
    count = conn.execute("SELECT COUNT(*) FROM attempt_answers WHERE attempt_id = ?",
                         (attempt_id,)).fetchone()[0]
    next_pos = max(1, min(count, pos + (1 if action == "next" else -1)))
    return redirect(url_for("main.quiz", attempt_id=attempt_id, q=next_pos))


@bp.route("/result/<int:attempt_id>")
@login_required()
def result(attempt_id):
    attempt = get_db().execute(
        """SELECT a.*, t.topic_name, u.name AS student
           FROM quiz_attempts a JOIN topics t ON t.topic_id = a.topic_id
           JOIN users u ON u.user_id = a.user_id WHERE a.attempt_id = ?""",
        (attempt_id,)).fetchone()
    if attempt is None:
        abort(404)
    if attempt["user_id"] != g.user["user_id"] and g.user["role"] not in STAFF:
        abort(403)
    if attempt["end_time"] is None:
        return redirect(url_for("main.quiz", attempt_id=attempt_id))
    review = get_db().execute(
        """SELECT a.position, q.question_text, a.is_correct,
                  chosen.option_text AS selected_text, correct.option_text AS correct_text
           FROM attempt_answers a
           JOIN questions q ON q.question_id = a.question_id
           LEFT JOIN options chosen ON chosen.option_id = a.selected_option_id
           LEFT JOIN options correct ON correct.question_id = q.question_id AND correct.is_correct = 1
           WHERE a.attempt_id = ? ORDER BY a.position""", (attempt_id,)).fetchall()
    correct_count = sum(1 for item in review if item["is_correct"])
    pct = percentage(attempt["score"], attempt["total"])
    return render_template("result.html", attempt=attempt, review=review, correct=correct_count,
                           pct=pct, label=performance_label(pct))


# ----------------------------------------------------------------------------- faculty: question bank
@bp.route("/questions")
@login_required(*STAFF)
def questions():
    conn = get_db()
    topics = conn.execute("SELECT topic_id, topic_name FROM topics ORDER BY topic_name").fetchall()
    topic_id = request.args.get("topic_id", type=int)
    difficulty = request.args.get("difficulty", "").strip()
    sql = """SELECT q.question_id, q.question_text, q.difficulty, t.topic_name
             FROM questions q JOIN topics t ON t.topic_id = q.topic_id WHERE 1 = 1"""
    params = []
    if topic_id:
        sql += " AND q.topic_id = ?"
        params.append(topic_id)
    if difficulty in ("Easy", "Medium", "Hard"):
        sql += " AND q.difficulty = ?"
        params.append(difficulty)
    sql += " ORDER BY t.topic_name, q.question_id DESC"
    rows = conn.execute(sql, params).fetchall()
    return render_template("questions.html", topics=topics, rows=rows,
                           topic_id=topic_id, difficulty=difficulty)


def question_form_data(question_id=None):
    conn = get_db()
    topics = conn.execute("SELECT topic_id, topic_name FROM topics ORDER BY topic_name").fetchall()
    data = {"topic_id": topics[0]["topic_id"] if topics else None, "text": "",
            "difficulty": "Easy", "options": ["", "", "", ""], "correct": 0}
    if question_id is not None:
        q = conn.execute("SELECT * FROM questions WHERE question_id = ?", (question_id,)).fetchone()
        if q is None:
            abort(404)
        data["topic_id"], data["text"], data["difficulty"] = q["topic_id"], q["question_text"], q["difficulty"]
        opts = conn.execute("SELECT * FROM options WHERE question_id = ? ORDER BY option_id",
                            (question_id,)).fetchall()
        data["options"] = [o["option_text"] for o in opts] + [""] * (4 - len(opts))
        data["correct"] = next((i for i, o in enumerate(opts) if o["is_correct"]), 0)
    return topics, data


@bp.route("/questions/new", methods=["GET", "POST"])
@login_required(*STAFF)
def question_new():
    topics, data = question_form_data()
    if request.method == "POST":
        return save_question(None, topics)
    return render_template("question_form.html", topics=topics, data=data, editing=False)


@bp.route("/questions/<int:question_id>/edit", methods=["GET", "POST"])
@login_required(*STAFF)
def question_edit(question_id):
    topics, data = question_form_data(question_id)
    if request.method == "POST":
        return save_question(question_id, topics)
    return render_template("question_form.html", topics=topics, data=data, editing=True)


def save_question(question_id, topics):
    conn = get_db()
    topic_id = request.form.get("topic_id", type=int)
    question_text = request.form.get("question_text", "").strip()
    difficulty = request.form.get("difficulty", "Easy")
    options = [request.form.get(f"option_{i}", "").strip() for i in range(4)]
    correct = request.form.get("correct", type=int)
    if not topic_id or not any(t["topic_id"] == topic_id for t in topics):
        abort(400, "Choose a valid topic.")
    if not question_text or difficulty not in ("Easy", "Medium", "Hard"):
        flash("Enter a question and valid difficulty.", "danger")
        return redirect(request.url)
    if len([o for o in options if o]) < 2 or correct not in range(4) or not options[correct]:
        flash("Enter at least two options and select a filled correct option.", "danger")
        return redirect(request.url)
    if question_id is None:
        question_id = conn.execute(
            "INSERT INTO questions (topic_id, question_text, difficulty) VALUES (?, ?, ?)",
            (topic_id, question_text, difficulty)).lastrowid
    else:
        conn.execute("UPDATE questions SET topic_id = ?, question_text = ?, difficulty = ? WHERE question_id = ?",
                     (topic_id, question_text, difficulty, question_id))
        conn.execute("DELETE FROM options WHERE question_id = ?", (question_id,))
    conn.executemany(
        "INSERT INTO options (question_id, option_text, is_correct) VALUES (?, ?, ?)",
        [(question_id, option, 1 if i == correct else 0)
         for i, option in enumerate(options) if option])
    conn.commit()
    flash("Question saved.", "success")
    return redirect(url_for("main.questions"))


@bp.route("/questions/<int:question_id>/delete", methods=["POST"])
@login_required(*STAFF)
def question_delete(question_id):
    conn = get_db()
    conn.execute("DELETE FROM questions WHERE question_id = ?", (question_id,))
    conn.commit()
    flash("Question deleted.", "info")
    return redirect(url_for("main.questions"))


# ----------------------------------------------------------------------------- faculty reports
@bp.route("/reports")
@login_required(*STAFF)
def reports():
    rows = get_db().execute(
        """SELECT t.topic_id, t.topic_name, COUNT(a.attempt_id) AS attempts,
                  ROUND(AVG(100.0 * a.score / a.total), 1) AS avg_pct
           FROM topics t LEFT JOIN quiz_attempts a ON a.topic_id = t.topic_id AND a.end_time IS NOT NULL
           GROUP BY t.topic_id ORDER BY t.topic_name""").fetchall()
    return render_template("reports.html", rows=rows)


@bp.route("/reports/topic/<int:topic_id>")
@login_required(*STAFF)
def report_topic(topic_id):
    conn = get_db()
    topic = conn.execute("SELECT * FROM topics WHERE topic_id = ?", (topic_id,)).fetchone()
    if topic is None:
        abort(404)
    missed = conn.execute(
        """SELECT q.question_text, COUNT(a.answer_id) AS times_asked,
                  SUM(CASE WHEN a.is_correct = 0 THEN 1 ELSE 0 END) AS times_wrong
           FROM questions q JOIN attempt_answers a ON a.question_id = q.question_id
           JOIN quiz_attempts qa ON qa.attempt_id = a.attempt_id AND qa.end_time IS NOT NULL
           WHERE q.topic_id = ? GROUP BY q.question_id ORDER BY times_wrong DESC LIMIT 10""",
        (topic_id,)).fetchall()
    attempts = conn.execute(
        """SELECT qa.attempt_id, u.name, qa.score, qa.total, qa.start_time
           FROM quiz_attempts qa JOIN users u ON u.user_id = qa.user_id
           WHERE qa.topic_id = ? AND qa.end_time IS NOT NULL ORDER BY qa.attempt_id DESC""",
        (topic_id,)).fetchall()
    return render_template("report_topic.html", topic=topic, missed=missed,
                           attempts=attempts, percentage=percentage)


# ----------------------------------------------------------------------------- administrator
@bp.route("/admin/users", methods=["GET", "POST"])
@login_required("admin")
def admin_users():
    conn = get_db()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "student")
        if not name or not email or "@" not in email or len(password) < 6 or role not in ROLES:
            flash("Enter valid user details (password must be at least six characters).", "danger")
        elif conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            flash("Email already exists.", "danger")
        else:
            conn.execute("INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
                         (name, email, generate_password_hash(password), role))
            conn.commit()
            flash("User created.", "success")
    users = conn.execute("SELECT user_id, name, email, role FROM users ORDER BY name").fetchall()
    return render_template("admin_users.html", users=users, roles=ROLES)


@bp.route("/admin/users/<int:user_id>/role", methods=["POST"])
@login_required("admin")
def admin_user_role(user_id):
    role = request.form.get("role")
    if role not in ROLES:
        abort(400, "Invalid role.")
    if user_id == g.user["user_id"]:
        flash("You cannot change your own role.", "warning")
    else:
        get_db().execute("UPDATE users SET role = ? WHERE user_id = ?", (role, user_id))
        get_db().commit()
        flash("User role updated.", "success")
    return redirect(url_for("main.admin_users"))


@bp.route("/admin/users/<int:user_id>/delete", methods=["POST"])
@login_required("admin")
def admin_user_delete(user_id):
    if user_id == g.user["user_id"]:
        flash("You cannot delete your own account.", "warning")
    else:
        get_db().execute("DELETE FROM users WHERE user_id = ?", (user_id,))
        get_db().commit()
        flash("User deleted.", "info")
    return redirect(url_for("main.admin_users"))


@bp.route("/admin/topics", methods=["GET", "POST"])
@login_required("admin")
def admin_topics():
    conn = get_db()
    if request.method == "POST":
        name = request.form.get("topic_name", "").strip()
        description = request.form.get("description", "").strip()
        if name:
            try:
                conn.execute("INSERT INTO topics (topic_name, description) VALUES (?, ?)",
                             (name, description))
                conn.commit()
                flash("Topic added.", "success")
            except Exception:
                flash("A topic with that name may already exist.", "danger")
        else:
            flash("Enter a topic name.", "danger")
    topics = conn.execute(
        """SELECT t.topic_id, t.topic_name, t.description, COUNT(q.question_id) AS n_questions
           FROM topics t LEFT JOIN questions q ON q.topic_id = t.topic_id
           GROUP BY t.topic_id ORDER BY t.topic_name""").fetchall()
    return render_template("admin_topics.html", topics=topics)


@bp.route("/admin/topics/<int:topic_id>/delete", methods=["POST"])
@login_required("admin")
def admin_topic_delete(topic_id):
    conn = get_db()
    conn.execute("DELETE FROM topics WHERE topic_id = ?", (topic_id,))
    conn.commit()
    flash("Topic deleted.", "info")
    return redirect(url_for("main.admin_topics"))


@bp.route("/admin/settings", methods=["GET", "POST"])
@login_required("admin")
def admin_settings():
    conn = get_db()
    limits = {"time_limit_minutes": (1, 120), "questions_per_quiz": (1, 100),
              "marks_per_question": (1, 10)}
    if request.method == "POST":
        values = {}
        for key, (low, high) in limits.items():
            value = request.form.get(key, type=int)
            if value is None or not low <= value <= high:
                flash(f"Invalid value for {key}.", "danger")
                return redirect(url_for("main.admin_settings"))
            values[key] = value
        for key, value in values.items():
            conn.execute("UPDATE settings SET value = ? WHERE key = ?", (str(value), key))
        conn.commit()
        flash("Settings updated.", "success")
    current = {row["key"]: int(row["value"]) for row in conn.execute("SELECT key, value FROM settings")}
    return render_template("admin_settings.html", current=current, limits=limits)


def create_app(config=None):
    frontend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend"))
    template_dir = os.path.join(frontend_dir, "templates")
    static_dir = os.path.join(frontend_dir, "static")
    app = Flask(__name__, template_folder=template_dir, static_folder=static_dir)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-me"),
        DATABASE=os.path.join(app.instance_path, "quiz.db"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if config:
        app.config.update(config)
    os.makedirs(app.instance_path, exist_ok=True)
    db.init_app(app)
    app.register_blueprint(bp)
    return app


if __name__ == "__main__":
    create_app().run(debug=os.environ.get("FLASK_DEBUG") == "1")
