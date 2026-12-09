# Capability Launcher

Publish small Python scripts ("capabilities") with their own dependencies, then run them from a web UI or the HTTP API.
Each capability gets its own isolated environment, built with `uv` when it is published, so capabilities on different
Python and library versions run side by side.

- `capability-launcher-backend/` — FastAPI API, Postgres, environment builds and runs
- `capacity-launcher-frontend/` — React UI
- `examples/` — example capabilities, published by the seed script

## Run everything with Docker

Requirements: Docker with Compose.

```bash
docker compose up --build
```

| Service | What it does | Address |
|---|---|---|
| `postgres` | Database | `localhost:5432` |
| `migrate` | Applies the database migrations, then exits | — |
| `api` | Backend API | http://localhost:8000 (docs at `/docs`) |
| `seed` | Publishes the examples through the API once it is healthy, then exits | — |
| `web` | UI | http://localhost:8080 |

Open http://localhost:8080. The examples appear right away with the status *Building environment*; each one becomes
runnable once its environment is ready (the first build downloads Python versions and packages, so it can take a minute
or two).

Ports can be changed with `API_PORT`, `WEB_PORT` and `POSTGRES_DB_PORT`. The UI calls the API at
`http://localhost:${API_PORT}`, so open it from the same machine.

Data (database, uploaded files, environments, run outputs) lives in Docker volumes. To start from scratch:

```bash
docker compose down -v
```

After changing backend code, rebuild with `--build`: `migrate`, `api` and `seed` each have their own image.

## Run locally without Docker

Requirements: Python 3.14, [uv](https://docs.astral.sh/uv/), Node.js 22, and a Postgres (the one from compose is fine).

**1. Database**

```bash
docker compose up -d postgres
```

**2. Backend** (in `capability-launcher-backend/`)

```bash
cp .env.example .env          # settings; the defaults match the compose Postgres
uv sync
source .venv/bin/activate
make migrate
python -m app.main            # API on http://localhost:8000
```

`uv` must stay on the `PATH`: the API runs it to build each capability's environment. Files, environments and run
outputs go to `DATA_DIR` (default `data/`).

**3. Examples** (with the API running, in a second terminal in `capability-launcher-backend/`)

```bash
source .venv/bin/activate
make seed                     # skips examples that are already published
```

**4. Frontend** (in `capacity-launcher-frontend/`)

```bash
npm install
npm run dev                   # http://localhost:5173
```

The UI calls the API directly at `VITE_API_URL` (default `http://localhost:8000`, see `.env.example`). The API must
allow the UI's origin through CORS: its `ALLOWED_ORIGINS` setting (comma-separated, default `*`).

**Checks**

- Backend (in `capability-launcher-backend/`, venv active): `make unit-tests`, `make lint`, `make typing`, `make arch`
  (layer rules).
- Frontend (in `capacity-launcher-frontend/`): `npm run typecheck`, `npm run build` (type check + production bundle into
  `dist/`), `npm run preview` (serves the built bundle).

## Frontend

React + TypeScript single-page app built with Vite, React Router, TanStack Query and `@rjsf/core` (run forms generated
from each capability's `inputs` JSON Schema).

```
capacity-launcher-frontend/src/
  api/          fetch client (unwraps `{ result }`, ApiError), types, TanStack Query hooks
  lib/          uiSchema from inputs + ajv validator, folder picker helpers, output formatting, 409/force retry
  components/   Layout, CapabilityForm (rjsf), RunHistory, RunResult, badges, errors
  pages/        Catalog, Capability, Run, Publish (create + edit)
```

In Docker, the `web` service is an nginx image that only serves the static bundle. `VITE_API_URL` is a build argument,
because Vite inlines it into the bundle; compose sets it to `http://localhost:${API_PORT:-8000}`. The image build runs
`npm ci`, so `package-lock.json` must be committed.

## Writing a capability

### Folder structure

```
my_capability/
  capability.yaml     # manifest (optional when it is filled in as form fields in the UI)
  pyproject.toml      # required
  uv.lock             # required
  main.py             # required: the entrypoint named in the manifest
  README.md           # optional: rendered on the capability's page
  ...                 # any other files the entrypoint needs (modules, data, templates)
```

Rules checked on publish (any failure rejects the whole upload with a list of every problem):

- `pyproject.toml`, `uv.lock` and the entrypoint must be present.
- Paths must be relative, with no `..` and no duplicates. If every file sits in one top-level folder (as when picking a
  folder in the UI), that folder is stripped.
- At most 200 files and 20 MB in total.
- `.venv`, `__pycache__`, `.git`, `.idea` and `.DS_Store` are skipped.
- `capability.yaml` is read and then dropped: the manifest is stored only in the database.

Publishing again (from the capability's *Edit* page or `PUT /api/v1/capabilities/{id}`) replaces **all** the files.

### Dependencies: `pyproject.toml` and `uv.lock`

The environment is built with `uv sync --frozen --no-dev --no-install-project`, so:

- `pyproject.toml` needs a `[project]` table with `requires-python` (the Python version to use; uv downloads it if
  needed) and `dependencies`.
- `uv.lock` must be generated from it: run `uv lock` in the folder before publishing. The lock file is used as-is and
  never updated by the launcher.
- The folder is not installed as a package. Modules next to the entrypoint can still be imported, because Python puts
  the script's folder on `sys.path`.

```toml
[project]
name = "my-capability"
version = "1.0.0"
requires-python = "==3.14.*"
dependencies = ["pandas>=2.3,<3"]
```

The environment is built when the capability is published, not when it runs. A republish rebuilds it only when
`pyproject.toml` or `uv.lock` changed, or when the previous build failed. A failed build shows uv's output on the
capability's page, and the capability can't run until it is fixed and republished.

### Manifest: `capability.yaml`

```yaml
name: CSV Statistics                  # required, shown in the catalog
description: Summary statistics for a CSV file.   # optional
entrypoint: main.py                   # required: path of the script, relative to the folder
inputs:                               # required: JSON Schema of the run parameters
  type: object
  required: [file]
  properties:
    file:
      type: string
      title: CSV file
      format: data-url                # file upload
    column:
      type: string
      title: Column
      description: Only describe this column
```

- Only these four keys are allowed; anything else is rejected.
- `entrypoint` must match a file path exactly (`main.py` or `src/run.py`, not `./main.py`).
- `inputs` must be a valid JSON Schema with `type: object`, and every name in `required` must be in `properties`. It can
  also be written as a JSON string.
- The UI publish form sends the same four fields as form fields. When it does, an uploaded `capability.yaml` is ignored.

`inputs` drives both validation (parameters that don't match are rejected with 422 before a run starts) and the run
form in the UI. Useful schema features:

| Schema | Form widget |
|---|---|
| `type: string` | text field |
| `type: string`, `format: textarea` | multi-line text |
| `type: string`, `format: data-url` | file upload |
| `enum: [...]` | drop-down |
| `type: integer` / `number`, `minimum`, `maximum` | number field with limits |
| `type: boolean` | checkbox |
| `title`, `description`, `default` | label, help text, initial value |

### Entrypoint script

The launcher runs `<environment python> <entrypoint>` for each run.

| | |
|---|---|
| **Input** | stdin, one JSON object: `{"params": {...}}`, already validated against `inputs`. |
| **Output** | Everything printed to stdout is the run's *Output*. JSON output is pretty-printed in the UI. |
| **Logs** | stderr is the run's *Logs*: progress messages, warnings, tracebacks. |
| **Files** | Save downloadable files into the folder in `LAUNCHER_OUTPUT_DIR` (subfolders allowed). Images are previewed in the UI. |
| **Result** | Exit code 0 means *Succeeded*; any other exit code, or an uncaught exception, means *Failed*. |
| **Timeout** | The process is killed after `RUN_TIMEOUT_SECONDS` (default 60) and the run fails. |

Things to keep in mind:

- The working directory is the run's own folder (`LAUNCHER_RUN_DIR`), not the capability's folder. Open the
  capability's own files relative to the script: `Path(__file__).parent / "data.json"`.
- The environment variables are minimal: `PATH`, `HOME` (the run folder), `LANG`, `PYTHONUNBUFFERED`,
  `PYTHONIOENCODING`, `LAUNCHER_RUN_DIR` and `LAUNCHER_OUTPUT_DIR`. No other variables or secrets from the host are
  passed through.
- Output and logs are shown when the run finishes, not live, and each is capped at about 1 million characters.
- A `format: data-url` parameter arrives as a string like `data:text/csv;name=weather.csv;base64,<content>`. Decode it
  yourself (see `examples/csv_stats/main.py`).

Minimal entrypoint:

```python
import json
import os
import sys
from pathlib import Path

params = json.load(sys.stdin)["params"]
print(f"processing {params}", file=sys.stderr)

(Path(os.environ["LAUNCHER_OUTPUT_DIR"]) / "result.txt").write_text("done")
print(json.dumps({"ok": True}))
```

## Examples

| Example | Python / dependencies | Inputs | What it does |
|---|---|---|---|
| `hello_world` | 3.14, none | `name` | Prints `Hello <name>`. The minimal capability. |
| `text_tools` | 3.14, none | `operation` (`upper`, `lower`, `title`, `reverse`, `word_count`), `text` | Transforms the text and prints it. `word_count` prints JSON with words, characters and lines. |
| `csv_stats` | 3.14, pandas 2.x | `file` (CSV upload), `column` (optional) | Prints descriptive statistics for each column as JSON and saves them as `stats.csv`. An unknown `column` fails the run and lists the available columns. Shows file inputs and output files. |
| `legacy_chart` | 3.12, numpy 1.26 + matplotlib 3.8 | `function` (`sin`, `cos`, `tanh`, `sinc`), `points` (10–5000), `title` | Plots the function over −10…10 and saves it as `chart.png` (previewed in the UI). Prints the min/max values and the Python and library versions it ran with. Shows an old stack running next to Python 3.14 capabilities. |
| `broken_example` | 3.14, none | `divisor` (default 0) | Divides 1 by `divisor`, so with the default it crashes with `ZeroDivisionError`. The run fails with the traceback in its logs, and every other capability keeps working. |
