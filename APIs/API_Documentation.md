# API Reference

The Software Engineering Quiz Game is a server-rendered Flask application with a small
read-only **JSON API**. All endpoints use the same login session as the web pages
(log in at `/login` first). Errors are returned as `{"error": "..."}` with a suitable status code.

## JSON endpoints

| Method | Endpoint | Who can call it | Description |
|--------|----------|-----------------|-------------|
| GET | `/api/topics` | any logged-in user | List topics with question counts |
| GET | `/api/attempts/<attempt_id>` | the student who took it, faculty, admin | Score, percentage, result label and per-question review of a finished attempt |
| GET | `/api/reports/topic/<topic_id>` | faculty, admin | Attempt count, average percentage and most-missed questions |

Status codes: `401` not logged in, `403` not allowed, `404` not found, `409` attempt not finished yet.

### Example: `GET /api/topics`
```json
{"topics": [{"topic_id": 1, "topic_name": "SDLC",
             "description": "Software Development Life Cycle phases and process models",
             "question_count": 5}]}
```

### Example: `GET /api/attempts/1`
```json
{"attempt_id": 1, "topic": "SDLC", "student": "Student Demo", "score": 4, "total": 5,
 "percentage": 80.0, "result": "Good performance",
 "started": "2026-12-06T09:00:00+00:00", "finished": "2026-12-06T09:03:10+00:00",
 "review": [{"position": 1, "question": "...", "your_answer": "...",
             "correct_answer": "...", "is_correct": true}]}
```

### Example: `GET /api/reports/topic/1`
```json
{"topic": "SDLC", "attempts": 3, "average_percentage": 66.7,
 "most_missed": [{"question_text": "...", "times_asked": 3, "times_wrong": 2}]}
```

### Trying it with curl
```bash
curl -c jar.txt http://127.0.0.1:5000/login -o /dev/null          # get a session + CSRF token
# the login form needs the csrf_token field, so the easiest way is to log in with the browser,
# then open http://127.0.0.1:5000/api/topics in the same browser.
```

## Web routes (HTML pages)

| Method | Route | Role | Purpose |
|--------|-------|------|---------|
| GET/POST | `/login`, `/register`, POST `/logout` | all | Authentication |
| GET | `/dashboard` | all | Topics and recent attempts |
| POST | `/quiz/start/<topic_id>` | student | Create an attempt with random questions |
| GET | `/quiz/<attempt_id>?q=N` | student | Show question N with countdown timer |
| POST | `/quiz/<attempt_id>/answer` | student | Save an answer; next / previous / submit |
| GET | `/result/<attempt_id>` | owner, faculty, admin | Score, percentage and answer review |
| GET | `/history` | student | Topic-wise performance and all attempts |
| GET/POST | `/questions`, `/questions/new`, `/questions/<id>/edit`, POST `/questions/<id>/delete` | faculty, admin | Question bank |
| GET | `/reports`, `/reports/topic/<topic_id>` | faculty, admin | Reports and most-missed questions |
| GET/POST | `/admin/users`, `/admin/topics`, `/admin/settings` (+ role/delete actions) | admin | Administration |

All POST requests require the `csrf_token` form field.
