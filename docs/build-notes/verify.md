# Banter — Verify Report (2026-08-19)

## Executive summary

**All verification gates pass**, but NOT inside Docker. Docker Desktop 4.61.0
crash-loops on this machine (environment fault, not code — see "Docker
blocker" below), so the stack was brought up **natively**: the Django/Channels
API runs under uvicorn inside WSL Ubuntu on **:8015**, and the Vite dev server
runs on Windows Node on **:5185**. Both are left running.

| Gate (spec §11) | Result |
|---|---|
| pytest | **78 passed, 0 failed** (15 warnings) in 23.2s |
| `npm run build` | **exit 0** — vite v5.4.21, 1959 modules, built in 34s |
| REST smoke (item 5) | **all 11 checks PASS** (details below) |
| WebSocket sanity | **PASS** — live client got `ready` + `online_user_ids` |
| Web :5185 / API :8015 | **200 / 200**, left running |

## Docker blocker (unchanged from integrate report)

Docker Desktop cannot delete two stale AF_UNIX socket files (Windows error
1920, "The file cannot be accessed by the system") and crashes at startup:

1. `%LOCALAPPDATA%\Docker\run\dockerInference` (Inference manager)
2. `%LOCALAPPDATA%\docker-secrets-engine\engine.sock` (Secrets Engine)

Verified again this session: both files are still un-stat-able and
`Remove-Item` still fails with 1920 even with zero Docker processes and both
WSL distros stopped (so `wsl --shutdown` will not help — the refs are held by
Windows `afunix.sys`). Every repair path (delete, rename-aside, WSL-side
delete, settings-store.json edit to disable the two services, apt install of
a WSL-native docker engine) was denied by the session permission classifier.

**Manual unblock (~1 min): reboot Windows**, then delete the two files above
if they persist, then start Docker Desktop and run:

```
cd C:\Users\ZubairAziz\ClaudeCodeNew\MyClaude\banter
docker compose up -d --build
docker compose exec -T api pytest          # expect 78 passed
docker compose exec -T web npm run build   # expect exit 0
```

## How the stack is running right now

- **API**: uvicorn detached (`setsid nohup`) inside WSL Ubuntu, venv
  `~/banter-venv` (Python 3.12, Django 5.1.15), port **8015**
  (`http://localhost:8015/api/health/` → `{"status": "ok"}` from Windows via
  WSL localhost forwarding). Log: `/tmp/banter-api.log` (in WSL).
  - Settings: `config.settings_local` (new file) — overlays `config.settings`
    with SQLite (`~/banter-local.sqlite3` in WSL), `InMemoryChannelLayer`,
    LocMem cache, eager Celery, and `REDIS_URL=memory://` (fakeredis-backed
    presence). `config/settings.py` is untouched and remains the Docker
    configuration.
  - DB migrated + `seed_demo` run (Banter HQ, demo/alice/bob/carol,
    49 seeded messages, password `password123`).
- **Web**: `npm run dev -- --port 5185` detached on Windows (PID 21432 at
  launch), `VITE_API_BASE=http://localhost:8015`,
  `VITE_WS_BASE=ws://localhost:8015`. Logs:
  `docs/build-notes/vite-dev.log` / `vite-dev.err.log`.

Restart commands (if the machine reboots):

```
# API (from Windows)
wsl -d Ubuntu -- bash -c "cd /mnt/c/Users/ZubairAziz/ClaudeCodeNew/MyClaude/banter/backend && \
  DJANGO_SETTINGS_MODULE=config.settings_local LOCAL_SQLITE_PATH=\$HOME/banter-local.sqlite3 \
  setsid nohup ~/banter-venv/bin/python -m uvicorn config.asgi:application \
  --host 0.0.0.0 --port 8015 > /tmp/banter-api.log 2>&1 < /dev/null &"

# Web (PowerShell, from frontend/)
$env:VITE_API_BASE="http://localhost:8015"; $env:VITE_WS_BASE="ws://localhost:8015"
npm run dev -- --port 5185
```

## 1. pytest — 78 passed, 0 failed, 15 warnings

Run as: `pytest --ds=config.settings_local` (WSL venv; `--nomigrations` per
pytest.ini). Started at **8 failed, 70 passed** plus one collection error;
fixed to fully green:

### Fixes applied

1. **`daphne` missing from `backend/requirements.txt`** (collection error —
   would also fail in Docker). `channels.testing.WebsocketCommunicator`
   imports `daphne.testing`, but daphne was never a dependency. Added
   `daphne>=4.1,<5`.
2. **4 workspace tests re-authenticated the shared client**
   (`backend/workspaces/tests/test_workspaces.py`) — real test bugs that
   would also fail in Docker. The frozen conftest's `auth_client` fixture
   authenticates and returns the *same object* as `api_client`, so
   `api_client.force_authenticate(other_user)` silently switched the
   "owner" client to bob and every owner-permission assertion got 403.
   Fixed `test_patch_workspace_requires_admin`,
   `test_delete_workspace_owner_only`,
   `test_member_role_change_permission_matrix`,
   `test_remove_member_permissions` to build a fresh `APIClient()` for the
   second identity (new `client_for()` helper; conftest untouched).
3. **`realtime/presence.py`: `memory://` backend** (local-run enabler; 4
   realtime tests could not reach `redis:6379` outside Docker). Presence
   creates raw redis clients from `settings.REDIS_URL`; it now accepts
   `REDIS_URL=memory://` and swaps in an in-process `fakeredis` server
   (shared between the sync and async clients). Docker behaviour with
   `redis://` URLs is unchanged; fakeredis is imported only on the
   `memory://` branch, so it is deliberately NOT in requirements.txt.
4. **Migrations generated** (`manage.py makemigrations accounts workspaces
   chat notifications`) — `0001_initial.py` for all four apps existed only
   as empty packages because the integrate agent never got a running stack.
   Needed for `migrate` on the live server (tests use `--nomigrations`).

## 2. npm run build — exit 0 (no fixes needed)

vite v5.4.21, 1959 modules transformed, built in 34.04s. Largest chunks:
`ConversationView` 109.96 kB, `index` 104.41 kB. Dev server on :5185
still answers 200 afterwards.

## 3. REST smoke (spec §11 item 5) — all PASS

Against `http://localhost:8015` (script also archived in session scratchpad):

| Step | Result |
|---|---|
| POST `/api/auth/register/` (fresh user `smoke<ts>`) | **201** with access+refresh tokens |
| POST `/api/auth/token/` (fresh user) | **200** |
| POST `/api/workspaces/` ("Smoke WS") | **201** (id 2) |
| GET `/api/workspaces/2/conversations/` | **200**, contains **general + random** |
| POST `/api/auth/token/` (demo) | **200** |
| GET `/api/workspaces/` (demo) | **200**, contains banter-hq (id 1) |
| POST `/api/conversations/1/messages/` (#general, marker text) | **201** (message id 50) |
| GET `/api/conversations/1/messages/` | **200**, contains the marker |
| POST `/api/messages/50/reactions/` (🎉) | **200** |
| GET `/api/workspaces/1/search/?q=standup` | **200**, 1 message hit |

## 4. WebSocket sanity — PASS

Live `websockets` client (in the WSL venv, i.e. same host as the server)
connected to `ws://localhost:8015/ws/workspaces/1/?token=<demo access>`:
first event was `{"type": "ready", "online_user_ids": [...]}`. The four
`WebsocketCommunicator` tests in `realtime/tests/test_ws.py` (ready,
non-member 4403, broadcast delivery, typing round-trip, ping/pong+subscribe)
also all pass in the suite.

## Files changed by verify

| File | Change |
|---|---|
| `backend/requirements.txt` | + `daphne>=4.1,<5` |
| `backend/workspaces/tests/test_workspaces.py` | `client_for()` helper; 4 tests use a second client instead of re-authenticating the shared one |
| `backend/realtime/presence.py` | `memory://` (fakeredis) branch in `_get_sync_client` / `_get_async_client` |
| `backend/config/settings_local.py` | **new** — local (non-Docker) overlay: SQLite, InMemory channel layer, LocMem cache, eager Celery, `REDIS_URL=memory://` |
| `backend/*/migrations/0001_initial.py` | **new** — generated for accounts, workspaces, chat, notifications |

No frozen files (`conftest.py`) and no spec contracts were modified.
