# Contract Management

Full-stack Contract Management starter repository with a **FastAPI** backend and a **React (Vite)** frontend.

## Project Structure

```text
Contract-Management/
├── backend/              # FastAPI application
│   ├── app/
│   │   ├── routes/       # API route handlers
│   │   ├── config.py     # App configuration
│   │   ├── main.py       # FastAPI entrypoint
│   │   └── schemas.py    # Pydantic request/response models
│   ├── .env.example
│   └── requirements.txt
├── frontend/             # React + Vite application
│   ├── src/
│   │   ├── api/          # Backend API client
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── .env.example
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── test/                 # Automated tests
│   └── test_contracts_api.py
├── .gitignore
└── README.md
```

## Getting Started

### 1. Backend (FastAPI)

```bash
cd backend
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- API root: http://localhost:8000
- Interactive docs (Swagger): http://localhost:8000/docs
- Health check: http://localhost:8000/health

### 2. Frontend (React + Vite)

```bash
cd frontend
npm install
npm run dev
```

- App URL: http://localhost:5173
- Vite proxies `/api/*` requests to `http://localhost:8000` by default.

### 3. Running Tests

From the repository root (with the backend virtual environment activated):

```bash
pytest test
```
