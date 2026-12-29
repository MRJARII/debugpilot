# DebugPilot

DebugPilot finds and fixes bugs in Python projects. It runs a project's tests, traces each failure to its cause, writes a patch with Google Gemini, and re-runs the tests to check that the fix works. If it doesn't, the original code is restored.

![DebugPilot debug workspace showing the steps taken, the root cause and the source code](docs/images/debug-workspace.png)

## Features

- **Finds bugs from real test failures.** Runs existing `pytest` or `unittest` suites and opens an issue for each failing test.
- **Explains the cause.** Reads the stack trace and source code, then names the file and function at fault, with evidence.
- **Checks patches before using them.** Each patch goes through syntax and safety checks and is shown as a diff for review.
- **Retries when a fix fails.** Makes up to three attempts by default, using the new test output each time.
- **Rolls back safely.** Files are backed up first and restored if no attempt passes.
- **Keeps a full history.** Projects, issues, patches and test runs are saved in SQLite.

| Patch review | Dashboard |
| --- | --- |
| ![Patch review screen with a verified fix](docs/images/patch-review.png) | ![Dashboard with projects and recent sessions](docs/images/dashboard.png) |

## How it works

```mermaid
flowchart LR
    A[Run tests] --> B[Parse stack trace]
    B --> C[Analyse source code]
    C --> D[Write patch]
    D --> E{Passes checks?}
    E -- Yes --> F[Review, apply and re-run tests]
    E -- No --> H
    F -- Pass --> G[Verified]
    F -- Fail --> H{Attempts left?}
    H -- Yes --> D
    H -- No --> I[Restore original code]
```

More detailed diagrams are in [`diagrams/`](diagrams).

## Tech stack

| Part | Built with |
| --- | --- |
| Backend | Python, FastAPI, SQLAlchemy, SQLite |
| AI | Google Gemini through the Google GenAI SDK |
| Frontend | React 19, Vite, Tailwind CSS 4 |
| Tests | pytest, unittest, Oxlint |

## Getting started

You need Python 3.10 or newer and Node.js 22 or newer.

**1. Install and build**

```bash
git clone https://github.com/MRJARII/debugpilot.git
cd debugpilot
python -m pip install -r ai/requirements.txt

cd frontend
npm ci
npm run build
cd ..
```

**2. Create your settings file**

```bash
cp .env.example .env
```

On Windows Command Prompt, use `copy .env.example .env`.

**3. Start the app**

```bash
python ai/run.py
```

Open <http://127.0.0.1:8000>. Three demo projects with known bugs are loaded for you, and they work without an API key.

To debug your own projects, add a [Gemini API key](https://aistudio.google.com/apikey) to `.env` and restart the app.

### Settings

| Variable | Purpose | Value in `.env.example` |
| --- | --- | --- |
| `GEMINI_API_KEY` | Needed for your own projects | Empty |
| `GEMINI_MODEL` | Gemini model to use | `gemini-3.1-flash-lite` |
| `MAX_DEBUG_ATTEMPTS` | Fix attempts per session | `3` |
| `DEBUGPILOT_SEED_DEMO` | Loads the demo projects at startup | `true` |

Never commit `.env`. It is already listed in `.gitignore`.

## Running the tests

Build the frontend first, because one test checks that it is served correctly.

```bash
python -m pytest ai/tests --ignore=ai/tests/smoke_test_live_gemini.py
```

The ignored file calls the live Gemini API and needs a key. To lint the frontend, run `npm run lint` in `frontend/`.

## Project structure

```text
debugpilot/
├── ai/
│   ├── app/
│   │   ├── routes/      # API endpoints for projects, issues and debugging
│   │   ├── services/    # Debugging agent, Gemini, patches and projects
│   │   └── tools/       # Test runner, stack trace parser, patch validator
│   ├── demo/            # Three small projects with known bugs
│   ├── tests/           # Backend tests
│   └── run.py           # Starts the app
├── frontend/            # React interface
├── diagrams/            # Design diagrams
└── docs/images/         # Screenshots
```

With the app running, the API reference is at <http://127.0.0.1:8000/docs>.

## Limitations

- **Run it only on code you trust.** Tests run on your machine with your Python installation, not in a container.
- It can only find bugs that a test already catches.
- Packages your project needs must be installed beforehand.
- It is a single-user local tool with no login.

## Roadmap

- A separate environment for each project
- Support for languages other than Python
- Cloning from GitHub or GitLab and opening pull requests
- User accounts and roles

---

## Credits

Built by my brother and his project partner.
