# FindIn

<p align="center">
  <img src="./frontend/public/findin-logo.webp" alt="FindIn logo" width="220">
</p>

<p align="center">
  A developer-discovery and team-formation platform for finding projects, opportunities, collaborators, and people with complementary skills.
</p>

FindIn helps students, developers, clubs, schools, and companies move from discovery to a structured introduction. Users can publish project, job, and collaboration cards; search by skill and commitment; request to join; invite other developers; and manage those decisions from one dashboard.

## Project status

FindIn is a working academic prototype developed by **SBDevs** for CSE 6550. The current release includes the end-to-end MVP workflow, local demo data, Google and GitHub OAuth support, and automated backend and frontend tests.

The prototype intentionally excludes real-time chat and source-code hosting. Full browser end-to-end, load, and production security testing remain future work.

## Core capabilities

- **Developer profiles** with education, skills, interests, links, and organization experience.
- **Project, job, and collaboration cards** with skills, field, timeline, weekly commitment, source type, location, and compensation metadata.
- **Multi-filter discovery** across free text, tags, field of study, hours, source type, timeline, and post kind.
- **People and organization discovery** with role and membership information.
- **Join and invitation workflows** supporting requests, invitations, acceptance, decline, cancellation, and post closure.
- **Dashboard tracking** for applications, incoming requests, invitations, sent invitations, and owned posts.
- **Privacy-aware profiles** that reveal off-platform contact details only to the profile owner or a user connected through an accepted request or invitation.
- **Google and GitHub OAuth** with signed, HTTP-only session cookies.
- **Development-only demo login** for local evaluation without OAuth credentials.

## Architecture

FindIn is a TypeScript monorepo implemented as a modular monolith. Shared contracts keep the React frontend and Express API aligned, while Prisma provides the data-access layer for PostgreSQL.

```mermaid
flowchart TB
    Browser["Browser"] --> UI["React + Vite frontend"]
    UI --> API["Express API"]
    API --> DB["Prisma + PostgreSQL"]
    API --> OAuth["Google / GitHub OAuth"]
```

| Layer | Technologies | Responsibility |
|---|---|---|
| Web client | React 18, React Router, Vite, TypeScript | Authentication screens, discovery, profiles, organizations, posts, and dashboard |
| API | Node.js, Express, TypeScript | HTTP routes, authorization, validation, workflow rules, and response shaping |
| Validation and contracts | Zod, `@findin/shared` | Runtime request validation and shared frontend/backend types |
| Data | PostgreSQL 16, Prisma | Relational persistence, migrations, and query access |
| Local infrastructure | Docker Compose | Reproducible local PostgreSQL service |
| Testing | Node test runner, Supertest, Vitest | Backend unit/integration and frontend unit tests |

### Repository layout

```text
FindIn/
├── frontend/                  # React application
│   └── src/
│       ├── api/               # API client and request adapters
│       ├── components/        # Shared UI and application shell
│       ├── features/auth/     # Session and authentication UI
│       ├── hooks/             # Reusable async/search hooks
│       ├── lib/               # Presentation helpers
│       └── pages/             # Route-level screens
├── backend/
│   ├── prisma/                # Schema, migrations, and demo seed
│   ├── scripts/               # Test-database preparation
│   └── src/
│       ├── config/            # Environment validation
│       ├── lib/               # Sessions, Prisma, mappers, and errors
│       ├── middleware/        # Authentication and error handling
│       ├── modules/           # Feature-oriented route modules
│       └── test/              # Integration-test helpers
├── packages/shared/           # Shared API contracts and domain constants
├── docs/                      # Engineering dossier indexes
├── docker-compose.yml
└── .env.example
```

## Prerequisites

- Node.js 20 or newer
- npm 10 or newer
- Docker Desktop, Docker Engine, or another PostgreSQL 16 installation

## Quick start

From the repository root:

```bash
npm ci
cp .env.example .env
docker compose up -d postgres
npm run db:generate
npm run db:migrate
npm run db:seed:demo
npm run dev
```

Open the application at [http://localhost:5173](http://localhost:5173). The API runs at [http://localhost:4000](http://localhost:4000).

Verify the API separately with:

```bash
curl http://localhost:4000/api/health
```

The expected response has `status: "ok"`.

### Demo login

After running `npm run db:seed:demo`, choose **Continue as demo student** on the login screen. The seeded account is `maya@findin.test`.

The demo-login endpoint is available only when `NODE_ENV=development`; it is disabled in test and production environments.

> `npm run db:seed:demo` clears existing local application data before loading the demo dataset. Do not run it against a database that contains data you need to keep.

## Environment configuration

Copy `.env.example` to `.env` and update values as needed. Never commit `.env` or real credentials.

| Variable | Required | Default / purpose |
|---|---:|---|
| `NODE_ENV` | No | `development`; accepts `development`, `test`, or `production` |
| `PORT` | No | API port; defaults to `4000` |
| `FRONTEND_URL` | No | Allowed browser origin; defaults to `http://localhost:5173` |
| `BACKEND_URL` | No | Public API origin used to build OAuth callback URLs |
| `DATABASE_URL` | For database operations | PostgreSQL connection string for the application database |
| `SESSION_SECRET` | Production only | Signs session cookies; use at least 32 random characters |
| `GOOGLE_CLIENT_ID` | For Google login | Google OAuth web-client identifier |
| `GOOGLE_CLIENT_SECRET` | For Google login | Google OAuth client secret |
| `GITHUB_CLIENT_ID` | For GitHub login | GitHub OAuth application identifier |
| `GITHUB_CLIENT_SECRET` | For GitHub login | GitHub OAuth client secret |
| `VITE_API_BASE_URL` | No | API origin used by the browser; defaults to `http://localhost:4000` |

Generate a production session secret with:

```bash
openssl rand -base64 48
```

### OAuth setup

OAuth is optional for local development because the demo login is available. To enable provider sign-in, configure these exact local URLs in the provider console:

| Provider setting | Local value |
|---|---|
| Authorized JavaScript origin | `http://localhost:5173` |
| Google redirect URI | `http://localhost:4000/api/auth/google/callback` |
| GitHub callback URL | `http://localhost:4000/api/auth/github/callback` |

Then add the matching client ID and secret to `.env` and restart the development server.

## Available scripts

| Command | Purpose |
|---|---|
| `npm run dev` | Run frontend and backend development servers together |
| `npm run build` | Type-check and build both workspaces |
| `npm run db:generate` | Generate the Prisma client |
| `npm run db:migrate` | Apply/create the local Prisma migration named `init` |
| `npm run db:studio` | Open Prisma Studio |
| `npm run db:seed:demo` | Reset local application data and load the demo dataset |
| `npm run db:test:prepare` | Create `findin_test` if needed and deploy migrations |
| `npm run test:unit` | Run database-free backend and frontend tests |
| `npm run test:integration` | Run backend API integration tests serially against `findin_test` |
| `npm test` | Run backend unit/integration tests, then frontend tests |
| `npm run format` | Format the repository with Prettier |

## Testing and quality evidence

The current source contains **44 automated test cases**:

| Suite | Test cases | Focus |
|---|---:|---|
| Backend unit | 25 | Signed sessions, OAuth state, request schemas, invitation policy, and search normalization/boundaries |
| Backend API integration | 14 | Authentication, post authorization, search, invitations, membership transitions, and cancellation rules |
| Frontend unit | 5 | Search-query serialization and UI label/formatting helpers |

Run the database-free suites:

```bash
npm run test:unit
```

Run the complete test workflow with PostgreSQL:

```bash
docker compose up -d postgres
npm run db:test:prepare
npm test
```

Integration tests execute serially to avoid shared-database collisions. They target the dedicated `findin_test` database and skip with a warning when PostgreSQL is unavailable.

These tests provide evidence for the tested contracts and workflow rules; they do not prove production readiness. Browser end-to-end, load/performance, accessibility, and production security testing are not yet complete.

## Main application routes

| Path | Purpose |
|---|---|
| `/` | Google, GitHub, or development demo login |
| `/welcome` | First-time profile setup |
| `/explore` | Search projects, jobs, collaborations, and people |
| `/posts/new` | Create a project, job, or collaboration card |
| `/posts/:postId` | View a card, request to join, invite people, and review workflow state |
| `/profile` and `/people/:userId` | View profiles, skills, memberships, and FindIn teams |
| `/organizations/new` | Create an organization |
| `/organizations/:organizationId` | View organization members and open cards |
| `/dashboard` | Track requests, applications, invitations, and owned cards |

## Troubleshooting

### Prisma reports database access error `P1010`

Confirm that `.env` matches the Docker Compose credentials:

```dotenv
DATABASE_URL=postgresql://findin:findin@localhost:5432/findin?schema=public
```

If an old local Docker volume was initialized with different credentials and its data can be discarded, recreate it:

```bash
docker compose down -v
docker compose up -d postgres
npm run db:migrate
```

> `docker compose down -v` permanently deletes the local FindIn database volume.

### OAuth returns “Authentication could not be completed”

Check that the callback URL in the provider console exactly matches the URL above, the client ID and secret belong to the same OAuth application, and the server was restarted after `.env` changed.

## Engineering dossier

| Area | Repository location |
|---|---|
| Product requirements | [`docs/product-requirements/`](./docs/product-requirements/) |
| Models, architecture, and ADRs | [`docs/models-architecture/`](./docs/models-architecture/) |
| Planning and risk | [`docs/planning-risk/`](./docs/planning-risk/) |
| AI assistance and provenance | [`docs/ai-provenance/`](./docs/ai-provenance/) |
| Weekly stand-ups | [`docs/weekly-stand-ups/`](./docs/weekly-stand-ups/) |

## Team

| Member | Primary responsibility |
|---|---|
| Michael Espino | Project management, scope, risk, milestone readiness, and integration testing |
| Nilufar Kurbonova | Progress tracking, requirements/project-plan maintenance, and integration testing |
| Haggai Mudenyo | Backend API architecture, services, and technical documentation |
| Matthew Bugarin | React/TypeScript frontend and API integration |
| Jo Hinostro | PostgreSQL/Prisma modeling, query optimization, and defect resolution |

## Contributing

1. Create a focused branch from the latest `main`.
2. Keep shared contracts, Zod validation, and Prisma changes synchronized across layers.
3. Add or update tests for changed behavior and boundary conditions.
4. Run the relevant test and build commands locally.
5. Open a pull request for peer review; do not merge credentials or `.env` files.

Example:

```bash
git checkout main
git pull origin main
git checkout -b feature/short-description
```

SBDevs retains responsibility for all requirements, design decisions, code, tests, and documentation, including work produced with AI assistance.
