# FindIn Starter Project

Starter monorepo for the FindIn project-management and developer-collaboration platform.

## Stack

- React + TypeScript + Vite
- Node.js + Express + TypeScript
- PostgreSQL + Prisma
- Zod for validation
- Docker Compose for local PostgreSQL

## Structure

```text
findin/
├── frontend/                 # React presentation layer
├── backend/                  # Express API and feature modules
│   ├── prisma/               # Database schema and migrations
│   └── src/
│       ├── config/           # Environment configuration
│       ├── lib/              # Shared infrastructure
│       ├── middleware/       # Request middleware
│       ├── modules/          # Feature modules
│       └── server.ts         # API composition root
├── packages/shared/          # Shared API contracts and types
├── docs/                     # Engineering dossier
│   ├── product-requirements/
│   ├── models-architecture/
│   ├── planning-risk/
│   ├── ai-provenance/
│   └── weekly-stand-ups/
├── docker-compose.yml
└── .env.example
```

## Engineering Dossier

| Location | Contents |
|---|---|
| [docs/product-requirements/](./docs/product-requirements/) | Vision, scope, stories, traceability |
| [docs/models-architecture/](./docs/models-architecture/) | Architecture, models, ADRs |
| [docs/planning-risk/](./docs/planning-risk/) | Planning, DoD, risks |
| [docs/ai-provenance/](./docs/ai-provenance/) | AI Engineering Log and provenance |
| [docs/weekly-stand-ups/](./docs/weekly-stand-ups/) | Weekly stand-up notes |

## Run locally

Requirements: Node.js 20+, npm 10+, and Docker.

```bash
npm install
cp .env.example .env
docker compose up -d postgres
npm run db:generate
npm run db:migrate
npm run dev
```

For Google/GitHub sign-in, configure the OAuth credentials and callback URLs described in `docs/AUTHENTICATION.md`.

### Demo data (local only)

```bash
npm run db:seed:demo
```

This **deletes all local data** and loads tech-focused students, companies, clubs, projects, jobs,
collaborations, requests and invitations. On the login page, click
**Continue as demo student** to sign in as `maya@findin.test` without OAuth keys. That button and the
`/api/auth/dev-login` endpoint only exist when `NODE_ENV=development`.

## Pages

| Path | What it does |
|---|---|
| `/` | Log in / sign up with Google or GitHub |
| `/welcome` | First-time profile setup (university, major) |
| `/explore` | Tabs for Projects, Jobs, Collaborations and People (source filters on projects) |
| `/posts/:id` | Card details; apply or request to join; owners review requests and invite people |
| `/posts/new` | Create a project, job or collaboration card |
| `/profile`, `/people/:id` | Profiles with "Works at …" / "Member of …" badges and experience |
| `/organizations/:id` | Company, school or club page with members and open cards |
| `/dashboard` | Requests to review, applications, invitations and my cards |

Accepting someone for a **job** that belongs to an organization adds that role to their profile
automatically (for example "Works at Bright Labs").

Frontend: `http://localhost:5173`  
API: `http://localhost:4000`  
Health check: `curl http://localhost:4000/api/health`

## Testing

```bash
npm run test:unit          # backend + frontend unit tests (no database)
npm run db:test:prepare    # create findin_test and apply migrations (needs Postgres)
npm run test:integration   # API tests against findin_test
npm test                   # unit then integration
```

Integration suites skip automatically if Postgres is not reachable.

## Branching

```bash
git checkout main
git pull origin main
git checkout -b feature/project-cards
```

Suggested branches include `feature/authentication`, `feature/project-cards`, `feature/project-filtering`,
`feature/developer-filtering`, `feature/invitations`, and `feature/frontend-layout`.

Keep commits focused, open pull requests into `main`, and never commit `.env`, passwords, or API keys.
