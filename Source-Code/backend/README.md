# Backend

This folder contains the Flask application and data layer.

## Source files

- `src/app.py`: Flask routes, quiz workflow, score evaluation, role checks, and JSON endpoints.
- `src/db.py`: database connection and initialization.
- `src/schema.sql`: database tables and constraints.
- `src/seed_data.py`: initial demo users, topics, and questions.
- `src/requirements.txt`: Python dependencies.
- `src/tests/`: automated tests.

## Run

From `src/`:

```bash
python -m venv .venv
# Activate the environment, then:
pip install -r requirements.txt
python app.py
```

The Flask app loads its Jinja templates from the sibling `Source-Code/frontend/templates/` folder. SQLite is used by the supplied local prototype. Configure a strong `SECRET_KEY` before deployment and do not use demo accounts in a public production deployment.
