# Meter Reading Project

## Overview

This project includes a Python FastAPI backend and a React/Vite frontend for querying meter billing data via a SQL Server database and generating chart visualizations.

- Backend: `backend/main.py`
- Frontend: `frontend/`
- Python requirements: `requirements.txt`
- Frontend package config: `frontend/package.json`

> Note: The backend currently imports `query_service.py` from the project root, so the root file is the active SQL query service used by the API.

---

## Prerequisites (Windows 10)

1. Python 3.10 or newer
   - Recommended: Python 3.11
   - Install from https://www.python.org/downloads/windows/
   - Add Python to PATH during installation.

2. Node.js 18+ and npm
   - Download from https://nodejs.org/

3. Microsoft SQL Server or SQL Server Express
   - Install a local SQL Server instance.
   - Make sure you can connect with SQL Server authentication.

4. Microsoft ODBC Driver 17 for SQL Server
   - Download and install from https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server

5. Ollama local model/runtime
   - The backend uses `langchain_community.llms.Ollama` and expects a local Ollama service with the `mistral:7b` model available.
   - Install and run Ollama according to https://ollama.ai/docs.

6. Project-specific database values
   - Backend code currently uses the following SQL Server connection values in `query_service.py`:
     - Server: `localhost`
     - Database: `meter_project`
     - UID: `DB_USER`
     - PWD: `DB_PASSWORD`
   - If your SQL Server database name or credentials differ, update `query_service.py` accordingly.

---

## Backend Setup

### 1. Create a Python virtual environment

Open PowerShell in the project root directory and run:

```powershell
cd "c:\Users\AMD\Downloads\meter reading project"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks script execution, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### 2. Install Python dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 3. Prepare SQL Server

- Confirm the SQL Server instance is running.
- Confirm the target database exists (for example, `meter_project`).
- If needed, create the database manually in SQL Server Management Studio or via T-SQL.

### 4. Run the backend API

From the project root:

```powershell
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

The backend API will be available at `http://localhost:8000`.

### 5. Optional database migration

The repository contains `db_migrate.py` with Excel import logic. If you want to use it, run the script directly after ensuring the connection values and Excel file path are correct.

---

## Frontend Setup

### 1. Install Node dependencies

Open a new terminal or PowerShell in the `frontend` folder:

```powershell
cd "c:\Users\AMD\Downloads\meter reading project\frontend"
npm install
```

### 2. Run the React/Vite app

```powershell
npm run dev
```

The frontend will start on `http://localhost:5173` and proxy API requests to `http://localhost:8000/api`.

---

## How to Use

1. Start the backend first with `uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000`.
2. Start the frontend with `npm run dev` from `frontend/`.
3. Open the browser at `http://localhost:5173`.
4. Enter a natural language question in the UI.
5. The frontend sends requests to `/api/ask`, the backend generates SQL, runs it against SQL Server, and returns a chart spec.

---

## Important Notes

- The backend code expects a local Ollama model service and a valid `mistral:7b` model.
- The root `query_service.py` is the active query engine used by `backend/main.py`.
- If your database connection details differ, update `query_service.py` before running the backend.
- The frontend proxy is configured in `frontend/vite.config.js` to forward `/api` calls to `http://localhost:8000`.

---

## Troubleshooting

- `pyodbc` installation issues: confirm ODBC Driver 17 is installed and restart your terminal.
- `uvicorn` not found: make sure the virtual environment is activated and `uvicorn` installed.
- Backend import failures: run from the project root so Python can resolve `query_service.py`.
- Ollama failures: verify Ollama is running and the model name is available.
