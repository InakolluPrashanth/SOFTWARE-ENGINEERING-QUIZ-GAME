# Backend

The backend folder contains the server-side application and data layer.

## Structure

- `src/app.py`: Flask routes, authentication, quiz workflow, score evaluation, and report handling.
- `src/db.py`: SQLite connection and initialization helpers.
- `src/schema.sql`: database schema.
- `src/seed_data.py`: initial demo users, quiz topics, and questions.
- `src/requirements.txt`: Python dependencies.
- `src/tests/`: automated tests.

The backend renders templates from `Source-Code/frontend/templates` and serves CSS/JavaScript from `Source-Code/frontend/static`.

## Run locally

From this folder's `src/` directory:

```bash
python -m venv .venv
# Activate the environment, then:
pip install -r requirements.txt
python app.py
```

Set a strong `SECRET_KEY` before deployment. Demo credentials are for local testing only.
