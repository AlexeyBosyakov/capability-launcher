# AGENTS.md

## Backend architecture

The backend (`capability-launcher-backend/`) follows a layered architecture.

### Layers

| Layer | Contents |
|---|---|
| `domain/` | Business components: domain entities and interfaces (protocols) for repositories. Pure logic, no I/O. |
| `services/` | Use cases that combine domain objects and repositories. |
| `adapters/` | Implementations of domain interfaces (e.g. filesystem, SQLite, subprocess). |
| `entrypoints/` | Transport layer — HTTP in this project (FastAPI app, routes, request/response schemas, dependency wiring). |
| `infra/` | Independent low-level components: DB connections, settings, logging, etc. |

### Allowed dependencies

| Layer | May import from |
|---|---|
| `domain` | nothing |
| `services` | `domain` only |
| `adapters` | everything except `entrypoints` |
| `entrypoints` | everything |
| `infra` | nothing |

Rules that follow from this:

- Services depend on repository/port **interfaces** from `domain`, never on concrete adapters or `infra`. Concrete implementations are injected from `entrypoints` (e.g. FastAPI dependencies).
- Anything a service needs from the outside world (storage, running processes, building environments) is declared as an interface in `domain` and implemented in `adapters`.
- `infra` components must stay generic and reusable: they know nothing about capabilities, runs or any other domain concept.
- Never add an import that breaks these rules; if a change seems to need one, introduce an interface in `domain` instead.
