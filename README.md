# Software Engineering PBL: Quiz Game

A Flask-based, topic-wise quiz game developed for the Software Engineering Laboratory, II B.Tech I Semester, CSE-AIML, VVITU (2026-27).

## Project team

| Student name | Registration number |
|---|---|
| I. Prasanth | 2025DAMBT10624 |
| I. Vyshnavi | 2025DAMBT10625 |
| I. Jahnavi | 2025DAMBT10626 |
| I. Moulika | 2025DAMBT10627 |
| J. Lakshmi Chethana | 2025DAMBT10628 |

**Supervisor / Course Coordinator:** T. Nirajan Babu

## Project overview

Students can practise Software Engineering topics through multiple-choice quizzes, receive scores and feedback, and review previous attempts. Faculty-facing functions support question-bank management and reports; administrator functions support user, topic, and quiz-setting management.

## Repository deliverables

- [PBL Project Report](Documentation/PBL_Project_Report.pdf)
- [Project Presentation](Presentation/PBL_Presentation.pptx)
- [Frontend source](Source-Code/frontend/)
- [Backend source](Source-Code/backend/)
- [API documentation](APIs/API_Documentation.md)

## Project structure

```text
Source-Code/
├── frontend/
│   ├── templates/          # HTML/Jinja templates rendered by Flask
│   └── README.md
└── backend/
    ├── src/
    │   ├── app.py          # Flask routes, quiz logic, and JSON endpoints
    │   ├── db.py           # Database connection and initialization
    │   ├── schema.sql      # Database schema
    │   ├── seed_data.py    # Demo data
    │   ├── requirements.txt
    │   └── tests/          # Automated tests
    └── README.md
```

## Run locally

Open a terminal in `Source-Code/backend/src`:

```bash
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Then open `http://127.0.0.1:5000`. The Flask application loads its Jinja templates from `Source-Code/frontend/templates`. Set a strong `SECRET_KEY` environment variable before deployment. Demo accounts are intended only for local testing.

## Technologies

Python 3, Flask, SQLite, HTML, Jinja2, and Bootstrap 5.

## AI assistance

AI tools assisted with parts of code generation, review, testing, and documentation. The team should review all generated material and disclose assistance according to the course guidelines.
