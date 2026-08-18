# 💬 Banter

[![CI](https://github.com/zubair-aziz/banter/actions/workflows/ci.yml/badge.svg)](https://github.com/zubair-aziz/banter/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-purple.svg)](LICENSE)

**Open-source, self-hosted team chat** — channels, DMs, threads, reactions, mentions, file
sharing, search, and real-time presence. Built with Django, Django Channels, and Vue 3.

> Slack-style messaging you can run on your own infrastructure, MIT licensed.

## Features (Phase 1)

- **Workspaces** with roles (owner / admin / member) and email invitations
- **Public & private channels**, direct messages, and group DMs
- **Real-time messaging** over WebSockets — no refresh, ever
- **Threads** with reply counts, **emoji reactions**, message editing & deletion
- **@mentions** with autocomplete and in-app notifications
- **File & image uploads** with inline previews
- **Full-text search** across messages, channels, and people (Postgres FTS)
- **Presence** (online dots) and typing indicators
- **Unread tracking** per conversation with sidebar badges
- Markdown message formatting (bold, code, lists, quotes, links)

## Quickstart

Requires Docker Desktop (or any Docker with the compose plugin).

```bash
cp .env.example .env
docker compose up --build -d
docker compose exec api python manage.py makemigrations accounts workspaces chat notifications
docker compose exec api python manage.py migrate
docker compose exec api python manage.py seed_demo   # optional demo data
```

Then open **http://localhost:5185** and sign in as `demo` / `password123`
(or register a fresh account and create your own workspace).

| Service | URL |
|---|---|
| Web app | http://localhost:5185 |
| API | http://localhost:8015/api/ |
| API docs (Swagger) | http://localhost:8015/api/docs/ |
| Postgres | localhost:5436 |
| Redis | localhost:6381 |

## Architecture

```
frontend/   Vue 3 + Vite + Pinia + Tailwind  ──HTTP──▶  api (DRF, JWT)
                                             ──WS────▶  api (Django Channels, JWT)
backend/    Django 5 · DRF · Channels · Celery
            Postgres 16 (data, full-text search) · Redis 7 (channel layer, presence, broker)
```

Apps: `accounts` (users/auth) · `workspaces` (workspaces, memberships, invitations) ·
`chat` (conversations, messages, threads, reactions, files, search) · `notifications` ·
`realtime` (WebSocket consumers, presence).

See [PROJECT_SPEC.md](PROJECT_SPEC.md) for the full technical specification and
API/WebSocket contracts.

## Desktop app

Banter ships a desktop client for Windows/macOS/Linux — an Electron shell around the web
app, the same approach Slack uses. It adds a native window, system tray with close-to-tray,
taskbar flash + tray badge on unreads, native notifications for mentions and DMs, and a
first-run screen to connect to any self-hosted Banter server.

```bash
cd desktop
npm install
npm start            # opens the app (first run asks for your server URL)
npm run dist         # builds the Windows installer + portable exe into desktop/dist/
```

Tip: `BANTER_SERVER_URL=http://localhost:5185 npm start` skips the server picker.

## Development

```bash
docker compose exec api pytest          # backend tests
docker compose exec web npm run build   # frontend production build
```

Code changes hot-reload in both containers (uvicorn `--reload`, Vite HMR).

## Roadmap

- **Phase 2** — voice/video huddles (WebRTC), screen sharing
- **Phase 3** — integrations: incoming/outgoing webhooks, bot API, slash commands
- **Phase 4** — admin & compliance: SSO, retention policies, exports, audit log

## License

[MIT](LICENSE)
