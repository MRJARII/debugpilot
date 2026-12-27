# DebugPilot

### AI-Powered Autonomous Software Debugging & Repair Platform

DebugPilot is a full-stack autonomous debugging workspace that registers local Python projects, discovers and runs `pytest` or `unittest` suites, creates issue records from real test failures, analyzes stack traces and AST structure, generates and validates code patches with Gemini, executes multi-attempt self-correction, and verifies fixes or rolls back cleanly.

---

## Technology Stack

- **Backend:** Python 3.14, FastAPI, Uvicorn, SQLAlchemy, SQLite (`ai/debugpilot.db`), Pytest, Subprocess Sandbox
- **AI Engine:** Google GenAI SDK (`gemini-3.1-flash-lite` configurable via `GEMINI_MODEL`) + **Deterministic Demo / Fallback Mode** for offline demo repositories
- **Frontend:** React 19, Vite, Tailwind CSS v4, Lucide React, self-hosted `General Sans` and `IBM Plex Mono` fonts

---

## Implemented Functionality

1. **Dynamic Python Project Registration & Inspection (`Projects`):**
   - Register any local Python directory (`POST /api/projects`), validate directory boundaries, and inspect detected source files, test files, configuration/dependency files (`requirements.txt`, `pyproject.toml`, `setup.py`, `pytest.ini`), entry points, frameworks, and test runners (`pytest` / `unittest`).
   - Read source files safely inside registered project roots (`GET /api/projects/{id}/file`).
2. **Automatic Test Discovery & Issue Creation (`Scan for Errors`):**
   - Execute discovered `pytest` or `unittest` suites (`POST /api/projects/{id}/scan`) in isolated subprocesses with secret-stripped environments and timeouts.
   - Parse failing test names, error messages, and tracebacks, and persist deduplicated `OPEN` issues in SQLite.
3. **Autonomous Debugging & Multi-Attempt Self-Correction (`Debug Workspace`):**
   - Parse Python tracebacks (standard and `pytest --tb=short`), inspect project files, capture an immutable clean baseline, run baseline tests, formulate a root-cause hypothesis, synthesize a candidate patch, and validate syntax/security via AST (`patch_validator.py`).
   - Apply patches with automatic backup, re-run tests, and self-correct up to `MAX_DEBUG_ATTEMPTS` (default `3`) if verification fails, restoring the clean baseline if all attempts fail.
4. **Persistent Audit Trail (`Dashboard` & `History`):**
   - Persist projects, issues, debug sessions, agent steps, hypotheses, patches, test runs, and chronological attempt history in SQLite (`ai/debugpilot.db`).
5. **Three Bundled Demo Repositories (`ai/demo/`):**
   - `PRJ-DEMO-01` — **Demo Authentication API** (`ai/demo/demo_project`): `TypeError` on missing user lookup in `auth_service.py`
   - `PRJ-DEMO-02` — **Demo Calculator Service** (`ai/demo/demo_calc_api`): `ZeroDivisionError` in `calculator.py`
   - `PRJ-DEMO-03` — **Demo Shopping Cart API** (`ai/demo/demo_cart_api`): `TypeError` on `None` item price in `cart_service.py`

---

## Project Structure

```text
debugpilot/
├── ai/
│   ├── app/
│   │   ├── main.py                 # FastAPI application, CORS, /api/health & SPA static server
│   │   ├── database.py             # SQLite configuration (ai/debugpilot.db) & additive migrations
│   │   ├── models.py               # SQLAlchemy entities & Pydantic schemas
│   │   ├── routes/                 # API routers (projects, issues, debug)
│   │   ├── services/               # agent_service, gemini_service, patch_service, project_service
│   │   └── tools/                  # inspect_project, read_file, stack_trace_parser, code_analyzer,
│   │                               # patch_validator, run_tests, apply_patch, git_diff, path_utils
│   ├── demo/                       # 3 isolated demo Python repositories
│   ├── tests/                      # Automated backend & E2E test suites (isolated temp SQLite DBs)
│   ├── debugpilot.db               # Live application SQLite database
│   ├── requirements.txt
│   └── run.py                      # Unified backend + built SPA launcher
├── frontend/
│   ├── public/fonts/general-sans/  # Self-hosted General Sans webfonts
│   ├── src/
│   │   ├── api/client.js           # Axios API client (/api)
│   │   ├── components/             # Layout, UI primitives, Timeline, RootCause, Diff, Test, Attempt cards
│   │   └── pages/                  # Dashboard, ProjectsPage, IssuesPage, DebugSession, HistoryPage
│   ├── dist/                       # Production build served by FastAPI
│   └── package.json
├── .env.example
└── README.md
```

---

## Quick Start Guide

### 1. Install Dependencies & Build Frontend
Ensure **Python 3.10+** and **Node.js 18+** are installed.

```bash
# Install Python backend dependencies
python -m pip install -r ai/requirements.txt

# Install frontend dependencies and build production bundle
cd frontend
npm install
npm run build
cd ..
```

### 2. Configure Environment (Optional for Demo Repos, Required for Custom Projects)
Copy `.env.example` to `.env` and set `GEMINI_API_KEY`:

```env
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-3.1-flash-lite
MAX_DEBUG_ATTEMPTS=3
```

### 3. Start the Unified Server

```bash
python ai/run.py
```

Open **[http://127.0.0.1:8000](http://127.0.0.1:8000)** in your browser.

---

## Running Automated Tests & Checks

```bash
# Backend unittest suite (uses isolated temporary SQLite databases)
python -m unittest ai.tests.test_backend_reliability ai.tests.test_genuine_agent ai.tests.test_multi_attempt_agent ai.tests.test_dynamic_projects

# Backend pytest suite
python -m pytest ai/tests/test_backend_reliability.py ai/tests/test_genuine_agent.py ai/tests/test_multi_attempt_agent.py ai/tests/test_dynamic_projects.py -v

# Frontend lint & production build
cd frontend
npm run lint
npm run build
```

---

## Current Limitations

- **Gemini Required for Custom Projects:** Deterministic offline fallback patches exist only for the three bundled demo repositories (`PRJ-DEMO-01`, `PRJ-DEMO-02`, `PRJ-DEMO-03`). Arbitrary newly registered Python projects require a reachable Gemini API key.
- **Python Environment Execution:** Discovered `pytest`/`unittest` suites execute using the backend's Python interpreter (`sys.executable`); missing third-party packages in a target project are reported as dependency/collection errors rather than auto-installed.
- **Test-Driven Discovery Scope:** `Scan for Errors` discovers bugs by executing existing `pytest` or `unittest` suites; projects without tests report `no_tests` instead of fabricating issues.
- **Single-User Local Workspace:** Designed for local developer/viva execution without multi-user authentication.

## Future Scope

- Per-project isolated virtual environments (`venv` / container sandboxing).
- Multi-language support beyond Python.
- Remote GitHub/GitLab repository cloning and PR creation.
- Multi-user authentication and role-based workspace access.

---

## Credits

Built by my brother and his project partner.
