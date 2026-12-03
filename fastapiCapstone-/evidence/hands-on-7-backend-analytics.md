# Hands-on 7 Backend Analytics

## Schema and relationship

No SQLite database, SQLAlchemy dependency, ORM models, or analytics TXT existed in the starting checkout. The prompt was saved at `prompts/01_Backend_Advanced_SQLite_Analytics.txt`, and the SQLite schema below was created to fulfill it; these names are newly introduced, not discovered from a prior database.

- `devices`: `id`, `device_id`, `name`, `device_type`, `ip_address`, `status`.
- `alerts`: `id`, `device_id`, `message`, `timestamp`.
- `alerts.device_id` is a foreign key to `devices.device_id`; ORM relationships are `DeviceRecord.alerts` and `AlertRecord.device`.
- `ix_alerts_device_timestamp_id` covers `alerts.device_id`, `timestamp DESC`, and `id DESC`.
- `netpulse.db` is created in the project root and is git-ignored.

The 17 live device records were copied unchanged from a temporary pre-migration snapshot into SQLite through the existing `POST /devices` contract. The snapshot contained zero alerts, so no alert rows were migrated or invented.

## Analytics response example

This example is from the isolated analytics test fixture with 3 devices and 3 alerts:

```json
{
  "total_devices": 3,
  "online_count": 2,
  "offline_count": 1,
  "devices_by_type": [
    {"device_type": "router", "count": 1},
    {"device_type": "server", "count": 1},
    {"device_type": "switch", "count": 1}
  ],
  "devices_by_status": [
    {"status": "offline", "count": 1},
    {"status": "online", "count": 2}
  ],
  "total_alerts": 3,
  "alert_counts_per_device": [
    {"device_id": "router-01", "device_name": "Main router", "alert_count": 2},
    {"device_id": "switch-01", "device_name": "Core switch", "alert_count": 1},
    {"device_id": "server-01", "device_name": "Metrics server", "alert_count": 0}
  ],
  "repeated_alert_devices": [
    {"device_id": "router-01", "device_name": "Main router", "alert_count": 2}
  ],
  "latest_alerts": [
    {"alert_id": 2, "device_id": "router-01", "device_name": "Main router", "message": "Latest router alert", "timestamp": "2026-01-03T00:00:00Z"},
    {"alert_id": 3, "device_id": "switch-01", "device_name": "Core switch", "message": "Switch alert", "timestamp": "2026-01-02T00:00:00Z"}
  ]
}
```

After the Step 4 demo seed, the live database has 17 devices (13 online, 4 offline), 3 marked demo alerts, and one repeated-alert device (`RTR-106`, with 2 alerts). The latest alerts are ID 2 for `RTR-106` and ID 3 for `SWT-201`.

## Query plan

`EXPLAIN QUERY PLAN` was run for grouped types, alert counts via left join, repeated alerts via inner join and `HAVING`, and the latest-alert window subquery.

- Device type grouping scans `devices` and uses a temporary B-tree for grouping; no index was added for this small aggregate.
- The alert-count left join and repeated-alert join use `ix_alerts_device_timestamp_id` to look up alerts by device ID.
- The latest-alert subquery scans alerts using the covering composite index; the earlier plan used a temporary B-tree for ordering, which justified the index.
- Query plans are optimizer-dependent and can vary by SQLite version and data size.

## Verification

- `./.venv/bin/python -m pytest -q`: 25 passed.
- `/health`, `/devices/summary`, and `/analytics/devices` returned HTTP 200.
- Current live analytics response: 17 total devices, 13 online, 4 offline, 3 alerts, and one repeated-alert device (`RTR-106`).
- Analytics tests cover grouped totals, devices without alerts, repeated alerts, latest alerts, empty databases, and the HTTP endpoint.
- Existing app code had no structured request logging or X-Request-ID middleware; neither was changed or introduced.

## Demo seed and recovery

- Backup created before seeding: `netpulse.db.step4-backup-20261203-084627.bak`. SQLite `quick_check` returned `ok`; it contains the baseline 17 devices and 0 alerts.
- Marked demo alert IDs: 1 and 2 for `RTR-106`, and 3 for `SWT-201`. The second seed run added 0 rows.
- JOIN/GROUP BY/HAVING returns `RTR-106` with 2 demo alerts. The latest-alert query returns ID 2 for `RTR-106` and ID 3 for `SWT-201`.
- Verify the dashboard and endpoint with `GET /analytics/devices` after starting the API and frontend.
- To remove only marked demo rows, run `./.venv/bin/python -m examples.seed_demo_alerts --cleanup` from the project root. Device rows and non-demo alerts are not deleted.

## Manual terminal steps

From the project root on Linux:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
python -m uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` and execute `GET /analytics/devices`. To inspect the actual SQLite definition from another terminal:

```bash
python - <<'PY'
import sqlite3

connection = sqlite3.connect("netpulse.db")
for table in ("devices", "alerts"):
  print(table, connection.execute(f"PRAGMA table_info('{table}')").fetchall())
print("alert foreign keys:", connection.execute("PRAGMA foreign_key_list('alerts')").fetchall())
print("alert indexes:", connection.execute("PRAGMA index_list('alerts')").fetchall())
connection.close()
PY
```

The prompt was supplied as chat text, then saved locally to `prompts/01_Backend_Advanced_SQLite_Analytics.txt` because the original TXT was absent.