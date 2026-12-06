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

## Frontend and backend separation

- `Source-Code/frontend/` contains the Jinja HTML templates, CSS, and browser-side JavaScript.
- `Source-Code/backend/` contains the Flask routes, quiz logic, database code, schema, seed data, and tests.

The backend renders the frontend templates and serves its static CSS/JavaScript files. This keeps browser presentation and interactions separate from server-side application and database logic while retaining the existing Flask architecture.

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
│   ├── templates/              # Jinja HTML pages
│   ├── static/
│   │   ├── css/app.css         # Frontend styling
│   │   └── js/app.js           # Timer and browser interactions
│   └── README.md
└── backend/
    ├── src/
    │   ├── app.py              # Flask routes and application setup
    │   ├── db.py               # Database connection and initialization
    │   ├── schema.sql          # Database schema
    │   ├── seed_data.py        # Demo data
    │   ├── requirements.txt
    │   └── tests/              # Automated tests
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

Then open `http://127.0.0.1:5000`. Flask loads templates from `Source-Code/frontend/templates` and serves CSS/JavaScript from `Source-Code/frontend/static`. Set a strong `SECRET_KEY` environment variable before deployment. Demo accounts are intended only for local testing.

## Technologies

Python 3, Flask, SQLite, HTML, Jinja2, Bootstrap 5, CSS, and JavaScript.

## AI assistance

AI tools assisted with parts of code generation, review, testing, and documentation. The team should review all generated material and disclose assistance according to the course guidelines.
