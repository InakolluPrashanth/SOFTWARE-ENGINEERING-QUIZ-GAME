# Frontend

This project does not have a separate JavaScript frontend application. The user interface is made of Flask/Jinja HTML templates stored in `../backend/src/templates/` and rendered by the Flask server. Keeping them beside the backend lets the application run without moving template files or changing its configuration.
