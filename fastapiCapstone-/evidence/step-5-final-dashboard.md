# Hands-on 7 Step 5: Final Dashboard Evidence

Captured on 2026-12-03 from the running NetPulse dashboard. The full-page screenshot is [dashboard-step5.png](dashboard-step5.png).

The PDF's 4-alert / `RTR-103` checkpoint is an example; this local database currently displays 17 devices (13 online, 4 offline), 3 alerts, and 1 repeated-alert device: `RTR-106` (Chennai-Edge-Router). Device type bars show routers 5 online / 2 offline, switches 5 / 1, and servers 3 / 1.

## SQL Concepts in the Display

- **JOIN:** `alerts.device_id` joins to `devices.device_id`, adding device names to alert results. The three demo rows are associated with `RTR-106` / Chennai-Edge-Router twice and `SWT-201` / Bangalore-Access-Switch once.
- **LEFT OUTER JOIN:** Per-device alert counts retain devices without alert rows. The API lists all 17 devices; 15 have zero alerts, while `RTR-106` has 2 and `SWT-201` has 1. Offline status alone does not create an alert.
- **GROUP BY:** Alert rows are grouped by device before counting. The displayed total is 3, split as 2 for `RTR-106` and 1 for `SWT-201`.
- **HAVING:** The repeated-alert query filters grouped results with `COUNT(alerts.id) >= 2`. Only `RTR-106` qualifies, so the repeated-alert-device count is 1.
- **Latest alert per device:** A row-number window partitions alert rows by device and orders each partition by timestamp descending, then ID descending. The dashboard shows ID 2 for `RTR-106` at 08:05 UTC and ID 3 for `SWT-201` at 08:03 UTC.

The seeded demo alert IDs are 1, 2, and 3. Re-running `./.venv/bin/python -m examples.seed_demo_alerts` adds no duplicates; `./.venv/bin/python -m examples.seed_demo_alerts --cleanup` removes only rows with the Step 4 demo marker.