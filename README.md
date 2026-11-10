# RJIT Sentinel — Smart Complaint Box

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![Vanilla JS](https://img.shields.io/badge/JavaScript-vanilla-F7DF1E?logo=javascript&logoColor=black)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)

> **My first hackathon project — built in my first year of college.**
> This was my first end-to-end build: a Flask API, a SQLite database, and a
> dependency-free frontend, shipped from idea to working demo during a hackathon.

An anonymous-first campus complaint system with live tracking, department ownership, SLA deadlines, a full audit trail, analytics, and a responsive admin console.

Built for the RJIT campus community, but the categories, departments, and SLAs are easy to adapt to any institution.

## Project story

I built RJIT Sentinel as my first hackathon project in my first year. The idea
came from a simple frustration: complaint boxes collect reports, but students
rarely hear what happened next. This project tries to close that loop with a
tracking ID, a responsible department, a deadline, and a visible history for
every complaint.

It is also the project where I learned to:

- design a REST API and a relational schema from scratch;
- handle anonymous submissions and privacy-safe IP hashing;
- build a responsive, accessible UI without a frontend framework;
- write tests for validation, rate limiting, and status transitions;
- think about the whole product — not just the happy path.

> **Live demo:** run the Flask app locally and open `http://127.0.0.1:5000`.
> The local demo admin token is **`admin@123`** (override it with `ADMIN_TOKEN`).

![Student landing page](docs/student-hero.png)

## Why this is more than a form

A complaint box is only useful if students trust it and staff can act on it. RJIT Sentinel closes that loop:

- **Anonymous by default** — names are optional, and public tracking never exposes them.
- **Tracking IDs for everyone** — no student account required.
- **Department routing** — each category has an owner and an SLA target.
- **Full audit trail** — every status change records who changed it, when, and why.
- **Overdue visibility** — pending cases are flagged when they pass their SLA.
- **Feedback loop** — students rate the resolution and leave comments.
- **Operational analytics** — volume trends, status split, category backlog, SLA compliance, and CSAT.
- **Demo-ready data** — a seeding script creates a realistic dataset in one command.

## Screenshots

### Student experience

| File a complaint | Track a complaint |
| --- | --- |
| ![Complaint form](docs/student-form-light.png) | ![Tracking timeline](docs/student-tracking.png) |

### Admin console

![Admin overview](docs/admin-overview.png)

| Complaints triage | Feedback |
| --- | --- |
| ![Complaints table](docs/admin-complaints.png) | ![Feedback page](docs/admin-feedback.png) |

| Complaint drawer | Light theme |
| --- | --- |
| ![Complaint detail drawer](docs/admin-drawer.png) | ![Light admin overview](docs/admin-overview-light.png) |

## Tech stack

| Layer | Choice |
| --- | --- |
| Backend | Python 3.10+, Flask 3.1, flask-cors |
| Storage | SQLite (WAL mode, automatic legacy migration) |
| Frontend | Semantic HTML, modern CSS, vanilla JavaScript — no build step |
| Auth | Bearer token / `X-Admin-Token` with constant-time comparison |
| Tests | pytest + Flask test client |

The frontend is intentionally dependency-free: it can be served by Flask, opened from any static host, or dropped into a CMS.

## Quick start

```bash
# 1. Go to the backend
cd backend

# 2. Create and activate a virtual environment
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
# source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. (Optional) configure your environment
copy .env.example .env        # Windows
# cp .env.example .env        # macOS / Linux

# 5. Run
python app.py
```

Open:

- Student site — <http://127.0.0.1:5000/>
- Admin console — <http://127.0.0.1:5000/admin>
- API index — <http://127.0.0.1:5000/api/v1>

The backend serves the sibling `frontend/` folder automatically. If you host the frontend separately, set `SERVE_FRONTEND=false` and update `ALLOWED_ORIGINS`.

### Static frontend development

If you prefer VS Code Live Server, start Flask on port `5000` and open `frontend/index.html` on port `5500` or `5501`. `frontend/shared.js` detects those ports and sends API requests to `http://127.0.0.1:5000` automatically, so form submissions still work.

### Admin login

Use the token from `ADMIN_TOKEN`:

```text
admin@123
```

Change it before deploying. The login screen also includes a **Fill demo token** shortcut for local demos.

## Demo data

The default database starts empty. To explore the dashboard with realistic data:

```bash
cd backend
python scripts/seed_demo.py --database demo.db --reset

# Windows PowerShell
$env:DATABASE_PATH="demo.db"; python app.py

# macOS / Linux
DATABASE_PATH=demo.db python app.py
```

The script creates 24 complaints across categories and statuses, 7 feedback entries, realistic timestamps, and an audit trail for every case. It refuses to overwrite a non-empty database unless `--reset` is passed.

## API

All new endpoints live under `/api/v1`. Responses use a consistent envelope:

```json
{
  "success": true,
  "data": {},
  "meta": {}
}
```

Errors include a stable code and a human-readable message:

```json
{
  "success": false,
  "error": {
    "code": "validation_error",
    "message": "Choose a valid complaint category.",
    "details": { "field": "category" }
  }
}
```

### Public endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/health` | Health check |
| `GET` | `/api/v1/categories` | Categories, priorities, statuses |
| `GET` | `/api/v1/stats` | Public metrics and 7-day trend |
| `POST` | `/api/v1/complaints` | Submit a complaint |
| `GET` | `/api/v1/complaints/<tracking_id>` | Track a complaint |
| `POST` | `/api/v1/feedback` | Submit feedback (optionally linked) |

### Admin endpoints

Send `Authorization: Bearer <ADMIN_TOKEN>` or `X-Admin-Token: <ADMIN_TOKEN>`.

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/admin/session` | Verify a token |
| `GET` | `/api/v1/admin/session` | Check an existing session |
| `GET` | `/api/v1/admin/complaints` | Filter, search, sort, paginate |
| `GET` | `/api/v1/admin/complaints/<tracking_id>` | Full detail and history |
| `PATCH` | `/api/v1/admin/complaints/<tracking_id>` | Change status with a note |
| `GET` | `/api/v1/admin/stats` | Dashboard analytics |
| `GET` | `/api/v1/admin/feedback` | Feedback list with pagination |
| `GET` | `/api/v1/admin/export.csv` | Filtered CSV export |

Complaint filters: `status` (`open`, `all`, or a status), `category`, `priority`, `q`, `sort` (`newest`, `oldest`, `updated`, `priority`, `status`), `page`, `per_page`.

### Example

```bash
curl -X POST http://127.0.0.1:5000/api/v1/complaints \
  -H "Content-Type: application/json" \
  -d '{
    "category": "hostel",
    "complaint": "The water cooler on the second floor has been leaking since Monday.",
    "location": "Hostel B, second floor",
    "priority": "Medium",
    "anonymous": true
  }'
```

### Legacy compatibility

The original endpoints still work and return a `Deprecation: true` header:

- `POST /submit`
- `GET /track/<tracking_id>`
- `GET /complaints`
- `POST /update-status/<tracking_id>`
- `POST /feedback`
- `GET /feedbacks`

This makes it safe to migrate an existing frontend incrementally.

## Status workflow

```text
Pending ──► Acknowledged ──► In Progress ──► Resolved ──► Reopened
   │              │                │              ▲            │
   ├──────────────┴────────────────┴──► Rejected ──┘            │
   └─────────────────────────────────────────────────────────────┘
```

The transition map lives in `backend/catalog.py`. Invalid jumps are rejected with `409 invalid_transition`, and every successful change writes to `status_history`.

## Configuration

Copy `backend/.env.example` to `backend/.env` or set environment variables directly.

| Variable | Default | Notes |
| --- | --- | --- |
| `SECRET_KEY` | local dev value | Replace in production |
| `ADMIN_TOKEN` | `admin@123` | **Must** be changed before deploying |
| `IP_HASH_SALT` | local dev value | Salt for abuse-prevention hashes |
| `DATABASE_PATH` | `backend/database.db` | SQLite file location |
| `SERVE_FRONTEND` | `true` | Serve the sibling `frontend/` folder |
| `FRONTEND_DIR` | `../frontend` | Custom static folder |
| `MONTHLY_COMPLAINT_LIMIT` | `3` | Per hashed IP per month; `0` disables |
| `TRUST_PROXY` | `false` | Trust `X-Forwarded-For` only behind a real proxy |
| `ALLOWED_ORIGINS` | `*` | Comma-separated CORS origins |
| `MAX_CONTENT_LENGTH` | `1000000` | Request size limit in bytes |
| `HOST` / `PORT` | `127.0.0.1` / `5000` | Development server |
| `FLASK_DEBUG` | `false` | Never enable in production |

## Security and privacy

- Admin routes require a token; comparison uses `hmac.compare_digest`.
- IP addresses are stored as salted SHA-256 digests, never raw.
- Public tracking returns complaint details and history but not other students' identities.
- Anonymous submissions hide the name in public responses and CSV exports.
- Security headers are added on every response (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`).
- Input is normalised and length-limited; SQL uses parameterised queries.
- Rate limiting is per hashed IP per month and transaction-safe.

For production, put the app behind a real WSGI server (Gunicorn/Waitress), set a strong `ADMIN_TOKEN` and `SECRET_KEY`, restrict `ALLOWED_ORIGINS`, enable `TRUST_PROXY` only if every request passes through your proxy, and serve over HTTPS.

## Tests

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest tests -q
```

The suite covers submission validation, tracking, rate limiting, feedback, admin auth, filtering, status transitions, stats, CSV export, legacy aliases, security headers, and persistence across an app restart.

## Project structure

```text
Hackathon project/
├── backend/
│   ├── api/                  # Public, admin, and legacy blueprints
│   ├── scripts/seed_demo.py  # Realistic demo data
│   ├── tests/                # pytest suite
│   ├── app.py                # App factory and static serving
│   ├── catalog.py            # Categories, statuses, transitions, SLAs
│   ├── config.py             # Environment-driven configuration
│   ├── database.py           # Schema, connections, legacy migration
│   ├── security.py           # Token auth and IP hashing
│   ├── services.py           # Business logic and serialization
│   ├── utils.py              # Validation and response helpers
│   └── wsgi.py               # WSGI entry point
├── docs/                     # Screenshots
├── frontend/
│   ├── index.html            # Student experience
│   ├── admin.html            # Admin console
│   ├── base.css              # Shared design system
│   ├── style.css             # Student styles
│   ├── admin.css             # Admin styles
│   ├── shared.js             # API client, icons, theme, toasts
│   ├── script.js             # Student interactions
│   └── admin.js              # Admin interactions
└── README.md
```

## How the pieces fit

1. `app.py` creates the Flask app, initialises SQLite, registers blueprints, and serves the frontend.
2. `database.py` creates the schema and migrates the original beginner database (`id/name/category/status/ip/date`) forward without losing rows.
3. `services.py` owns validation, rate limiting, status transitions, feedback linking, analytics, and CSV rows.
4. The frontend talks only to the versioned API through `shared.js`; both pages share the same tokens, components, icons, and toast system.

## Roadmap ideas

- Email/SMS notifications on status changes
- Department-level accounts and assignment
- Bulk actions and saved filter views
- File attachments with virus scanning
- Postgres + Alembic for multi-instance deployments
- SLA escalation rules and scheduled digests

---

Built as a hackathon project for RJIT — designed to be useful after the demo, too.

SLA(Service level agreement)
Critical complaints must receive a response within 2 hours.

Normal complaints must receive a response within 24 hours.

Issues must be resolved within 48 hours.