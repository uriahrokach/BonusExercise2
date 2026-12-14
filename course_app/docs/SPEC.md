# Course-learning app: product and architecture spec

Dec 11, 2026 · @Uriah Rokach

## Vision and scope

An app where you upload a university course's material and an AI agent turns each week into short, practical, Duolingo-style lessons. You learn with friends, compete in weekly challenges, and the course grows phase by phase as new material arrives.

**First users:** you and a small group of friends taking the same courses (e.g. HUJI CS and physics). **Design target:** stay cheap and simple at 10–100 users, without blocking growth to thousands.

Principles:

- **Practice over reading.** Every lesson is 3–7 minutes and at least 70% doing: answering, deriving, ordering steps, writing code.
- **Grounded in the material.** Every exercise cites the slide, page or section it came from. No invented content.
- **Additive courses.** New material adds a phase, or replaces one when the owner asks for it; it never silently rewrites lessons people already finished.
- **Social by default, private by choice.** Friends see progress unless you turn it off, per course.
- **Human in the loop.** The course owner can give the AI instructions for the whole course, and anyone can flag a bad exercise.

Out of scope for v1: native mobile apps (the web app is mobile-first and installable as a PWA), paid plans, public course marketplace, live video.

## Core concepts

A course is a tree: course → phase → unit → lesson → exercise. Material is attached at the phase level and every generated item points back to it.

| Concept | What it is | Example |
| --- | --- | --- |
| Course | One subject you study, owned by one user, joined by members | Linear Algebra 1, 2026 semester A |
| Material | An uploaded source file, chunked and indexed | Week 3 slides (PDF), tirgul sheet, lecture recording transcript |
| Phase | A batch of units built from one upload round; versioned | Phase 2: weeks 4–6 |
| Unit | One topic, usually one course week | Week 4: eigenvalues |
| Lesson | A 3–7 minute session of 5–7 exercises with one learning goal | Compute eigenvalues of a 2×2 matrix |
| Exercise | One interactive item of a given type, with answer, explanation and source citation | Order the steps of finding the characteristic polynomial |
| Concept tag | A skill the exercise trains; drives review and weak-spot tracking | `eigenvalue.characteristic-poly` |
| Challenge | A weekly set of harder, multi-step problems across recent units | Week 4 challenge: 5 problems, 30 minutes |
| Membership | A user's link to a course with a role | owner, editor, learner |

## Course ingestion and phases

Each upload round creates a new phase, which is published when its lessons are ready; published phases are immutable versions. Every course has the same structure (one unit per week, divided into 3 to 5 short lessons about its main ideas), so the owner doesn't review an outline.

A published phase starts locked: the owner opens it to learners on the Course tab, and can lock it again. A phase that replaces another keeps its open or locked state. Learners can start any open phase, so a missed week doesn't block the next one, but within a phase the lessons go in order. Owners and editors can play every phase.

**Supported inputs (v1):** PDF (slides, lecture notes, exercise sheets, past exams), DOCX, PPTX, Markdown, images of handwritten notes (OCR / vision model), and pasted text. **Later:** YouTube or Panopto recordings via transcript, Moodle export.

Flow for one update:

1. Owner uploads files and tags them: week number, type (lecture, tirgul, homework, exam). The course can have optional instructions for the AI ("exam focuses on proofs"), which apply to every phase.
2. Files go to object storage; a background job extracts text, formulas (LaTeX), code blocks and figures, then chunks and embeds them.
3. The agent diffs the new material against existing phases: what is new, what extends an existing unit, what corrects earlier material.
4. The agent plans the phase: units, lessons per unit, learning goals, concept tags.
5. Lessons are generated, validated and published as Phase N.

Versioning rules:

- The owner can replace a phase and choose which files the new version uses. The old version stays until the new one is ready, then it is archived: learners keep their XP and start the new lessons from the beginning. The owner can also discard a phase at any time.
- The owner can tell the AI what to change in a published phase, in their own words. The AI plans a new version that keeps the lessons the feedback doesn't concern, rewrites the ones it does (seeing the current version), and tells the owner what it changed. Learners who finished a lesson have also finished its new versions.
- A published lesson never changes in place. A fix creates lesson version 2; learners who finished v1 keep their progress, and changed exercises go into their review queue.
- Corrections from new material (e.g. the lecturer fixed a slide) are shown to the owner as proposed patches to earlier phases.
- Members can flag any exercise (wrong answer, unclear, off-topic). Flags go to the owner and to an auto-fix attempt.
- Typed answers are compared without spacing, punctuation, vowel marks or the Hebrew "ה" at the start of a word, and one wrong letter is forgiven in word answers of five letters or more (the right spelling is shown). A learner can say a rejected typed answer was right: it counts as right (not first-time XP) and is listed for the owner, who can ask the AI to fix the exercise.
- Every phase records the model, prompt version and material hashes used, so a run can be reproduced or regenerated.

Courses can be **forked**: a friend taking the same course next year copies the published phases and continues with their own uploads.

## Lessons and exercise types

A lesson is 5–7 exercises, 3–7 minutes, with one learning goal. Each exercise takes real thought, so a lesson has fewer than a language app would, and a unit has 3–5 lessons. It opens with a 20-second "concept card", then moves from recognition to production to application.

Lesson structure:

1. Concept card: one idea, one formula or diagram, a source link.
2. Recognition (2–4 exercises): multiple choice, true/false, match pairs.
3. Production (3–6 exercises): fill the blank, type the answer, order the steps.
4. Application (2–4 exercises): a short worked problem or code task.
5. Recap: mistakes replayed once, XP awarded, concept tags updated.

Wrong answers show a short explanation plus the source snippet, and the exercise comes back at the end of the lesson.

| Type | Interaction | Checking | Good for |
| --- | --- | --- | --- |
| Multiple choice | Tap one or more options | Exact | Definitions, theorem conditions |
| True / false + why | Pick, then choose the reason | Exact | Common misconceptions |
| Match pairs | Connect left to right | Exact | Terms to definitions, formulas to names |
| Fill the blank | Type a word, number or formula | Normalized match; numeric tolerance; LaTeX via SymPy equivalence | Formulas, values |
| Order the steps | Drag steps into order | Exact order or accepted orders | Proofs, algorithms, derivations |
| Spot the error | Tap the wrong line in a solution | Exact | Proofs, code, calculations |
| Short answer | Free text, 1–3 sentences | LLM grader with a rubric | Explanations, intuition |
| Numeric problem | Final answer with units | Tolerance + unit check | Physics problems |
| Code task | Write or fix a function in an in-browser editor | Run tests in a sandbox (Pyodide in browser) | CS courses |
| Proof builder | Assemble a proof from given blocks, some distractors | Accepted proof graphs | Math courses |
| Flashcard recall | Self-graded recall | Self-report | Review sessions |

Accessibility and input: RTL support for Hebrew material from day one, a math keyboard for formula input (MathLive), and KaTeX rendering everywhere.

## Social: friends, visibility, playing together

Friends are mutual (request + accept); courses are shared by invite link or to friends directly. What others see is controlled per user and per course.

Visibility levels, set per course (v1 has no global default; a new member starts at "Course members", since courses are for studying together):

| Level | Who sees your activity | What they see |
| --- | --- | --- |
| Private | Nobody | Nothing; you are hidden from course leaderboards |
| Friends | Accepted friends | Streak, XP, current unit, challenge scores |
| Course members | Everyone in that course | Same as friends, inside that course only |
| Public profile (later) | Anyone with the link | Profile, finished courses, badges |

Ways to play together:

- **Course groups.** Everyone in a course shares a leaderboard, an activity feed ("Noa finished Week 4") and the weekly challenge.
- **Duels.** Challenge a friend to the same 5 exercises; fastest correct total wins. Async by default, live if both are online (WebSocket).
- **Study rooms.** A live session where 2–6 people answer the same exercise together, see each other's answers after locking in, and discuss. Good for the night before an exam.
- **Nudges and reactions.** Poke a friend whose streak is at risk; react to a feed item.
- **Friend quests.** A shared weekly goal, e.g. "together, earn 1,500 XP".

Safety basics from day one: block and remove friend, leave course, owner can remove members, rate limits on invites and nudges.

## Weekly challenges

Every Sunday at 08:00 (course time zone) each course gets one challenge: 4–6 harder, multi-step problems covering the last 1–2 units, open until Saturday 23:59.

- **Problem style:** exam-like. Multi-part derivations, a proof with a gap to fill, a physics problem with several steps, a coding task with hidden tests. Past exams in the material are used as style references.
- **Format:** one attempt, timed (30 minutes; owner-set length is not built yet), partial credit per step: 10 points a step, 5 with its hint, as a score out of 100. A step opens only after the one before it is answered, so a step may state an earlier result.
- **Scoring:** correctness by step, then time as a tiebreaker. Results go to the course leaderboard and the friends feed.
- **After it closes:** full worked solutions unlock, with the share of people who got each step right.
- **Generation:** queued when a member first opens the Challenge tab in a week, so courses nobody visits cost nothing, and covers the last two units. No owner review, as with lessons. The lesson model writes it, a second call solves and reviews every step, problems with flaws are rewritten once, and code checks sources and calculations; problems still flawed are left out. A course owner can retry a challenge that failed.
- **Rewards:** double XP (2 XP per point), counted in the weekly leaderboard and the feed. A weekly badge for the top 3 and a streak freeze for finishing are not built yet.

## Gamification

The loop is: short daily lesson → XP and streak → friends see it → weekly challenge raises the stakes.

- **XP:** per exercise, bonus for perfect lessons and for clearing review items.
- **Streak:** at least one lesson or review per day; one streak freeze earned per week. The day boundary follows the user's time zone.
- **Hearts (optional, per course):** limit mistakes per lesson. Off by default, since university material is harder than language drills.
- **Leagues:** weekly XP leagues among friends and course members; promotion and demotion only once there are enough users (later).
- **Spaced review:** each concept tag sits in one of five Leitner boxes, waiting 1, 3, 7, 14 or 30 days. Finishing a lesson puts its tags in box 2, or box 1 after a mistake, and makes it due at once, since reviews cost no AI calls. A review answered right the first time moves a lesson's tags up a box; any mistake sends them back to box 1. The Review tab shows each finished lesson as Needs work (box 1), Learning (2–3) or Strong (4–5), by its weakest tag. A review takes up to 3 exercises from each due lesson, most overdue first and those missed before first, at most 8 in all. It plays in the lesson player and earns 5 XP per exercise right the first time, plus 10 for finishing. When nothing is due, learners can practise their weakest lessons: practice earns no XP, and only a mistake moves a lesson (back to box 1), so practising early can't skip a wait.
- **Exam mode:** set an exam date; the app ramps up review of all phases and surfaces past-exam-style problems in the final two weeks.

## System architecture

```mermaid
flowchart TD
  C["Web client (React + Vite, PWA)<br/>course map, lessons, friends, challenges"] -->|REST, WebSocket, SSE| A["FastAPI server<br/>auth, grading, social, phases"]
  A --> PG[("Postgres 17 + pgvector<br/>data, JSONB exercises, chunks + embeddings, job queue")]
  A --> S3[("Object storage<br/>S3 / R2 / MinIO")]
  A -->|enqueue jobs| W["Background workers<br/>extract, embed, agent, validate, publish, weekly challenge"]
  W --> PG
  W --> S3
  W -->|prompts| M["Model APIs<br/>strong: outlines, challenges · fast: exercises, grading · embeddings"]
```

The API only enqueues ingestion and generation jobs; workers do the slow AI work and stream progress back over SSE. Files are uploaded straight from the browser to storage with presigned URLs, so the API never handles large bodies.

## AI agent pipeline

The pipeline is a fixed graph of steps, not a free-roaming agent: each step has typed inputs and outputs (Pydantic models), so it can be retried, cached and swapped between frameworks.

```mermaid
flowchart LR
  E[1. Extract] --> CE[2. Chunk and embed] --> D[3. Diff vs. course] --> O[4. Plan lessons]
  O --> G[5. Generate lessons]
  G --> V[6. Validate]
  V -->|fails, max 2 retries| G
  V -->|passes| P[7. Publish phase]
  V -->|still failing| F[Flag to owner]
```

An exercise that still fails after two regenerations goes to the owner as a flagged item instead of being published.

What each step does:

- **Extract:** PDF and slide text with layout, formulas to LaTeX, code blocks kept verbatim, images captioned by a vision model, handwritten notes by OCR.
- **Chunk and embed:** split by heading, slide or page (300–800 tokens), store with page numbers so every exercise can cite its source.
- **Diff vs. course:** retrieve similar chunks from earlier phases; classify each new topic as new, extends an existing unit, or corrects one.
- **Plan lessons:** one structured call per upload round returning units, lessons, goals and concept tags; guided by the course's instructions.
- **Generate lessons:** per lesson, retrieve its chunks, then generate the concept card and exercises against the exercise-type schemas. Uses past exams as style examples.
- **Validate:** schema check; deterministic answer checks (SymPy for math, numeric recompute, unit tests for code); a grounding check that the answer is supported by the cited chunk; a critic model scoring clarity and difficulty; duplicate detection by embedding.
- **Publish:** write the phase as an immutable version, record model, prompt version and cost in agent\_runs, notify course members.

The same building blocks power the weekly challenge (outline → generate → validate with a stronger model) and the short-answer grader at lesson time.

## Database and data model

**Recommendation: PostgreSQL 17 with the pgvector extension**, accessed through SQLAlchemy 2 (async) with Alembic migrations. One database covers everything this app needs at the start:

- **Relational core:** users, friendships, courses, memberships and progress are classic relational data with joins and constraints.
- **JSONB for exercises:** each exercise type has a different payload; JSONB stores it with a Pydantic model per type validating it in FastAPI.
- **pgvector for retrieval:** material chunks and their embeddings live next to the data, so the agent's search is one SQL query filtered by course and phase. No separate vector database to run.
- **Jobs in Postgres too:** a Postgres-backed queue (Procrastinate, or the agent framework's own runner) for ingestion and generation, so v1 needs no Redis.
- **Growth path:** add Redis (Valkey) later for leaderboards, live duels pub/sub and rate limits; add read replicas or move embeddings out only if volume demands it.

Files go to S3-compatible object storage: MinIO locally, Cloudflare R2 or S3 in production. Managed Postgres options with pgvector: Supabase, Neon or a small VPS with Docker.

Main tables:

| Table | Key columns | Notes |
| --- | --- | --- |
| users | id, email, display\_name, avatar\_url, timezone, locale | Auth via OAuth (Google) + magic link |
| friendships | user\_a, user\_b, status, created\_at | Mutual; status = pending, accepted, blocked |
| privacy\_settings | user\_id, course\_id (nullable), visibility | Course row overrides the global row |
| courses | id, owner\_id, title, language, instructions, forked\_from, settings (jsonb) | settings: hearts on/off, challenge length |
| memberships | course\_id, user\_id, role, joined\_at | owner, editor, learner |
| materials | id, course\_id, phase\_id, storage\_key, kind, week, sha256, status | status tracks extraction |
| chunks | id, material\_id, text, page, embedding vector(1024), tsv | Hybrid search: vector + full text |
| phases | id, course\_id, number, status, version, generation\_meta (jsonb) | drafting, building, published, failed |
| units | id, phase\_id, position, title, summary |  |
| lessons | id, unit\_id, version, position, goal, status | Immutable once published |
| exercises | id, lesson\_id, type, payload (jsonb), answer (jsonb), explanation, source\_chunk\_ids, concept\_tags | Answers never sent to client before submit |
| attempts | id, user\_id, exercise\_id, lesson\_run\_id, correct, response (jsonb), ms\_taken | Append-only event table |
| lesson\_runs | id, user\_id, lesson\_id, started\_at, finished\_at, xp |  |
| mastery | user\_id, course\_id, concept\_tag, box, due\_at | Spaced repetition state |
| challenges | id, course\_id, week\_start, closes\_at, problems (jsonb), status |  |
| challenge\_entries | challenge\_id, user\_id, score, step\_scores (jsonb), finished\_at |  |
| duels | id, course\_id, challenger\_id, opponent\_id, exercise\_ids, status, result |  |
| flags | id, exercise\_id, user\_id, reason, status |  |
| agent\_runs | id, course\_id, phase\_id, kind, status, model, prompt\_version, cost\_usd, trace (jsonb) | Observability and cost tracking |

## API surface

REST under `/api/v1`, JSON, OpenAPI generated by FastAPI and turned into a typed TypeScript client for the frontend. Live features (duels, study rooms, generation progress) use one WebSocket at `/ws`; generation progress can also use Server-Sent Events.

| Area | Endpoints |
| --- | --- |
| Auth | `POST /auth/magic-link`, `GET /auth/oauth/google/callback`, `POST /auth/logout`, `GET /me` |
| Courses | `GET/POST /courses`, `GET/PATCH /courses/{id}`, `POST /courses/{id}/fork`, `POST /courses/{id}/invites`, `POST /invites/{token}/accept` |
| Materials | `POST /courses/{id}/materials` (presigned upload URL), `POST /materials/{id}/complete`, `GET /courses/{id}/materials` |
| Phases | `POST /courses/{id}/phases` (build lessons from chosen materials, optionally replacing a phase), `POST /phases/{id}/retry`, `DELETE /phases/{id}`, `GET /phases/{id}/events` (SSE progress) |
| Learning path | `GET /courses/{id}/path` (units, lessons, lock and progress state), `GET /courses/{id}/review`, `POST /courses/{id}/review/runs` |
| Lesson runs | `POST /lessons/{id}/runs`, `POST /runs/{id}/answers` (graded server-side), `POST /runs/{id}/finish` |
| Challenges | `GET /courses/{id}/challenges/current`, `POST /challenges/{id}/start`, `POST /challenges/{id}/answers`, `GET /challenges/{id}/leaderboard` |
| Social | `GET/POST /friends`, `POST /friends/{id}/accept`, `DELETE /friends/{id}`, `GET /feed`, `POST /nudges`, `POST /duels`, `PUT /me/privacy` |
| Moderation | `POST /exercises/{id}/flags`, `GET /courses/{id}/flags` |

Answers are always graded on the server: the client receives exercise payloads without answer keys, which also keeps leaderboards honest.

## Repo layout and tooling

One monorepo, two apps, a shared generated client.

```
course-app/
├── backend/
│   ├── pyproject.toml          # uv project; ruff + ty config here
│   ├── uv.lock
│   ├── alembic/
│   └── src/app/
│       ├── main.py             # FastAPI app factory
│       ├── api/                # routers per area
│       ├── domain/             # models, services, grading
│       ├── exercises/          # one module per exercise type (schema + grader)
│       ├── agent/              # ingestion + generation pipeline (framework TBD)
│       ├── workers/            # background job entrypoints
│       └── db/                 # SQLAlchemy models, session
├── frontend/
│   ├── package.json            # React 19 + Vite + TypeScript
│   └── src/
│       ├── api/                # generated client (openapi-typescript)
│       ├── features/           # course, lesson, social, challenge
│       └── exercises/          # one React component per exercise type
├── docker-compose.yml          # postgres+pgvector, minio
└── .github/workflows/ci.yml
```

- **Backend:** Python 3.13, `uv` for dependencies and running (`uv run fastapi dev`), `ruff format` + `ruff check`, `ty check` for types, `pytest` with a throwaway Postgres (testcontainers).
- **Frontend:** React + Vite + TypeScript, TanStack Router and TanStack Query, Tailwind, KaTeX and MathLive for math, Monaco or CodeMirror for code tasks, Pyodide for running Python exercises in the browser, Framer Motion for the Duolingo-like feedback.
- **Exercise types are plugins:** a Pydantic schema + grader on the backend and a React component on the frontend, registered by type name. Adding a type touches two folders.
- **CI:** ruff, ty, pytest, frontend typecheck and build on every PR; regenerate the API client and fail if it changed without being committed.

## Roadmap

| Phase | Est. weeks (part-time) | Scope | Gate to next phase |
| --- | --- | --- | --- |
| Foundations | 1–2 | Repo, CI, auth, DB, uploads, deploy pipeline | — |
| Learning loop | 3–6 | Extraction + agent, 5 exercise types, lesson player, XP and streaks | You study one real course week in it |
| Friends | 7–9 | Friends, privacy, course invites, feed, leaderboard, weekly challenge | 5 friends use it every week |
| Depth | 10–13 | Spaced review, flags + auto-fix, code and proof exercises, duels, exam mode, forks | — |
| Growth | Later | Study rooms, leagues, push alerts, recordings, public profiles | — |

The first gate is personal: the app must teach you one real course week better than reading the slides would. Social features start only after that, and only if friends keep coming back does the Depth phase begin.

## Open questions

- [ ] Which agent framework to build the pipeline on (you will name it); the pipeline section is written to fit any.
- [ ] Which LLM provider and models: one strong model for outlines and challenges, a cheaper one for bulk exercise generation and grading?
- [ ] Copyright of course material: keep courses private to invited members by default, and never make uploaded files public.
- [ ] Hebrew support: is most material in Hebrew, English or mixed? This affects embedding model choice and RTL layout priority.
- [ ] Lecture recordings: worth adding transcription (Whisper) in v1, or later?
- [ ] Hosting: a single VPS with Docker Compose, or managed services (Supabase or Neon, Fly.io or Railway, R2)?
- [ ] Cost cap per course per phase, and who pays for generation once friends start creating their own courses.
