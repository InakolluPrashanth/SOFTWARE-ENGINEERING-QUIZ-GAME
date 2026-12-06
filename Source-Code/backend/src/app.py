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
    return render_template("quiz.html", attempt=attempt, row=row, options=options, pos=pos,
                           count=count, answered=answered, left=left, topic=topic)


@bp.route("/quiz/<int:attempt_id>/answer", methods=["POST"])
@login_required("student")
def answer(attempt_id):
    attempt = owned_attempt(attempt_id)
    if attempt["end_time"] is not None:
        return redirect(url_for("main.result", attempt_id=attempt_id))
    if seconds_left(attempt) <= 0:
        finalize_attempt(attempt_id)
        flash("Time is up. Your quiz was submitted automatically.", "warning")
        return redirect(url_for("main.result", attempt_id=attempt_id))
    conn = get_db()
    pos = request.form.get("q", 1, type=int)
    action = request.form.get("action", "next")
    row = conn.execute("SELECT * FROM attempt_answers WHERE attempt_id = ? AND position = ?",
                       (attempt_id, pos)).fetchone()
    if row is None:
        abort(400)
    option_id = request.form.get("option_id", type=int)
    if option_id is not None and conn.execute(
            "SELECT 1 FROM options WHERE option_id = ? AND question_id = ?",
            (option_id, row["question_id"])).fetchone():
        conn.execute("UPDATE attempt_answers SET selected_option_id = ? WHERE answer_id = ?",
                     (option_id, row["answer_id"]))
        conn.commit()
    if action == "submit":
        finalize_attempt(attempt_id)
        return redirect(url_for("main.result", attempt_id=attempt_id))
    count = conn.execute("SELECT COUNT(*) FROM attempt_answers WHERE attempt_id = ?",
                         (attempt_id,)).fetchone()[0]
    new_pos = pos - 1 if action == "prev" else pos + 1
    return redirect(url_for("main.quiz", attempt_id=attempt_id, q=min(max(new_pos, 1), count)))


def load_result(attempt_id):
    """Return (attempt, review rows, percentage) for a finished attempt, or None."""
    conn = get_db()
    attempt = conn.execute(
        """SELECT a.*, t.topic_name, u.name AS student FROM quiz_attempts a
           JOIN topics t ON t.topic_id = a.topic_id JOIN users u ON u.user_id = a.user_id
           WHERE a.attempt_id = ?""", (attempt_id,)).fetchone()
    if attempt is None:
        return None
    review = conn.execute(
        """SELECT a.position, q.question_text, a.is_correct, so.option_text AS selected_text,
                  (SELECT option_text FROM options
                   WHERE question_id = q.question_id AND is_correct = 1) AS correct_text
           FROM attempt_answers a JOIN questions q ON q.question_id = a.question_id
           LEFT JOIN options so ON so.option_id = a.selected_option_id
           WHERE a.attempt_id = ? ORDER BY a.position""", (attempt_id,)).fetchall()
    return attempt, review, percentage(attempt["score"], attempt["total"])


@bp.route("/result/<int:attempt_id>")
@login_required()
def result(attempt_id):
    loaded = load_result(attempt_id)
    if loaded is None:
        abort(404)
    attempt, review, pct = loaded
    owner = attempt["user_id"] == g.user["user_id"]
    if not owner and g.user["role"] not in STAFF:
        abort(403)
    if attempt["end_time"] is None:
        return redirect(url_for("main.quiz", attempt_id=attempt_id)) if owner else abort(404)
    correct = sum(1 for r in review if r["is_correct"])
    return render_template("result.html", attempt=attempt, review=review, pct=pct,
                           label=performance_label(pct), correct=correct)


# ----------------------------------------------------------------------------- faculty: questions
def parse_question_form(form):
    """Validate the question form; return (data, error message or None)."""
    text = form.get("question_text", "").strip()
    topic_id = form.get("topic_id", type=int)
    difficulty = form.get("difficulty", "Medium")
    options = [form.get("option_%d" % i, "").strip() for i in range(4)]
    correct = form.get("correct", type=int)
    data = {"text": text, "topic_id": topic_id, "difficulty": difficulty,
            "options": options, "correct": correct}
    if not text:
        return data, "Enter the question text."
    if difficulty not in ("Easy", "Medium", "Hard"):
        return data, "Choose a valid difficulty."
    if sum(1 for o in options if o) < 2:
        return data, "Enter at least two options."
    if correct is None or not 0 <= correct <= 3 or not options[correct]:
        return data, "Select a correct option that is not empty."
    if get_db().execute("SELECT 1 FROM topics WHERE topic_id = ?", (topic_id,)).fetchone() is None:
        return data, "Choose a valid topic."
    return data, None


def save_options(conn, question_id, options, correct):
    conn.execute("DELETE FROM options WHERE question_id = ?", (question_id,))
    for i, text in enumerate(options):
        if text:
            conn.execute("INSERT INTO options (question_id, option_text, is_correct) "
                         "VALUES (?, ?, ?)", (question_id, text, 1 if i == correct else 0))


@bp.route("/questions")
@login_required(*STAFF)
def questions():
    topic_id = request.args.get("topic_id", type=int)
    difficulty = request.args.get("difficulty", "")
    sql = ("SELECT q.question_id, q.question_text, q.difficulty, t.topic_name FROM questions q "
           "JOIN topics t ON t.topic_id = q.topic_id WHERE 1 = 1")
    params = []
    if topic_id:
        sql += " AND q.topic_id = ?"
        params.append(topic_id)
    if difficulty in ("Easy", "Medium", "Hard"):
        sql += " AND q.difficulty = ?"
        params.append(difficulty)
    rows = get_db().execute(sql + " ORDER BY t.topic_name, q.question_id", params).fetchall()
    topics = get_db().execute("SELECT * FROM topics ORDER BY topic_name").fetchall()
    return render_template("questions.html", rows=rows, topics=topics, topic_id=topic_id,
                           difficulty=difficulty)


@bp.route("/questions/new", methods=["GET", "POST"])
@login_required(*STAFF)
def question_new():
    conn = get_db()
    topics = conn.execute("SELECT * FROM topics ORDER BY topic_name").fetchall()
    data = {"text": "", "topic_id": request.args.get("topic_id", type=int),
            "difficulty": "Medium", "options": ["", "", "", ""], "correct": 0}
    if request.method == "POST":
        data, error = parse_question_form(request.form)
        if error:
            flash(error, "danger")
        else:
            qid = conn.execute("INSERT INTO questions (topic_id, question_text, difficulty) "
                               "VALUES (?, ?, ?)",
                               (data["topic_id"], data["text"], data["difficulty"])).lastrowid
            save_options(conn, qid, data["options"], data["correct"])
            conn.commit()
            flash("Question added.", "success")
            return redirect(url_for("main.questions"))
    return render_template("question_form.html", topics=topics, data=data, editing=False)


@bp.route("/questions/<int:question_id>/edit", methods=["GET", "POST"])
@login_required(*STAFF)
def question_edit(question_id):
    conn = get_db()
    q = conn.execute("SELECT * FROM questions WHERE question_id = ?", (question_id,)).fetchone()
    if q is None:
        abort(404)
    topics = conn.execute("SELECT * FROM topics ORDER BY topic_name").fetchall()
    opts = conn.execute("SELECT * FROM options WHERE question_id = ? ORDER BY option_id",
                        (question_id,)).fetchall()
    texts = [o["option_text"] for o in opts] + [""] * (4 - len(opts))
    correct = next((i for i, o in enumerate(opts) if o["is_correct"]), 0)
    data = {"text": q["question_text"], "topic_id": q["topic_id"], "difficulty": q["difficulty"],
            "options": texts[:4], "correct": correct}
    if request.method == "POST":
        data, error = parse_question_form(request.form)
        if error:
            flash(error, "danger")
        else:
            conn.execute("UPDATE questions SET topic_id = ?, question_text = ?, difficulty = ? "
                         "WHERE question_id = ?",
                         (data["topic_id"], data["text"], data["difficulty"], question_id))
            save_options(conn, question_id, data["options"], data["correct"])
            conn.commit()
            flash("Question updated.", "success")
            return redirect(url_for("main.questions"))
    return render_template("question_form.html", topics=topics, data=data, editing=True)


@bp.route("/questions/<int:question_id>/delete", methods=["POST"])
@login_required(*STAFF)
def question_delete(question_id):
    get_db().execute("DELETE FROM questions WHERE question_id = ?", (question_id,))
    get_db().commit()
    flash("Question deleted.", "info")
    return redirect(url_for("main.questions"))


# ----------------------------------------------------------------------------- reports
def topic_report_data(topic_id):
    conn = get_db()
    attempts = conn.execute(
        """SELECT a.attempt_id, u.name, a.score, a.total, a.start_time
           FROM quiz_attempts a JOIN users u ON u.user_id = a.user_id
           WHERE a.topic_id = ? AND a.end_time IS NOT NULL ORDER BY a.attempt_id DESC""",
        (topic_id,)).fetchall()
    missed = conn.execute(
        """SELECT q.question_text, COUNT(*) AS times_asked,
                  SUM(CASE WHEN a.is_correct = 0 THEN 1 ELSE 0 END) AS times_wrong
           FROM attempt_answers a JOIN questions q ON q.question_id = a.question_id
           JOIN quiz_attempts t ON t.attempt_id = a.attempt_id
           WHERE q.topic_id = ? AND t.end_time IS NOT NULL
           GROUP BY q.question_id HAVING times_wrong > 0
           ORDER BY 1.0 * times_wrong / times_asked DESC, times_wrong DESC LIMIT 5""",
        (topic_id,)).fetchall()
    return attempts, missed


@bp.route("/reports")
@login_required(*STAFF)
def reports():
    rows = get_db().execute(
        """SELECT t.topic_id, t.topic_name, COUNT(a.attempt_id) AS attempts,
                  ROUND(AVG(100.0 * a.score / a.total), 1) AS avg_pct
           FROM topics t LEFT JOIN quiz_attempts a
                ON a.topic_id = t.topic_id AND a.end_time IS NOT NULL
           GROUP BY t.topic_id ORDER BY t.topic_name""").fetchall()
    return render_template("reports.html", rows=rows)


@bp.route("/reports/topic/<int:topic_id>")
@login_required(*STAFF)
def report_topic(topic_id):
    topic = get_db().execute("SELECT * FROM topics WHERE topic_id = ?", (topic_id,)).fetchone()
    if topic is None:
        abort(404)
    attempts, missed = topic_report_data(topic_id)
    return render_template("report_topic.html", topic=topic, attempts=attempts, missed=missed,
                           percentage=percentage)


# ----------------------------------------------------------------------------- JSON API (read-only)
@bp.route("/api/topics")
@api_login_required()
def api_topics():
    rows = get_db().execute(
        """SELECT t.topic_id, t.topic_name, t.description, COUNT(q.question_id) AS question_count
           FROM topics t LEFT JOIN questions q ON q.topic_id = t.topic_id
           GROUP BY t.topic_id ORDER BY t.topic_name""").fetchall()
    return jsonify(topics=[dict(r) for r in rows])


@bp.route("/api/attempts/<int:attempt_id>")
@api_login_required()
def api_attempt(attempt_id):
    loaded = load_result(attempt_id)
    if loaded is None:
        return jsonify(error="attempt not found"), 404
    attempt, review, pct = loaded
    if attempt["user_id"] != g.user["user_id"] and g.user["role"] not in STAFF:
        return jsonify(error="forbidden"), 403
    if attempt["end_time"] is None:
        return jsonify(error="attempt not finished"), 409
    return jsonify(
        attempt_id=attempt["attempt_id"], topic=attempt["topic_name"], student=attempt["student"],
        score=attempt["score"], total=attempt["total"], percentage=pct,
        result=performance_label(pct), started=attempt["start_time"], finished=attempt["end_time"],
        review=[{"position": r["position"], "question": r["question_text"],
                 "your_answer": r["selected_text"], "correct_answer": r["correct_text"],
                 "is_correct": bool(r["is_correct"])} for r in review])


@bp.route("/api/reports/topic/<int:topic_id>")
@api_login_required(*STAFF)
def api_topic_report(topic_id):
    topic = get_db().execute("SELECT * FROM topics WHERE topic_id = ?", (topic_id,)).fetchone()
    if topic is None:
        return jsonify(error="topic not found"), 404
    attempts, missed = topic_report_data(topic_id)
    pcts = [percentage(a["score"], a["total"]) for a in attempts]
    return jsonify(
        topic=topic["topic_name"], attempts=len(attempts),
        average_percentage=round(sum(pcts) / len(pcts), 1) if pcts else None,
        most_missed=[dict(m) for m in missed])


# ----------------------------------------------------------------------------- admin
@bp.route("/admin/users", methods=["GET", "POST"])
@login_required("admin")
def admin_users():
    conn = get_db()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "student")
        if not name or "@" not in email or len(password) < 6 or role not in ROLES:
            flash("Enter a name, a valid email, a password of 6+ characters and a role.", "danger")
        elif conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            flash("That email is already registered.", "danger")
        else:
            conn.execute("INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
                         (name, email, generate_password_hash(password), role))
            conn.commit()
            flash("User created.", "success")
        return redirect(url_for("main.admin_users"))
    users = conn.execute("SELECT * FROM users ORDER BY role, name").fetchall()
    return render_template("admin_users.html", users=users, roles=ROLES)


@bp.route("/admin/users/<int:user_id>/role", methods=["POST"])
@login_required("admin")
def admin_user_role(user_id):
    role = request.form.get("role")
    if role not in ROLES:
        abort(400)
    if user_id == g.user["user_id"]:
        flash("You cannot change your own role.", "warning")
    else:
        get_db().execute("UPDATE users SET role = ? WHERE user_id = ?", (role, user_id))
        get_db().commit()
        flash("Role updated.", "success")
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
        if not name:
            flash("Enter a topic name.", "danger")
        elif conn.execute("SELECT 1 FROM topics WHERE topic_name = ?", (name,)).fetchone():
            flash("That topic already exists.", "danger")
        else:
            conn.execute("INSERT INTO topics (topic_name, description) VALUES (?, ?)",
                         (name, description))
            conn.commit()
            flash("Topic added.", "success")
        return redirect(url_for("main.admin_topics"))
    topics = conn.execute(
        """SELECT t.*, COUNT(q.question_id) AS n_questions FROM topics t
           LEFT JOIN questions q ON q.topic_id = t.topic_id
           GROUP BY t.topic_id ORDER BY t.topic_name""").fetchall()
    return render_template("admin_topics.html", topics=topics)


@bp.route("/admin/topics/<int:topic_id>/delete", methods=["POST"])
@login_required("admin")
def admin_topic_delete(topic_id):
    get_db().execute("DELETE FROM topics WHERE topic_id = ?", (topic_id,))
    get_db().commit()
    flash("Topic deleted.", "info")
    return redirect(url_for("main.admin_topics"))


@bp.route("/admin/settings", methods=["GET", "POST"])
@login_required("admin")
def admin_settings():
    conn = get_db()
    limits = {"time_limit_minutes": (1, 180), "questions_per_quiz": (1, 50),
              "marks_per_question": (1, 10)}
    if request.method == "POST":
        values = {k: request.form.get(k, type=int) for k in limits}
        if any(values[k] is None or not lo <= values[k] <= hi for k, (lo, hi) in limits.items()):
            flash("Values are out of range.", "danger")
        else:
            for key, value in values.items():
                conn.execute("INSERT INTO settings (key, value) VALUES (?, ?) "
                             "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                             (key, str(value)))
            conn.commit()
            flash("Settings saved.", "success")
        return redirect(url_for("main.admin_settings"))
    current = {k: setting_int(k, lo) for k, (lo, _hi) in limits.items()}
    return render_template("admin_settings.html", current=current, limits=limits)


# ----------------------------------------------------------------------------- application factory
def create_app(config=None):
    template_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "templates"))
    app = Flask(__name__, template_folder=template_dir)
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
