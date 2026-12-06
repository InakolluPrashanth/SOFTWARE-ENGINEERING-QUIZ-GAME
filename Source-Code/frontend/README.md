# Frontend

The frontend folder contains the presentation layer of the Software Engineering Quiz Game.

## Structure

- `templates/`: Jinja2 HTML templates for login, registration, dashboard, quiz, results, history, question management, and administration screens.
- `static/css/app.css`: frontend-specific styles.
- `static/js/app.js`: browser-side interactions, including confirmation prompts and the quiz countdown timer.

## How it connects to the backend

The Flask backend loads HTML pages from `templates/` and serves files from `static/`. Templates use Bootstrap classes and Jinja2 placeholders to display data supplied by backend routes.
