# FinSight AI

A financial research workspace designed to connect historical comparisons to evidence in company reports. Day 1, Module 1 delivers a local service overview. It checks API reachability, SQLite, full-text search and optional key presence. Report import, financial data, comparisons and AI calls are future work. No investment advice.

## Windows setup

Use Python 3.12 with SQLite FTS5, Node.js 20.9+ (tested with 26.12), npm and Git. Open the repository root in VS Code. In PowerShell run once

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
npm.cmd --prefix frontend ci
```

Defaults work without environment files. For overrides copy backend/.env.example to backend/.env and frontend/.env.example to frontend/.env.local if absent. Restart after edits and rebuild for production.

|Setting|Meaning|
|---|---|
|APP_ENV|Backend environment label, development by default|
|DATABASE_PATH|Absolute or repository-relative SQLite path, default data/finsight.sqlite3. Keep custom files outside version control|
|FRONTEND_ORIGIN|Exact allowed browser origin, default http://localhost:3000|
|GEMINI_API_KEY|Optional backend-only secret. Presence does not validate provider access|
|NEXT_PUBLIC_API_BASE_URL|Public FastAPI origin without route suffix, default http://127.0.0.1:8000|

## Run from two root terminals

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

```powershell
npm.cmd --prefix frontend run dev
```

Open [Overview](http://localhost:3000), [API docs](http://127.0.0.1:8000/docs) and [health JSON](http://127.0.0.1:8000/api/v1/health). Stop the API with Ctrl+C, refresh the status and verify unknown results. Restart it and select Retry.

## Verify

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix frontend ls --depth=0
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run build
```

FastAPI serves typed JSON through Uvicorn. SQLite uses Python's standard library. Next.js App Router renders React with TypeScript and Tailwind CSS. See [file map](docs/FILE_MAP.md) and [test record](docs/TESTING.md).
