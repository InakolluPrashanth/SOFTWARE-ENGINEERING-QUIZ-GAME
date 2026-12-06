"""Automated tests for the Software Engineering Quiz Game (run: python -m unittest -v)."""
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app, now_iso, percentage, performance_label  # noqa: E402
from db import get_db  # noqa: E402


class QuizTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = create_app({"DATABASE": os.path.join(self.tmp.name, "test.db"), "TESTING": True})
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    # -- helpers ------------------------------------------------------------------------
    def token(self, client=None):
        client = client or self.client
        client.get("/login")
        with client.session_transaction() as s:
            return s["csrf_token"]

    def post(self, url, data=None, client=None, **kw):
        client = client or self.client
        payload = dict(data or {})
        payload["csrf_token"] = self.token(client)
        return client.post(url, data=payload, **kw)

    def login(self, email, password, client=None):
        return self.post("/login", {"email": email, "password": password}, client)

    def student(self):
        self.login("student@quiz.local", "Student@123")

    def run_query(self, sql, params=()):
        with self.app.app_context():
            return get_db().execute(sql, params).fetchall()

    def start_quiz(self, topic_id=1, client=None):
        resp = self.post("/quiz/start/%d" % topic_id, client=client)
        self.assertEqual(resp.status_code, 302)
        return int(resp.headers["Location"].split("/quiz/")[1].split("?")[0])

    def answer_rows(self, attempt_id):
        return self.run_query(
            "SELECT a.position, a.question_id FROM attempt_answers a "
            "WHERE a.attempt_id = ? ORDER BY a.position", (attempt_id,))

    def option(self, question_id, correct):
        rows = self.run_query("SELECT option_id FROM options WHERE question_id = ? "
                              "AND is_correct = ?", (question_id, 1 if correct else 0))
        return rows[0]["option_id"]

    def answer_all(self, attempt_id, n_correct, client=None):
        """Answer every question; the first n_correct answers are correct, the rest wrong."""
        rows = self.answer_rows(attempt_id)
        for i, row in enumerate(rows):
            option_id = self.option(row["question_id"], i < n_correct)
            action = "submit" if i == len(rows) - 1 else "next"
            self.post("/quiz/%d/answer" % attempt_id,
                      {"q": row["position"], "option_id": option_id, "action": action}, client)
        return len(rows)

    # -- authentication ------------------------------------------------------------------
    def test_registration_and_login(self):
        resp = self.post("/register", {"name": "New Student", "email": "new@x.com", "password": "secret1"})
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(self.login("new@x.com", "secret1").status_code, 302)
        self.assertEqual(self.client.get("/dashboard").status_code, 200)

    def test_registration_validation(self):
        resp = self.post("/register", {"name": "A", "email": "bad", "password": "123456"})
        self.assertIn(b"valid email", resp.data)
        resp = self.post("/register", {"name": "A", "email": "a@x.com", "password": "123"})
        self.assertIn(b"at least 6", resp.data)
        resp = self.post("/register", {"name": "A", "email": "student@quiz.local", "password": "123456"})
        self.assertIn(b"already exists", resp.data)

    def test_wrong_password_rejected(self):
        resp = self.login("student@quiz.local", "wrong")
        self.assertIn(b"Invalid email or password", resp.data)
        self.assertEqual(self.client.get("/dashboard").status_code, 302)

    def test_passwords_are_hashed(self):
        for row in self.run_query("SELECT password_hash FROM users"):
            self.assertTrue(row["password_hash"].startswith(("scrypt", "pbkdf2")))

    def test_open_redirect_blocked(self):
        resp = self.post("/login?next=//evil.com", {"email": "student@quiz.local", "password": "Student@123"})
        self.assertNotIn("evil.com", resp.headers["Location"])

    def test_csrf_required(self):
        resp = self.client.post("/login", data={"email": "student@quiz.local", "password": "Student@123"})
        self.assertEqual(resp.status_code, 400)

    # -- role based access ----------------------------------------------------------------
    def test_anonymous_redirected_to_login(self):
        for url in ("/dashboard", "/questions", "/reports", "/admin/users", "/history"):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302, url)
            self.assertIn("/login", resp.headers["Location"])

    def test_student_cannot_open_staff_pages(self):
        self.student()
        for url in ("/questions", "/questions/new", "/reports", "/admin/users", "/admin/settings"):
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_faculty_cannot_open_admin_pages(self):
        self.login("faculty@quiz.local", "Faculty@123")
        self.assertEqual(self.client.get("/questions").status_code, 200)
        self.assertEqual(self.client.get("/reports").status_code, 200)
        self.assertEqual(self.client.get("/admin/users").status_code, 403)

    def test_every_page_renders_for_each_role(self):
        pages = {
            "student": ["/dashboard", "/history"],
            "faculty": ["/dashboard", "/questions", "/questions/new", "/questions/1/edit",
                        "/reports", "/reports/topic/1"],
            "admin": ["/dashboard", "/questions", "/reports", "/reports/topic/1", "/admin/users",
                      "/admin/topics", "/admin/settings"],
        }
        creds = {"student": ("student@quiz.local", "Student@123"),
                 "faculty": ("faculty@quiz.local", "Faculty@123"),
                 "admin": ("admin@quiz.local", "Admin@123")}
        for role, urls in pages.items():
            client = self.app.test_client()
            self.login(*creds[role], client=client)
            for url in urls:
                self.assertEqual(client.get(url).status_code, 200, "%s %s" % (role, url))

    # -- quiz engine and evaluation --------------------------------------------------------
    def test_full_quiz_all_correct(self):
        self.student()
        attempt_id = self.start_quiz(1)
        n = self.answer_all(attempt_id, n_correct=99)
        row = self.run_query("SELECT * FROM quiz_attempts WHERE attempt_id = ?", (attempt_id,))[0]
        self.assertEqual(row["score"], n)
        self.assertEqual(row["total"], n)
        self.assertIsNotNone(row["end_time"])
        page = self.client.get("/result/%d" % attempt_id)
        self.assertIn(b"100.0%", page.data)
        self.assertIn(b"Excellent performance", page.data)

    def test_partial_score_calculation(self):
        self.student()
        attempt_id = self.start_quiz(2)
        n = self.answer_all(attempt_id, n_correct=3)
        row = self.run_query("SELECT * FROM quiz_attempts WHERE attempt_id = ?", (attempt_id,))[0]
        self.assertEqual((row["score"], row["total"]), (3, n))
        self.assertIn(b"60.0%", self.client.get("/result/%d" % attempt_id).data)

    def test_unanswered_questions_score_zero(self):
        self.student()
        attempt_id = self.start_quiz(3)
        self.post("/quiz/%d/answer" % attempt_id, {"q": 1, "action": "submit"})
        row = self.run_query("SELECT score FROM quiz_attempts WHERE attempt_id = ?", (attempt_id,))[0]
        self.assertEqual(row["score"], 0)
        self.assertIn(b"Not answered", self.client.get("/result/%d" % attempt_id).data)

    def test_marks_per_question_setting(self):
        self.login("admin@quiz.local", "Admin@123")
        self.post("/admin/settings", {"time_limit_minutes": 10, "questions_per_quiz": 4,
                                      "marks_per_question": 2})
        self.client = self.app.test_client()
        self.student()
        attempt_id = self.start_quiz(1)
        self.answer_all(attempt_id, n_correct=99)
        row = self.run_query("SELECT score, total FROM quiz_attempts WHERE attempt_id = ?", (attempt_id,))[0]
        self.assertEqual((row["score"], row["total"]), (8, 8))

    def test_quiz_page_does_not_leak_correct_answer(self):
        self.student()
        attempt_id = self.start_quiz(1)
        page = self.client.get("/quiz/%d?q=1" % attempt_id).data.decode()
        qid = self.answer_rows(attempt_id)[0]["question_id"]
        correct = self.run_query("SELECT option_text FROM options WHERE question_id = ? "
                                 "AND is_correct = 1", (qid,))[0]["option_text"]
        self.assertIn(correct, page)                  # shown as one of the options
        self.assertNotIn("is_correct", page)          # but never flagged as correct
        self.assertNotIn("correct", page.lower())

    def test_option_from_other_question_is_ignored(self):
        self.student()
        attempt_id = self.start_quiz(1)
        rows = self.answer_rows(attempt_id)
        foreign = self.option(rows[1]["question_id"], True)
        self.post("/quiz/%d/answer" % attempt_id, {"q": 1, "option_id": foreign, "action": "next"})
        sel = self.run_query("SELECT selected_option_id FROM attempt_answers WHERE attempt_id = ? "
                             "AND position = 1", (attempt_id,))[0]["selected_option_id"]
        self.assertIsNone(sel)

    def test_timer_expiry_auto_submits(self):
        self.student()
        attempt_id = self.start_quiz(1)
        old = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(timespec="seconds")
        with self.app.app_context():
            get_db().execute("UPDATE quiz_attempts SET start_time = ? WHERE attempt_id = ?", (old, attempt_id))
            get_db().commit()
        resp = self.client.get("/quiz/%d" % attempt_id)
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/result/", resp.headers["Location"])
        row = self.run_query("SELECT score, end_time FROM quiz_attempts WHERE attempt_id = ?", (attempt_id,))[0]
        self.assertEqual(row["score"], 0)
        self.assertIsNotNone(row["end_time"])

    def test_cannot_open_another_students_attempt(self):
        self.student()
        attempt_id = self.start_quiz(1)
        self.post("/register", {"name": "Other", "email": "o@x.com", "password": "secret1"})
        other = self.app.test_client()
        self.login("o@x.com", "secret1", client=other)
        self.assertEqual(other.get("/quiz/%d" % attempt_id).status_code, 403)
        self.answer_all(attempt_id, 1)
        self.assertEqual(other.get("/result/%d" % attempt_id).status_code, 403)

    def test_history_and_reports_after_attempt(self):
        self.student()
        attempt_id = self.start_quiz(1)
        self.answer_all(attempt_id, n_correct=2)
        self.assertIn(b"SDLC", self.client.get("/history").data)
        staff = self.app.test_client()
        self.login("faculty@quiz.local", "Faculty@123", client=staff)
        page = staff.get("/reports/topic/1").data
        self.assertIn(b"Student Demo", page)
        self.assertIn(b"Most frequently missed", page)
        self.assertEqual(staff.get("/result/%d" % attempt_id).status_code, 200)

    # -- JSON API ------------------------------------------------------------------------------
    def test_api_requires_login(self):
        for url in ("/api/topics", "/api/attempts/1", "/api/reports/topic/1"):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 401, url)
            self.assertIn("error", resp.get_json())

    def test_api_topics(self):
        self.student()
        data = self.client.get("/api/topics").get_json()
        self.assertEqual(len(data["topics"]), 5)
        self.assertEqual(data["topics"][0]["question_count"], 5)

    def test_api_attempt_result(self):
        self.student()
        attempt_id = self.start_quiz(1)
        self.assertEqual(self.client.get("/api/attempts/%d" % attempt_id).status_code, 409)
        self.answer_all(attempt_id, n_correct=2)
        data = self.client.get("/api/attempts/%d" % attempt_id).get_json()
        self.assertEqual((data["score"], data["total"]), (2, 5))
        self.assertEqual(data["percentage"], 40.0)
        self.assertEqual(data["result"], "Needs improvement")
        self.assertEqual(len(data["review"]), 5)
        self.assertEqual(self.client.get("/api/attempts/9999").status_code, 404)

    def test_api_attempt_forbidden_for_other_student(self):
        self.student()
        attempt_id = self.start_quiz(1)
        self.answer_all(attempt_id, 1)
        self.post("/register", {"name": "Other", "email": "o@x.com", "password": "secret1"})
        other = self.app.test_client()
        self.login("o@x.com", "secret1", client=other)
        self.assertEqual(other.get("/api/attempts/%d" % attempt_id).status_code, 403)

    def test_api_topic_report_staff_only(self):
        self.student()
        attempt_id = self.start_quiz(1)
        self.answer_all(attempt_id, n_correct=3)
        self.assertEqual(self.client.get("/api/reports/topic/1").status_code, 403)
        staff = self.app.test_client()
        self.login("faculty@quiz.local", "Faculty@123", client=staff)
        data = staff.get("/api/reports/topic/1").get_json()
        self.assertEqual(data["attempts"], 1)
        self.assertEqual(data["average_percentage"], 60.0)
        self.assertEqual(len(data["most_missed"]), 2)
        self.assertEqual(staff.get("/api/reports/topic/999").status_code, 404)

    # -- faculty question management ---------------------------------------------------------
    def test_faculty_adds_edits_deletes_question(self):
        self.login("faculty@quiz.local", "Faculty@123")
        form = {"topic_id": 1, "difficulty": "Easy", "question_text": "What does SDLC stand for?",
                "option_0": "Software Development Life Cycle", "option_1": "System Design Logic Chart",
                "option_2": "", "option_3": "", "correct": 0}
        self.assertEqual(self.post("/questions/new", form).status_code, 302)
        qid = self.run_query("SELECT question_id FROM questions WHERE question_text = ?",
                             (form["question_text"],))[0]["question_id"]
        form["question_text"] = "What does SDLC stand for in software engineering?"
        self.assertEqual(self.post("/questions/%d/edit" % qid, form).status_code, 302)
        self.assertEqual(len(self.run_query("SELECT * FROM options WHERE question_id = ?", (qid,))), 2)
        self.assertEqual(self.post("/questions/%d/delete" % qid).status_code, 302)
        self.assertEqual(self.run_query("SELECT * FROM questions WHERE question_id = ?", (qid,)), [])

    def test_question_validation(self):
        self.login("faculty@quiz.local", "Faculty@123")
        base = {"topic_id": 1, "difficulty": "Easy", "question_text": "Q?", "option_0": "A",
                "option_1": "B", "option_2": "", "option_3": "", "correct": 0}
        bad_cases = [({"question_text": ""}, b"Enter the question text"),
                     ({"option_1": ""}, b"at least two options"),
                     ({"correct": 3}, b"correct option"),
                     ({"difficulty": "Impossible"}, b"valid difficulty"),
                     ({"topic_id": 999}, b"valid topic")]
        for change, message in bad_cases:
            resp = self.post("/questions/new", dict(base, **change))
            self.assertEqual(resp.status_code, 200)
            self.assertIn(message, resp.data)
        self.assertEqual(len(self.run_query("SELECT * FROM questions WHERE question_text = 'Q?'")), 0)

    # -- administrator ------------------------------------------------------------------------
    def test_admin_creates_user_and_changes_role(self):
        self.login("admin@quiz.local", "Admin@123")
        self.post("/admin/users", {"name": "Lect", "email": "lect@x.com", "password": "secret1", "role": "student"})
        uid = self.run_query("SELECT user_id FROM users WHERE email = 'lect@x.com'")[0]["user_id"]
        self.post("/admin/users/%d/role" % uid, {"role": "faculty"})
        self.assertEqual(self.run_query("SELECT role FROM users WHERE user_id = ?", (uid,))[0]["role"], "faculty")

    def test_admin_cannot_delete_or_demote_self(self):
        self.login("admin@quiz.local", "Admin@123")
        uid = self.run_query("SELECT user_id FROM users WHERE email = 'admin@quiz.local'")[0]["user_id"]
        self.post("/admin/users/%d/delete" % uid)
        self.post("/admin/users/%d/role" % uid, {"role": "student"})
        self.assertEqual(self.run_query("SELECT role FROM users WHERE user_id = ?", (uid,))[0]["role"], "admin")

    def test_admin_topics_and_settings_validation(self):
        self.login("admin@quiz.local", "Admin@123")
        self.post("/admin/topics", {"topic_name": "Agile", "description": "Agile methods"})
        self.assertEqual(len(self.run_query("SELECT * FROM topics WHERE topic_name = 'Agile'")), 1)
        resp = self.post("/admin/settings", {"time_limit_minutes": 0, "questions_per_quiz": 5,
                                             "marks_per_question": 1}, follow_redirects=True)
        self.assertIn(b"out of range", resp.data)

    # -- pure helper functions -------------------------------------------------------------------
    def test_helpers(self):
        self.assertEqual(percentage(16, 20), 80.0)
        self.assertEqual(percentage(0, 0), 0.0)
        self.assertEqual(performance_label(80), "Good performance")
        self.assertEqual(performance_label(95), "Excellent performance")
        self.assertEqual(performance_label(55), "Average performance")
        self.assertEqual(performance_label(10), "Needs improvement")
        self.assertTrue(now_iso().endswith("+00:00"))


if __name__ == "__main__":
    unittest.main()
