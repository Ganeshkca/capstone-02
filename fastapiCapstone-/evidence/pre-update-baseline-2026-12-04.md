# NetPulse Pre-Update Baseline

Recorded on 2026-12-04 against commit `de9031d`, before the next updates. No device or alert records were changed by these checks.

## Automated Checks

- Backend: `PYTHONDONTWRITEBYTECODE=1 ./.venv/bin/python -m pytest -q` from the project root: 25 passed.
- Frontend: `npm run build` from `frontend/`: TypeScript check and Vite production build passed (30 modules transformed).
- `git diff --check`: passed.
- VS Code workspace diagnostics: no errors reported at the time of the check.
- The frontend package has no configured automated test or lint script; the production build and browser checks below are the frontend sanity coverage.

## Live Sanity Checks

- FastAPI on port 8001: `/health`, `/docs`, `/devices`, `/alerts`, and `/analytics/devices` returned HTTP 200.
- Vite on port 5173: `/` and proxied `/analytics/devices` returned HTTP 200. Its analytics response matched the response from port 8001.
- Live data at the time of the check: 17 devices, 13 online, 4 offline, and 3 alerts. Analytics totals matched the device and alert lists.
- Dashboard: offline filter returned 4 devices, router filter 7, and search for `Chennai` 1. Clear Filters restored 17 rows. The Add Device dialog opened and closed; registration was not submitted.

## Environment Notes

- The frontend is a separate Vite package inside the same repository; it does not need to be moved outside the project directory.
- `frontend/vite.config.ts` proxies API requests to port 8000, not port 8001. During this check, a second instance of the same FastAPI app ran on port 8000 for the frontend; port 8001 served the requested Swagger URL.
- The repository already tracks 21 Python bytecode files. Some have local generated changes; those changes and the local SQLite backups are intentionally excluded from this baseline commit.
- A pre-update SQLite backup is available locally as `netpulse.db.pre-hands-on-8-20261204-084259-416077.bak`; its integrity check passed. It is not part of the commit.