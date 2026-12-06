# Source Code

The application source is divided into two clear parts:

- `frontend/`: Jinja2 HTML templates, CSS, and browser-side JavaScript.
- `backend/`: Flask application routes, quiz/business logic, database access, schema, seed data, and tests.

Flask connects the two layers by rendering the frontend templates and serving frontend static files.
