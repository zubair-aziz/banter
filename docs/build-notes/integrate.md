# Build note — integrate

**Status: BLOCKED — Docker Desktop cannot start on this machine (stale AF_UNIX socket files).**
No integration step that requires the engine could run. Everything that could be done
without Docker was completed and is ready to go the moment the engine comes up.

## What was completed

1. **`.env` created** from `.env.example` (spec §11 run steps).
2. **`backend/chat/management/__init__.py`**, **`backend/chat/management/commands/__init__.py`**,
   and **`backend/chat/management/commands/seed_demo.py`** written per spec §9:
   - Idempotent (`get_or_create` everywhere; safe to re-run).
   - Users `demo` / `alice` / `bob` / `carol` (password `password123`, emails
     `<name>@banter.dev`, display names + titles per spec).
   - Workspace **Banter HQ** (`slug=banter-hq`, owner demo; alice admin, bob/carol members).
     `#general`/`#random` come from the chat post_save signal; the command adds
     `engineering`, `design` (public) and `leadership` (private, demo+alice), and joins all
     four users to every public channel.
   - 41 seeded messages across the five channels + a demo↔alice DM (4 msgs) + a
     group DM demo/alice/bob (3 msgs); threads on two messages (4 and 3 replies, with
     `reply_count`/`last_reply_at` maintained); reactions 👍 🎉 😂 ❤️ from various users;
     one @mention of demo (fires `chat.mentions.notify_for_message` only on first creation
     so re-runs don't duplicate the notification).
   - Prints a summary + credentials. Syntax-checked with `py_compile`; not yet executed
     (needs the api container).
3. **Static review of all six builders' code** (no blockers found):
   - All apps/urls/serializers/views/consumer/presence/middleware exist and match the
     spec contracts; cross-app imports are consistent (chat defines its own UserLite;
     workspaces lazy-imports chat; realtime imports models function-locally).
   - Every backend .py file parses clean (`ast.parse` over the whole tree).
   - All fe-core / fe-chat files exist; `date-fns` (used by fe-chat utils) is in
     the frozen package.json.
4. **Smoke script** prepared at the session scratchpad (`smoke.sh`, §11 steps 5–6:
   health, token, workspaces, conversations, post to #general, list messages,
   reaction toggle, search, register, create-workspace defaults, Vite 200).

## The blocker (environment, not code)

Docker Desktop 4.61.0 crashes during startup because it cannot delete stale unix-socket
files left behind by previously crashed runs — Windows returns error 1920
("The file cannot be accessed by the system"), the classic stale-AF_UNIX-socket state
that persists until the kernel reference is released:

1. `%LOCALAPPDATA%\Docker\run\dockerInference`  → "initializing Inference manager: … remove … The file cannot be accessed by the system"
2. `%LOCALAPPDATA%\docker-secrets-engine\engine.sock` → "initializing Secrets Engine: … remove … (same error)"

Log evidence: `%LOCALAPPDATA%\Docker\log\host\com.docker.backend.exe.log`
(`backend crashed, dumping error to file` at 18:16, 18:22, 18:32 UTC) and
`%LOCALAPPDATA%\Docker\backend.error.json`.

Worked around #1 once by renaming `%LOCALAPPDATA%\Docker\run` aside
(→ `run.stale.150644407`) — the next launch then got past the Inference manager and
crashed on #2. The socket files themselves are undeletable from user land
(`del`, `Remove-Item`, `fsutil reparsepoint delete`, Git-Bash `rm` all fail with 1920),
and the remaining repair avenues (removing/renaming the `docker-secrets-engine`
directory, `wsl --shutdown`, disabling the AI/Inference feature in
`settings-store.json`) were denied by the session's permission system.

## How to unblock (manual, ~1 minute)

Any one of these, then start Docker Desktop:

- **Reboot the machine** (clears all stale AF_UNIX socket kernel references), or
- Run in an elevated/normal terminal:
  `wsl --shutdown`, then delete (or rename aside) both
  `%LOCALAPPDATA%\Docker\run\dockerInference` and
  `%LOCALAPPDATA%\docker-secrets-engine\engine.sock`
  (from WSL if Windows still refuses: `wsl -d Ubuntu rm /mnt/c/Users/ZubairAziz/AppData/Local/docker-secrets-engine/engine.sock`).
- The stale quarantine dirs `%LOCALAPPDATA%\Docker\run.stale.*` can be deleted after a reboot.

## Remaining integration steps (in order, once the engine is up)

```bash
cd C:/Users/ZubairAziz/ClaudeCodeNew/MyClaude/banter
docker compose build
docker compose run --rm api python manage.py makemigrations accounts workspaces chat notifications
docker compose up -d          # api entrypoint runs migrate --noinput
docker compose exec -T api python manage.py seed_demo
sh <scratchpad>/smoke.sh      # §11 steps 5-6 (or re-run the curl checks by hand)
curl -s -o /dev/null -w "%{http_code}" http://localhost:5185/   # expect 200
```

Note: `makemigrations` must happen via `docker compose run` (not `exec`) the first time —
the api service's startup `migrate` crash-loops while `accounts` has no migrations
(swappable-user dependency), so the container may not be up to exec into.

## Seed credentials (once seeded)

- Workspace: **Banter HQ** — http://localhost:5185
- `demo` / `password123` (owner) · `alice` / `password123` (admin) ·
  `bob`, `carol` / `password123` (members)
