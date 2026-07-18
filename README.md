# AdvisorAI

Premium full-stack career and education intelligence platform. AdvisorAI combines a 35-question assessment, explainable career matching, skill-gap analysis, learning plans, college discovery, AI-style advising, and PDF reporting.

## Features

- JWT authentication with bcrypt password hashing and protected routes
- Responsive dark/light startup-style React experience
- Profile, 35-question assessment, five weighted career recommendations
- Personalised 30-day, 3-month, 6-month, and one-year roadmaps
- Skills-gap resources, college recommendations, conversational advisor
- Professional downloadable ReportLab PDF report
- SQLite persistence through SQLAlchemy and validated FastAPI REST APIs

## Project structure

```text
advisorai/
├── frontend/     React + Vite client
├── backend/      FastAPI + SQLite service
├── assets/       Product assets (reserved)
└── docs/         Product documentation (reserved)
```

## Run locally

Start the API from `backend`:

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

Then start the client from `frontend`:

```bash
npm install
npm run dev
```

Open the address printed by Vite (normally `http://localhost:5173`). The API docs are at `http://localhost:8000/docs`.

For production, set a unique `SECRET_KEY` and optional `OPENAI_API_KEY` in `backend/.env` (the included advisor fallback works without a key). Screenshots can be added to `assets/`.

## Future scope

Institution integrations, verified current college data, calendar mentoring, multilingual assessments, and live LLM responses can be layered on top of the existing REST architecture.
