# AGENTS.md

## Backend architecture

The backend (`capability-launcher-backend/`) follows a layered architecture.

### Layers

| Layer | Contents |
|---|---|
| `domain/` | Business components: domain entities, exceptions and ports (`ports.py`: interfaces for repositories and other external dependencies). Pure logic, no I/O. |
| `services/` | Use cases that combine domain objects and ports. |
| `adapters/` | Implementations of domain interfaces, grouped as `adapters/<domain>/<technology>/` (e.g. `adapters/runs/postgres/`, `adapters/capabilities/uv/`). |
| `entrypoints/` | Transport layer — HTTP in this project (FastAPI app, routes, request/response schemas, dependency wiring). |
| `infra/` | Independent low-level components: DB connections, settings, logging, etc. |
| `bootstrap/` | Lives next to `app/`, not inside it. One-off scripts run outside the API (e.g. `seed_examples`). |
| `migrations/` | Lives next to `app/`, not inside it. Alembic migrations; `env.py` targets `Base.metadata`. Generate with `make migration m="..."`, apply with `make migrate`. |

### Allowed dependencies

| Layer | May import from |
|---|---|
| `domain` | nothing |
| `services` | `domain` only |
| `adapters` | everything except `entrypoints` |
| `entrypoints` | everything |
| `infra` | nothing |
| `bootstrap` | everything except `entrypoints` |
| `migrations` | `adapters` (table definitions) and `infra` only |

Rules that follow from this:

- Services depend on port **interfaces** from `domain`, never on concrete adapters or `infra`. Concrete implementations are injected from `entrypoints` (e.g. FastAPI dependencies).
- Anything a service needs from the outside world (storage, running processes, building environments) is declared as an interface in `domain` and implemented in `adapters`.
- `infra` components must stay generic and reusable: they know nothing about capabilities, runs or any other domain concept.
- Never add an import that breaks these rules; if a change seems to need one, introduce an interface in `domain` instead.
- **Endpoints call services only** — never adapters or ports directly — and **each endpoint calls exactly one service method**. If an endpoint needs more (several steps, data from several sources), add a service method that does the orchestration and returns everything the endpoint needs (e.g. a read model like `CapabilityDetails`).

## Unit tests

### Layout

- Unit tests live in `capability-launcher-backend/tests/unit/`.
- They mirror the structure of `app/`; each file is the module's name prefixed with `test_`:

  ```
  app/services/runs.py                  →  tests/unit/services/test_runs.py
  app/adapters/capabilities/postgres/capabilities.py →  tests/unit/adapters/capabilities/postgres/test_capabilities.py
  ```

### Structure

- Tests are written as **classes**. One class = the test suite for **one public function or method**, e.g. `class TestRunsServiceStart`.
- Each method in the class is **one test case**, named after the scenario: `test_success`, `test_timeout`, `test_exception`, `test_not_found`, …

### Isolation

- Every other public call made by the function under test is **mocked**.
- Internal (private) functions are called for real, unless they do a long operation (I/O, subprocesses, sleeps, network) — then they are mocked too.

### Tools

- **pytest** as the test runner.
- Async tests run through **pytest-asyncio** in auto mode: write `async def test_…` with no marker.
- **`unittest.mock`** for mocking. Apply patches as **decorators** (`@patch(...)`, `@patch.object(...)`); do not use pytest's `monkeypatch`.
- **polyfactory** for test data: build domain objects and fixtures with factories instead of constructing them by hand.

### Example

```python
from unittest.mock import ANY, AsyncMock, MagicMock, patch

import pytest

from app.domain.capabilities.exceptions import CapabilityNotFoundError
from app.services.runs import RunsService
from tests.unit.factories import CapabilityFactory


def make_service(runs=None, capabilities=None, scheduler=None):
    schema_validator = MagicMock()
    schema_validator.validate.return_value = []
    return RunsService(
        runs=runs or AsyncMock(),
        capabilities=capabilities or AsyncMock(),
        storage=MagicMock(),
        environments=AsyncMock(),
        artifacts=AsyncMock(),
        processes=AsyncMock(),
        scheduler=scheduler or AsyncMock(),
        schema_validator=schema_validator,
    )


class TestRunsServiceStart:
    @patch("app.services.runs.Run.create")
    async def test_success(self, create_mock):
        capability = CapabilityFactory.build()
        runs, capabilities, scheduler = AsyncMock(), AsyncMock(), AsyncMock()
        capabilities.get.return_value = capability
        service = make_service(runs, capabilities, scheduler)

        run = await service.start(capability.id, {"text": "x"})

        assert run is create_mock.return_value
        runs.add.assert_awaited_once_with(run)
        scheduler.submit.assert_awaited_once_with(run, ANY)

    async def test_not_found(self):
        capabilities = AsyncMock()
        capabilities.get.return_value = None
        service = make_service(capabilities=capabilities)

        with pytest.raises(CapabilityNotFoundError):
            await service.start(CapabilityFactory.build().id, {})
```
