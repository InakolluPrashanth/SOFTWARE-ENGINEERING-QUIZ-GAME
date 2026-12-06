# Frontend

This folder contains the user-interface templates for the Software Engineering Quiz Game.

## Contents

- `templates/`: HTML pages written with Jinja2 template syntax and Bootstrap 5 styling. These include login, registration, dashboard, quiz, result, history, question management, and administration screens.

## How it connects to the backend

The interface is server-rendered by Flask. The backend's `create_app()` function explicitly points Flask to this folder using the `template_folder` setting. Form submissions and page navigation are handled by routes in `Source-Code/backend/src/app.py`.

The current project does not contain a separate React/Vue application or a frontend build process. Bootstrap is loaded from its CDN in the shared base template.
