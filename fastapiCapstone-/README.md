# Device API

A small modular FastAPI service for registering and managing network devices. Routes handle HTTP requests, the service layer applies device rules, and a SQLAlchemy repository stores devices and alerts in SQLite.

The SQLite database is `netpulse.db` in the project root. The `devices` table stores device records; the `alerts` table references `devices.device_id`. Restarting the server does not clear stored records.

The `users` table stores a unique indexed username, password hash, `admin` or `viewer` role, active flag, and UTC creation time. The user response schema does not expose password hashes. Database initialization uses SQLAlchemy's `create_all()` to create missing tables without replacing existing device or alert records; it does not migrate existing table definitions. Back up the database before schema changes. No users are seeded automatically.

## Setup

From the project root, create and activate a virtual environment, then install the dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Configure a strong `JWT_SECRET_KEY` in the environment or an ignored `.env` file. The application refuses to start without a configured key of at least 32 characters and rejects the placeholder in `.env.example`. For a new local `.env`, this command creates a random key without displaying it and refuses to overwrite an existing file:

```bash
python -c 'import os, secrets; fd = os.open(".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600); os.write(fd, ("JWT_SECRET_KEY=" + secrets.token_urlsafe(48) + "\n").encode()); os.close(fd)'
```

If `.env` already exists, preserve it and configure the key securely without replacing unrelated values. Keep secrets out of source control. `CORS_ORIGINS` is an optional comma-separated list of exact frontend origins; it defaults to `http://127.0.0.1:5173,http://localhost:5173`. Configure production origins explicitly. The development Vite proxy currently targets port 8000.

## Run

Start the development server from the project root:

```bash
uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) for the interactive Swagger UI. The generated OpenAPI document is at [http://127.0.0.1:8000/openapi.json](http://127.0.0.1:8000/openapi.json).

Start the existing React dashboard in another terminal:

```bash
cd frontend
npm install
npm run dev
```

The Vite development proxy forwards `/auth`, `/devices`, `/alerts`, `/analytics`, and `/health` to port 8000. If FastAPI is running only on another port, update the proxy target to match. A production deployment must route the same API paths to the intended backend.

Run the standalone asynchronous probe timing demo from the project root (no database or API server required):

```bash
python -m examples.async_probe_demo
```

## Endpoints

| Route | Access | Behavior |
| --- | --- | --- |
| `POST /auth/login` | Public | Accepts a JSON username and password and returns a bearer token. |
| `GET /auth/me` | Admin or viewer | Returns the active user's profile, without the password hash. |
| `GET /health`, `/docs`, `/redoc`, `/openapi.json` | Public | Health and local API documentation. |
| `GET /devices`, `/devices/summary`, `/devices/{device_id}` | Admin or viewer | Lists, filters, summarizes, or retrieves devices. |
| `GET /devices/{device_id}/probe` | Admin or viewer | Runs a simulated probe without modifying devices or alerts. |
| `GET /alerts`, `/analytics/devices` | Admin or viewer | Lists alerts or returns device and alert analytics. |
| `POST /devices` | Admin | Registers a device and returns `201`. |
| `PATCH /devices/{device_id}/status` | Admin | Updates a device to `online` or `offline`; an online-to-offline change creates an alert. |

Passwords are verified using Argon2 hashes. Login issues HS256 JWTs with a 30-minute expiration; protected requests use `Authorization: Bearer <token>`. Invalid credentials or tokens receive a generic 401 with `WWW-Authenticate: Bearer`; insufficient permissions receive 403. The user's active status and role are checked from SQLite on each request. Tokens are bound to an HMAC-derived account version, so deleting and recreating a user or changing a password invalidates the old token without exposing the password hash. Failed authentication is logged without passwords, hashes, or tokens. The API sets `X-Content-Type-Options`, `X-Frame-Options`, and `Referrer-Policy` headers.

No accounts are created automatically and there is no account-provisioning endpoint. Login requires an existing active user whose password is stored as an Argon2 hash. The React frontend signs in through `/auth/login`, retrieves `/auth/me`, and holds the token and profile only in memory. Refreshing or signing out clears the session; a 401 returns to sign-in, while a 403 displays a permission error. Admin users can register devices and change status; viewers have read-only controls. The backend remains responsible for authorization.

## Local Demo Users

Before seeding, back up `netpulse.db`. In the ignored local `.env`, set `DEMO_ADMIN_PASSWORD` and `DEMO_VIEWER_PASSWORD` directly on your own machine; do not put real passwords in `.env.example`, chat, screenshots, shell command arguments, or source control. Each password must be 12-128 characters, must not be blank, and must not be an example placeholder.

From the project root, run:

```bash
python -m scripts.seed_users
python -m scripts.seed_users
```

The first run creates any missing active `admin` and `viewer` accounts with their corresponding roles. The second skips existing usernames; it never changes an existing account's password hash, role, or active status. Device and alert rows are not modified. The command prints only created and skipped usernames, not passwords or hashes.

The frontend login, role controls, and logout flow were checked with intercepted mock responses. Seeded-account logins, safe profiles, viewer write rejection, and admin writes were checked with isolated SQLite tests. Real end-to-end login, role-specific browser actions, refresh, and screenshots remain pending until the local demo passwords are set and the live users are seeded. The pre-seed login screenshot is [evidence/login-before-demo-users.png](evidence/login-before-demo-users.png).

This local setup uses HTTP and has no MFA, refresh-token mechanism, general token-revocation endpoint or list, password-reset flow, or production rate limiting. Frontend logout discards the in-memory token but does not revoke it server-side; disabling or deleting a user and changing its password invalidate existing tokens. Do not expose this development setup as a production service without reviewing account provisioning, TLS, logging, and deployment settings.

Device types are `router`, `switch`, or `server`; IP addresses must be IPv4. Status defaults to `online` when omitted during registration.

## Tests

Run the service tests from the project root:

```bash
python -m pytest -q
```
