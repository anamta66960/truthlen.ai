# TruthLens AI — SDA CCP Interactive Prototype

A responsive React + Flask research prototype for **AI-Powered Fake News and Deepfake Detection Framework for Urdu Social Media**.

## Important research limitation

The detection endpoints deliberately return **DEMO** outputs. The Urdu endpoint uses a small illustrative keyword heuristic; the image endpoint returns a deterministic placeholder score derived from the uploaded file bytes. Neither endpoint runs XLM-RoBERTa, a CNN, forensic analysis, or external fact-checking. Scores are not calibrated confidence values and must not be used as research findings.

## Features

- User registration and login, plus seeded demo user/admin accounts.
- Signed Flask sessions; admin API routes require an administrator session.
- User dashboard and separate admin navigation.
- Urdu text submission, validation, sample text, result state and saved history.
- Image upload validation (PNG/JPG/JPEG/WEBP, 8 MB maximum), preview, result state and saved history.
- Searchable detection history, CSV activity export and admin user management.
- Responsive desktop/mobile layouts with enlarged typography (minimum 14px for normal UI text; 16px for 14px text).
- Flask REST API and SQLite persistence.

## Local requirements

- Python 3.10+
- Node.js 18+
- npm

## Run locally on Windows

### 1. Backend terminal

```powershell
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
py app.py
```

Flask runs at `http://localhost:5000`.

### 2. Frontend terminal

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

Local demo logins:

- User: `user@truthlens.ai` / `user123`
- Admin: `admin@truthlens.ai` / `admin123`

## Deploy publicly on Render

The project is configured as a **single Docker-based Render web service**. Docker builds React, installs Flask, and serves the frontend and `/api/*` endpoints from the same public origin. In local Vite development, the frontend calls `http://localhost:5000/api`; in deployment, it calls `/api` on the same domain.

1. Create a GitHub repository named `truthlens-ai`.
2. Extract this ZIP and upload the **contents of the `truthlens-ai` folder** to the repository root. The root must contain `render.yaml`, `Dockerfile`, `backend/`, and `frontend/`.
3. Sign in to Render, choose **New + → Blueprint**, connect the GitHub repository, and review the service.
4. When prompted for `DEMO_ADMIN_PASSWORD`, set a new, unique administrator password. Do not use `admin123` on a public site. Render generates `SECRET_KEY` automatically.
5. Deploy the Blueprint. When it is live, Render provides an HTTPS URL such as `https://truthlens-ai.onrender.com` (the exact subdomain depends on availability).
6. User demo: `user@truthlens.ai` / `user123`. Administrator: `admin@truthlens.ai` and the `DEMO_ADMIN_PASSWORD` value you configured in Render.

### Hosting limitations and security

- Render free web services can spin down after 15 minutes without traffic and may take around a minute to wake. The free filesystem is ephemeral, so SQLite data can be lost when the service sleeps, restarts, or redeploys. Persistent records require a managed database or a paid persistent disk.
- Admin API endpoints use signed Flask sessions and check the administrator role. Do not upload confidential content or reuse real-world passwords; this remains an academic demo.
- The demo user account is shared for evaluation. Do not treat the site as a private service.
- Detection outputs remain **DEMO only**. XLM-RoBERTa and CNN are not integrated, so scores are illustrative and must not be reported as model performance.

## SDA architecture notes

- Presentation layer: React screens, forms, navigation and result views.
- Application/API layer: Flask routes validate requests and coordinate use cases.
- Strategy Pattern: `DetectionStrategy`, `TextDetectionStrategy`, `ImageDetectionStrategy`.
- Factory Pattern: `DetectorFactory.create(content_type)` chooses the detector.
- Persistence layer: SQLite tables for users and detection records. A managed database is recommended for public deployment with persistent records.
- Future model adapters: XLM-RoBERTa for Urdu NLP and a trained CNN for image manipulation analysis.
