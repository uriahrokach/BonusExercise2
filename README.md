# Course-learning app

Turns university course material into short interactive lessons. See [docs/SPEC.md](docs/SPEC.md).

## Run locally

Needs Docker, [uv](https://docs.astral.sh/uv/) and Node 20.19+.

```bash
docker compose up -d
```

Backend, at http://localhost:8000/docs:

```bash
cd backend
uv sync
uv run alembic upgrade head
uv run fastapi dev src/app/main.py
```

Worker, which reads uploaded files, indexes them for search and writes lessons. It also creates the storage bucket, so start it before uploading. The first start downloads the BGE-M3 model (about 2.3 GB):

```bash
cd backend
uv run python -m app.workers.main
```

Writing lessons uses Claude. Choose what pays for it with `CLAUDE_BILLING` in `backend/.env`, then restart the worker:

- `api` (the default) costs money per use. Put a key from the [Claude Console](https://platform.claude.com/settings/keys) in `ANTHROPIC_API_KEY`.
- `plan` uses the Claude plan that [Claude Code](https://code.claude.com/docs) on this computer is signed in to, and counts towards its usage limits. It is only for running the app yourself: an app that serves other people must use an API key.

Everything else works without either.

Signing in needs a Google OAuth client. Copy `backend/.env.example` to `backend/.env` and fill it in.
The client must allow this redirect URI:
`http://localhost:5173/api/v1/auth/oauth/google/callback`

Frontend, at http://localhost:5173:

```bash
cd frontend
npm install
npm run dev
```

If port 8000 is taken, add `--port 8001` to the `fastapi dev` command and start the frontend with
`API_URL=http://localhost:8001 npm run dev`.
