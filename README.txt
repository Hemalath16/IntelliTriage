# IntelliTriage frontend configuration fix

This package addresses the verified frontend deployment configuration problem:
1. Production frontend currently falls back to `http://127.0.0.1:5000`, which points to the visitor's own computer.
2. GitHub Pages build does not pass `VITE_API_BASE_URL`.
3. Flask CORS currently permits only localhost frontend origins.

It does NOT create a new assessment_sessions table or change the clinical workflow. The existing assessment_id is already used to scope clinical observations and evaluator requests. Do not apply the speculative assessment_sessions migration from the earlier chat.

## Before applying
- Commit or stash your current work.
- Extract this ZIP into the repository root (the folder containing `.git`).
- Run `Apply-FrontendFix.ps1` in PowerShell from the repository root.

## Configure GitHub
In repository Settings -> Secrets and variables -> Actions -> Variables, create:
- Name: VITE_API_BASE_URL
- Value: your deployed Flask API base URL, e.g. `https://your-backend-host.example.com` (no trailing slash)

In the backend hosting environment, set:
- FRONTEND_ORIGINS=https://hemalath16.github.io,http://localhost:5173,http://127.0.0.1:5173

Replace the GitHub Pages origin if your repository uses a different owner/domain.

GitHub Pages must be configured in repository Settings -> Pages -> Build and deployment -> Source -> GitHub Actions. The workflow cannot enable this repository setting itself.

## After applying
```powershell
cd src\frontend
npm ci
npm run lint
npm run build
```
Then commit and push:
```powershell
cd ..\..
git status
git add src/frontend/src/services/api.js src/backend/app.py .github/workflows/nextjs.yml
git commit -m "Fix frontend production API configuration"
git push origin main
```

The Flask backend must be deployed separately; GitHub Pages only hosts static frontend files.
