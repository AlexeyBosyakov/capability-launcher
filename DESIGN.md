# Design

Describes the key considerations in building the project.

## Assumptions

- Users are trusted internal colleagues: anyone with access may publish and run capabilities. It's the publisher's responsibility to make sure a capability is harmless.
- Runs are short (up to a minute by default) and their results are read after they finish.

## Tools used

- **FastAPI** for the API service, as the most popular API framework for Python nowadays.
- **React** for the frontend, by the task requirement.
- **uv** for building capabilities' environments, as it is the fastest solution for setting up Python virtual environments.
- **Postgres** for storing added capabilities and runs.
- **JSON Schema** for defining capability interfaces, as it is a widely supported standard: the same schema
  validates run parameters on the backend and generates the run form in the UI.

## Key considerations

- **A separate environment per capability.** Provides isolation, which is required for capabilities with conflicting dependencies.
- **Run forms generated from JSON Schema**, as it provides "free" input form. Alternative would be creating each component of each input type manually.

## Project structure

It has been decided to follow the hexagonal architecture with 5 layers (domain, services, adapters, entrypoints, infra)
for simpler unit testing and easier extendability of the project. For example, storing capabilities in S3 instead of
the file system would require implementing only a new adapter and wiring it to the service, without changing the rest
of the application's logic.

### Layers

- **domain** - pure business objects (capabilities and their runs) and operations on them, without any technical
  details.
- **services** - use cases on the domain objects (e.g., adding a new capability requires saving it to the database and
  starting its environment build).
- **adapters** - implementations of the domain ports and repositories.
- **entrypoints** - transport of the service (HTTP with FastAPI in this case).
- **infra** - reusable technical components, without any knowledge of the business details.

## What was left out and could be done next

A few components have been made as temporary, non-production solutions to reduce the time required to build the
prototype:

- **Robust capability execution** - capabilities run as subprocesses of the API process. For production, they should
  run in isolated sandboxes on separate workers (e.g., on Temporal or as message queue consumers).
- **Non-local file storage** (like S3) - for a prototype the file system is enough; for a production system, a much
  more scalable solution would be a dedicated object storage.
- **Running more than one API instance** - locks, run queues and files are local to the API process. Scaling out
  would need a shared job queue with workers, database-level locks and shared file storage.
- **Authentication** - considering this prototype is mostly for internal users, it shouldn't matter a lot.
- **Integration/e2e tests** - the next thing that could bring high value, and would have been implemented with more
  time.
- **CI/CD** - auto testing, linting workflows, building to some prod instance 

## AI tools usage

Mainly Claude Code, for the whole software building cycle (frontend and backend creation, testing, reviewing). Manual
testing and code review have been done as well.

### Alternatives considered

Using OpenSpec for spec-driven development (SDD) had been considered, but was not adopted in the end, because:

- The work under such a paradigm is front-loaded (a lot has to be set up for it to be effective). With the time
  constraint, that felt like overkill.
- Huge token consumption - with a limited budget, it may be detrimental to development speed.
