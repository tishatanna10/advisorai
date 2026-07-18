# Deploying AdvisorAI

AdvisorAI is deployed as two services: the Vite static frontend on Vercel and the FastAPI service on Render. The frontend communicates with the backend through the `VITE_API_URL` environment variable. Do not put backend secrets in Vercel: `VITE_` variables are embedded in the public browser bundle.

## Prerequisites

- Push this repository to GitHub, GitLab, or Bitbucket.
- Have Vercel and Render accounts connected to that repository.
- Choose a permanent Render URL before configuring Vercel.

## 1. Deploy the FastAPI service on Render

1. In Render, select **New +** → **Blueprint** and choose the repository. Render reads [render.yaml](render.yaml).
2. Review the service named `advisorai-api`. Its root directory is `backend`; it installs `requirements.txt` and starts exactly with `uvicorn main:app --host 0.0.0.0 --port $PORT`.
3. Create the service. Render generates `SECRET_KEY` and mounts a persistent disk at `/var/data`; the configured SQLite database lives at `/var/data/advisorai.db`.
4. Open the deployed URL and confirm `https://YOUR-RENDER-URL/health` returns `{"status":"ok"}`. The API documentation is at `/docs`.

Set these Render environment variables in **Environment**:

| Variable | Required value |
| --- | --- |
| `SECRET_KEY` | A long random secret. Render generates one from the blueprint; keep it stable after launch. |
| `DATABASE_URL` | `sqlite:////var/data/advisorai.db` for the attached disk, or a managed PostgreSQL URL. |
| `OPENAI_API_KEY` | Optional. Leave empty to use AdvisorAI’s built-in guidance. |
| `CORS_ORIGINS` | Comma-separated allowed origins, e.g. `https://your-app.vercel.app,http://localhost:5173`. |

If using Postgres, set its connection string as `DATABASE_URL`; the backend normalizes the older `postgres://` scheme automatically. Do not use a `*` CORS origin because authenticated requests send an authorization header.

## 2. Deploy the Vite frontend on Vercel

1. In Vercel, select **Add New** → **Project**, import the same repository, and keep the project root at the repository root.
2. Vercel reads [vercel.json](vercel.json): it runs `npm ci` and `npm run build` inside `frontend`, publishes `frontend/dist`, and rewrites client routes to `index.html`.
3. Before the first deployment, add this Vercel environment variable for **Production**, **Preview**, and **Development** as appropriate:

| Variable | Value |
| --- | --- |
| `VITE_API_URL` | Your Render API origin, for example `https://advisorai-api.onrender.com` (no trailing slash). |

4. Deploy and copy the final `https://your-project.vercel.app` URL.

## 3. Connect both services

1. In Render, update `CORS_ORIGINS` with the final Vercel URL. Keep `http://localhost:5173` for local development if desired.
2. Redeploy Render after changing the value.
3. Redeploy Vercel any time `VITE_API_URL` changes; Vite substitutes it at build time.

For local development, copy `frontend/.env.example` to `frontend/.env.local` and set `VITE_API_URL`. Copy `backend/.env.example` to `backend/.env` and set the backend values. Never commit either local `.env` file.

## Verification checklist

- [ ] `npm ci && npm run build` succeeds in `frontend`.
- [ ] Render build succeeds and `/health` returns HTTP 200.
- [ ] `/docs` loads from the Render URL.
- [ ] A user can sign up and log in from the Vercel URL.
- [ ] `GET /recommendations` returns five recommendations with a bearer token.
- [ ] The assessment saves and dashboard career recommendations load.
- [ ] Browser developer tools show no CORS errors.
- [ ] PDF report download and advisor chat work from the production frontend.

## Deployment files

- `vercel.json` tells Vercel how to install, build, publish, and serve the SPA from the existing `frontend` directory.
- `render.yaml` declares the Render web service, build/start commands, health check, persistent SQLite disk, and required backend variables.
- `.env.example` is the combined environment-variable reference; `frontend/.env.example` and `backend/.env.example` are service-specific local templates.
- The backend reads `DATABASE_URL` and `CORS_ORIGINS` at startup. The frontend reads `VITE_API_URL` at build time.
