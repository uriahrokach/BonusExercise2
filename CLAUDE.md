# Course-learning app

A Duolingo-style app: users upload course material, an AI pipeline turns each week into short interactive lessons, and friends learn together with leaderboards, duels and weekly challenges.

- Full spec: `docs/SPEC.md` (read the relevant section before starting a feature)
- UI mockups: `docs/mockups/*.dc.html` (see `docs/mockups/README.md`)

## Stack (fixed, do not substitute)

- **Backend:** Python 3.13, FastAPI, SQLAlchemy 2 (async) + Alembic, Pydantic v2
- **Package manager:** `uv` only. Never use pip, poetry or requirements.txt.
- **Lint/format:** `ruff format` and `ruff check`. **Types:** `ty check`.
- **Tests:** pytest, with a real Postgres via testcontainers (no SQLite stand-ins)
- **DB:** PostgreSQL 17 + pgvector. Files in S3-compatible storage (MinIO locally).
- **Jobs:** Postgres-backed queue (no Redis in v1)
- **Frontend:** React + Vite + TypeScript, TanStack Router + TanStack Query, Tailwind, KaTeX + MathLive for math
- **API client:** generated from FastAPI's OpenAPI with openapi-typescript, never hand-written
- **AI agent framework:** Pydantic AI, calling Claude. Keep all agent code behind the interfaces in `backend/src/app/agent/` (typed Pydantic inputs and outputs per pipeline step); only `claude.py` there may use the framework's agents.

## Commands

```bash
docker compose up -d                 # postgres+pgvector, minio
cd backend
uv sync
uv run alembic upgrade head
uv run fastapi dev src/app/main.py
uv run ruff format && uv run ruff check --fix && uv run ty check
uv run pytest

cd frontend
npm install
npm run dev
npm run gen:api                      # regenerate the TS client from OpenAPI
npm run typecheck && npm run build
```

## Rules

- Answers are graded on the server. Never send answer keys to the client before a submission.
- Published lessons are immutable. A fix creates a new lesson version.
- Every generated exercise stores `source_chunk_ids` pointing at the material it came from.
- Exercise types are plugins: a Pydantic schema + grader in `backend/src/app/exercises/<type>.py` and a React component in `frontend/src/exercises/<Type>.tsx`, registered by type name.
- Hebrew material must work: RTL-safe layouts, UTF-8 everywhere.
- Before finishing any task: ruff, ty and pytest pass, frontend typecheck and build pass, and the generated API client is up to date.

## Current milestone

Foundations, then the Learning loop (see Roadmap in `docs/SPEC.md`). Build in this order and stop for review after each:

1. Monorepo skeleton, docker-compose, CI, FastAPI app factory, health check, React shell with routing
2. Auth (Google OAuth + magic link), users table, `GET /me`
3. Courses, memberships, invites
4. Material upload (presigned URLs) and the extraction + chunking + embedding job
5. Phase planning: the AI divides new material into units and lessons, guided by the course's optional instructions (no owner review)
6. Lesson generation + validation for 5 exercise types: multiple choice, true/false + why, match pairs, fill the blank, order the steps
7. Lesson player, server grading, XP and streaks, course map

Then the Friends phase:

8. Friends (request, accept, remove, block), who sees your progress per course, weekly course leaderboard, activity feed
9. Weekly challenge
