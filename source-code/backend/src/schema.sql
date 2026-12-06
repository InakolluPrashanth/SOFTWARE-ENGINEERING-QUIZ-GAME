-- Software Engineering Quiz Game: database schema (SQLite).
-- Table and column names follow the Database Design chapter of the report.
-- For MySQL, replace "INTEGER PRIMARY KEY AUTOINCREMENT" with "INT AUTO_INCREMENT PRIMARY KEY".

CREATE TABLE IF NOT EXISTS users (
    user_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'student' CHECK (role IN ('student', 'faculty', 'admin')),
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS topics (
    topic_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_name  TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS questions (
    question_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id      INTEGER NOT NULL REFERENCES topics (topic_id) ON DELETE CASCADE,
    question_text TEXT NOT NULL,
    difficulty    TEXT NOT NULL DEFAULT 'Medium' CHECK (difficulty IN ('Easy', 'Medium', 'Hard'))
);

CREATE TABLE IF NOT EXISTS options (
    option_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id INTEGER NOT NULL REFERENCES questions (question_id) ON DELETE CASCADE,
    option_text TEXT NOT NULL,
    is_correct  INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS quiz_attempts (
    attempt_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id            INTEGER NOT NULL REFERENCES users (user_id) ON DELETE CASCADE,
    topic_id           INTEGER NOT NULL REFERENCES topics (topic_id) ON DELETE CASCADE,
    start_time         TEXT NOT NULL,
    end_time           TEXT,
    score              INTEGER,
    total              INTEGER NOT NULL,
    marks_per_question INTEGER NOT NULL DEFAULT 1,
    time_limit_sec     INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS attempt_answers (
    answer_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_id         INTEGER NOT NULL REFERENCES quiz_attempts (attempt_id) ON DELETE CASCADE,
    question_id        INTEGER NOT NULL REFERENCES questions (question_id) ON DELETE CASCADE,
    position           INTEGER NOT NULL,
    selected_option_id INTEGER REFERENCES options (option_id) ON DELETE SET NULL,
    is_correct         INTEGER,
    UNIQUE (attempt_id, question_id)
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
