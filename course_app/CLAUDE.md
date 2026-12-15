# Course-learning app

Part C of Bonus Exercise 2 (course 67315), the extension we chose: it lives in `course_app/` of the BonusExercise2 repository, next to Part A (`fibonacci/`, `bus_sort/`) and Part B (`memory_viz/`). The repository's top-level `README.md` describes all three parts; `course_app/README.md` is the full setup guide for this app. All paths below are relative to `course_app/`.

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
- **AI agent framework:** Pydantic AI, calling Claude. Keep all agent code behind the interfaces in `backend/src/app/agent/` (typed Pydantic inputs and outputs per pipeline step); only `claude.py` there may use the framework's agents. `claude_plan.py` is the model behind it when `CLAUDE_BILLING=plan` (runs through the Claude Code sign-in instead of an API key).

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

## Working rules

- **Secrets** live only in `backend/.env` (gitignored). Never print, commit or ask for them in chat; check `.env` is not staged before committing.
- **AI calls cost money.** Tests never call Claude (they use `tests/fake_agent.py`). Don't run the worker or anything else that calls Claude without the owner's yes.
- **Checking the app by hand:** use an isolated copy (its own database and bucket, other ports, test users), never the real `app` database or the owner's account. Never point a stand-in worker at the real database. Drop the copy afterwards.
- **Migrating the real database:** back it up first (`pg_dump`, kept in `~/flamingo-backups`), then `alembic upgrade head`.
- Stop only processes you started.
- Every AI-written exercise is checked before learners see it: it cites its source chunks, `domain/calculator.py` recomputes its arithmetic (whitelisted AST, no `eval`), and a second model call reviews it. Flawed exercises are rewritten once, then dropped. Token use is recorded per pipeline step (`domain/agent_runs.py`) so the owner sees what each phase cost. Keep these checks when changing the pipeline.

## Status

All milestones in the Roadmap are done and merged:

1. Monorepo skeleton, docker-compose, CI, FastAPI app factory, health check, React shell with routing
2. Auth (Google OAuth + magic link), users table, `GET /me`
3. Courses, memberships, invites
4. Material upload (presigned URLs) and the extraction + chunking + embedding job (BGE-M3, run locally)
5. Phase planning: the AI divides new material into units and lessons, guided by the course's optional instructions
6. Lesson generation + validation for 5 exercise types: multiple choice, true/false + why, match pairs, fill the blank, order the steps
7. Lesson player, server grading, XP and streaks, course map
8. Friends (request, accept, remove, block), per-course privacy, weekly course leaderboard, activity feed
9. Weekly challenge (multi-step problems with hints)

Added after the roadmap:

- **Review tab:** spaced review of finished lessons with five Leitner boxes per concept tag (`domain/mastery.py`, `domain/review.py`).
- **Phase access:** course owners open and lock phases (weeks); learners can start any open phase, and a finished lesson is due for review at once.

## Submission

- The project video (under 2 minutes, Hebrew) is at https://www.youtube.com/watch?v=HLCUctOVIHw and linked from the top-level README.
- The exercise asks for: a ZIP of the code and README on Moodle, a public YouTube video of up to 2 minutes, the video and Git links in the README, and the video link in the course's Google Form.
