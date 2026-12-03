# NetPulse Step 7 Evidence

Verified on 2026-12-03 against the running React dashboard and FastAPI API.

## Automated checks

- Backend: `pytest tests/ -q` — 16 passed.
- Frontend: `npm run build` — TypeScript check and Vite production build succeeded.
- Live summary: 17 total devices, 13 online, 4 offline.

## Browser evidence

Screenshots for the following are attached inline in the Copilot conversation:

- Saved full-page dashboard capture: [dashboard-final.png](dashboard-final.png).
- Final dashboard with all 17 inventory records and 17 / 13 / 4 summary cards.
- Add Device registration form.
- Search `Chennai` + Online + Router: one matching row (`RTR-106`).
- Offline filter: four offline rows.
- Router filter: seven router rows.
- Clear Filters: all 17 rows restored, summary remains 17 / 13 / 4.
- Swagger `POST /devices` duplicate response: HTTP 409 with `Device 'RTR-106' already exists`.

Successful registration was also verified through the React form: `STEP7-FINAL-VERIFY` returned HTTP 201 and appeared in the inventory after browser refresh.

## Persistence note

This checkout uses an in-memory repository rather than SQLite. The inventory survives a browser refresh while FastAPI remains running, but it does not persist across a backend restart. The 17 records shown are currently in the running process only.