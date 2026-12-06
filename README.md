# Software Engineering PBL: Quiz Game

A Flask based, topic wise quiz game for the Software Engineering Laboratory. Students can take timed multiple choice quizzes and review results. Faculty manage questions and reports; administrators manage users, topics, and quiz settings.

## Repository contents

- [Project report](Documentation/PBL_Project_Report.pdf)
- [Presentation](Presentation/PBL_Presentation.pptx)
- [Source code](Source-Code/backend/src/)
- [API documentation](APIs/API_Documentation.md)

The application uses Flask with SQLite and server rendered HTML templates. The templates are kept under `Source-Code/backend/src/templates/` with the Flask app because Flask renders them directly. `Source-Code/frontend/README.md` explains this layout.

## Run locally

```bash
cd Source-Code/backend/src
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`. Set a strong `SECRET_KEY` environment variable for any deployment. The seeded demo accounts are for local testing only; remove them before deploying.

## Review before publishing

Check the report and presentation for correct team and guide details. The report includes student names and registration numbers; publish those details only if everyone listed agrees. The last report page currently shows two page numbers (35 and 42), so review that page before submission.

## AI assistance

The supplied project materials state that AI tools helped with code, tests, and documentation. Review the materials and describe any AI assistance in line with your course's rules.
