# Banter — Project Specification (Phase 1: Core Messaging MVP)

This document is the **binding contract** for everyone (human or agent) working on Banter.
When code and spec disagree, the spec wins. When the spec is silent, choose the simplest
Slack-like behavior and note the decision in `docs/build-notes/`.

## 1. Overview

**Banter** is an open-source, self-hosted team chat application in the style of Slack.

Phase 1 delivers a genuinely usable messaging core:
auth → workspaces → channels/DMs → real-time messages → threads → reactions → mentions →
file uploads → search → presence/typing → unread tracking → in-app notifications.

### Stack

| Layer | Technology |
|---|---|
| Backend | Django 5.1, Django REST Framework, SimpleJWT, Django Channels 4 (WebSockets), Celery |
| Frontend | Vue 3 (`<script setup>`), Vite 5, Pinia, Vue Router, Tailwind CSS 3.4, axios, marked + DOMPurify, lucide-vue-next |
| Data | PostgreSQL 16, Redis 7 (channel layer + cache + celery broker + presence) |
| Runtime | Docker Compose (dev), uvicorn ASGI server |

### Host ports (dev)

| Service | Host port | Container |
|---|---|---|
| web (Vite dev server) | **5185** | 5173 |
| api (uvicorn ASGI) | **8015** | 8000 |
| db (Postgres 16) | **5436** | 5432 |
| redis (Redis 7) | **6381** | 6379 |

### Run

```bash
cp .env.example .env
docker compose up --build -d
docker compose exec api python manage.py makemigrations accounts workspaces chat notifications
docker compose exec api python manage.py migrate
docker compose exec api python manage.py seed_demo
# open http://localhost:5185  (demo / password123)
```

## 2. Repo layout & file ownership

Six builder agents work **in parallel**. Each creates ONLY the files it owns.
Files marked **FROZEN** already exist — read them, never rewrite them during the Build phase
(the integrate/verify agents may later patch anything to fix real integration bugs).

### FROZEN (written by the orchestrator)

```
README.md  LICENSE  .gitignore  .env.example  docker-compose.yml  PROJECT_SPEC.md
backend/Dockerfile  backend/requirements.txt  backend/manage.py  backend/pytest.ini  backend/conftest.py
backend/config/__init__.py  settings.py  urls.py  asgi.py  wsgi.py  celery.py
frontend/Dockerfile  frontend/package.json  frontend/vite.config.js
frontend/tailwind.config.js  frontend/postcss.config.js  frontend/index.html
frontend/src/main.js  frontend/src/App.vue  frontend/src/assets/main.css
frontend/src/lib/api.js  frontend/src/lib/ws.js  frontend/src/lib/markdown.js
frontend/src/router/index.js
```

### Ownership

| Agent | Owns |
|---|---|
| `be-accounts` | `backend/accounts/**` |
| `be-workspaces` | `backend/workspaces/**` |
| `be-chat` | `backend/chat/**` (except `chat/management/commands/seed_demo.py`) and `backend/notifications/**` |
| `be-realtime` | `backend/realtime/**` |
| `fe-core` | `src/stores/{auth,workspaces,notifications,realtime}.js`, `src/views/{Login,Register,InviteAccept,WorkspacePicker,WorkspaceHome}View.vue`, `src/layouts/WorkspaceLayout.vue`, `src/components/sidebar/**`, `src/components/common/**`, `src/components/modals/**`, `src/components/SearchModal.vue`, `src/components/NotificationsPopover.vue` |
| `fe-chat` | `src/stores/{conversations,messages}.js`, `src/views/ConversationView.vue`, `src/components/chat/**` |
| `integrate` | `backend/chat/management/commands/seed_demo.py`, plus any fixes |

Each Django app dir must contain `__init__.py`, `apps.py`, `migrations/__init__.py`,
`models.py`, `serializers.py`, `views.py`, `urls.py`, `admin.py`, and a `tests/` package.
**Do not generate migration files** — the integrate agent runs `makemigrations` in Docker.

### Conventions

- Integer PKs; timestamps are ISO-8601 UTC (DRF default) — `USE_TZ=True`.
- All REST endpoints under `/api/`, JWT `Authorization: Bearer <access>` auth,
  default permission `IsAuthenticated`.
- File/image URLs in API responses are **absolute** (`request.build_absolute_uri`),
  so pass `context={"request": request}` to serializers.
- Python: black-style formatting, no dead code, meaningful `related_name`s.
- Vue: Composition API with `<script setup>`, Tailwind utility classes (no scoped CSS unless
  unavoidable), icons from `lucide-vue-next`.
- Errors: DRF default shapes (`{"detail": ...}` or field maps). Use 403 for
  permission failures, 404 when the object shouldn't be revealed.

## 3. Data models

### 3.1 accounts

`accounts.User(AbstractUser)` — `AUTH_USER_MODEL = "accounts.User"` (already set in settings):

| Field | Type / notes |
|---|---|
| `username` | inherited; unique; used for @mentions; login accepts username **or** email |
| `email` | EmailField, **unique**, required |
| `display_name` | CharField(80, blank) |
| `avatar` | ImageField(upload_to="avatars/", null, blank) |
| `title` | CharField(120, blank) — job title |
| `status_text` | CharField(120, blank) |
| `status_emoji` | CharField(16, blank) |
| `timezone` | CharField(50, default "UTC") |
| `last_seen_at` | DateTimeField(null, blank) |

Serializer shapes:
- **UserLite** `{id, username, display_name, avatar_url}` — used inside messages, reactions, members.
- **UserPublic** = UserLite + `{title, status_text, status_emoji, timezone, last_seen_at}`.
- **Me** = UserPublic + `{email}`.

### 3.2 workspaces

- `Workspace`: `name` (80), `slug` (unique, auto from name with numeric suffix on collision),
  `image` ImageField(null/blank), `owner` FK User (CASCADE, related `owned_workspaces`), `created_at`.
- `WorkspaceMembership`: `workspace` FK (related `memberships`), `user` FK (related
  `workspace_memberships`), `role` in `owner|admin|member` (default member), `joined_at`.
  Unique `(workspace, user)`.
- `Invitation`: `workspace` FK, `email`, `role` (default member), `token` UUID4 (unique, auto),
  `invited_by` FK User, `created_at`, `expires_at` (default now+7d), `accepted_at` (null).

Permission classes (in `workspaces/permissions.py`, importable by other apps):
`IsWorkspaceMember`, `IsWorkspaceAdmin` (admin or owner).

### 3.3 chat

- `Conversation`: `workspace` FK (related `conversations`), `type` in
  `public|private|dm|group_dm`, `name` CharField(80, blank; empty for dm/group_dm; for channels
  matches `^[a-z0-9][a-z0-9_-]{0,79}$`), `topic` (250, blank), `description` (blank),
  `created_by` FK User (null, SET_NULL), `is_archived` bool, `dm_key` CharField(120, unique,
  null) — for dm/group_dm: `f"{workspace_id}:" + "-".join(sorted user ids)`, `created_at`.
  UniqueConstraint on `(workspace, name)` where type in (public, private).
- `ConversationMember`: `conversation` FK (related `members`), `user` FK (related
  `conversation_memberships`), `joined_at`, `last_read_at` DateTimeField(default=timezone.now),
  `is_muted` bool. Unique `(conversation, user)`.
- `Message`: `conversation` FK (related `messages`), `sender` FK User (null, SET_NULL, related
  `messages`), `parent` FK self (null, CASCADE, related `replies`) — **single-level threads**:
  a reply's parent must itself have `parent=None`, `content` TextField(blank), `created_at`
  (db_index), `edited_at` (null), `is_deleted` bool, `deleted_at` (null), `reply_count`
  PositiveIntegerField(default 0) and `last_reply_at` (null) — denormalized, maintained on
  reply create/delete.
- `Reaction`: `message` FK (related `reactions`), `user` FK, `emoji` CharField(32, native
  unicode emoji), `created_at`. Unique `(message, user, emoji)`.
- `Attachment`: `message` FK (null — created before message via upload endpoint, related
  `attachments`), `uploader` FK User, `file` FileField(upload_to="uploads/%Y/%m/"),
  `original_name`, `content_type`, `size` int, `image_width`/`image_height` (null; set via
  Pillow when content_type starts with image/), `created_at`.
- `Pin`: `conversation` FK (related `pins`), `message` FK (unique), `pinned_by` FK, `created_at`.
- `SavedItem`: `user` FK (related `saved_items`), `message` FK, `created_at`. Unique `(user, message)`.

**Signal** (`chat/signals.py`, registered in `apps.py.ready()`): on `Workspace` post_save with
`created=True`, create public channels `general` ("Company-wide announcements and chatter") and
`random` ("Anything goes"), each with the workspace owner as ConversationMember, `created_by=owner`.

**Broadcast helpers** (`chat/broadcast.py`): sync functions using
`async_to_sync(get_channel_layer().group_send)`. Group message format:
`{"type": "forward.event", "event": {<event per §5>}}` — the consumer's `forward_event`
handler sends `event` verbatim to the client. Helpers needed:
`to_conversation(conv_id, event)`, `to_workspace(ws_id, event)`, `to_user(user_id, event)`.

**Mentions** (`chat/mentions.py`): parse `@([a-zA-Z0-9_.\-]+)` from message content, match
(case-insensitive) usernames of workspace members; for each mentioned user ≠ sender who can see
the conversation (member, or any workspace member for public channels) create
`Notification(type="mention")` and broadcast `notification.created` to their user group.
On thread replies also create `Notification(type="thread_reply")` for the parent's sender
(if ≠ sender and not already mentioned).

### 3.4 notifications

`Notification`: `user` FK (related `notifications`), `workspace` FK, `type` in
`mention|thread_reply|channel_added`, `actor` FK User (null, SET_NULL, related `+`),
`conversation` FK (null, CASCADE), `message` FK (null, SET_NULL), `is_read` bool, `created_at`.

Serializer: `{id, type, actor: UserLite, workspace_id, conversation_id, message_id,
message_preview (first 140 chars of message content, "" if gone), is_read, created_at}`.

## 4. REST API

### 4.1 auth & users (`accounts/urls.py`, mounted at `/api/`)

| Method & path | Body → Response |
|---|---|
| POST `auth/register/` (AllowAny) | `{username, email, password, display_name?}` → 201 `{user: Me, access, refresh}` |
| POST `auth/token/` (AllowAny) | `{username, password}` — `username` may be username **or** email (custom TokenObtainPairSerializer resolves email→username) → `{access, refresh}` |
| POST `auth/token/refresh/` (AllowAny) | `{refresh}` → `{access}` |
| GET `users/me/` | → Me |
| PATCH `users/me/` | multipart or JSON; editable: `display_name, title, status_text, status_emoji, timezone, avatar` → Me |
| GET `users/<int:id>/` | → UserPublic |

### 4.2 workspaces (`workspaces/urls.py`, mounted at `/api/`)

WorkspaceSerializer: `{id, name, slug, image_url, owner_id, member_count, my_role, created_at}`.
MemberSerializer: `{id (user id), username, display_name, avatar_url, title, status_text,
status_emoji, role, is_online, joined_at}` — `is_online` from `realtime.presence.online_ids()`.

| Method & path | Notes |
|---|---|
| GET `workspaces/` | workspaces I'm a member of |
| POST `workspaces/` | `{name}` → creates workspace + owner membership (+ default channels via chat signal) → 201 Workspace |
| GET/PATCH/DELETE `workspaces/<id>/` | PATCH `{name?, image?}` admin+; DELETE owner only |
| GET `workspaces/<id>/members/` | members (any member may list) |
| PATCH `workspaces/<id>/members/<user_id>/` | `{role: admin|member}` admin+; cannot change owner |
| DELETE `workspaces/<id>/members/<user_id>/` | admin+; cannot remove owner; removes their ConversationMembers in this workspace too |
| GET `workspaces/<id>/invitations/` | admin+; pending invitations |
| POST `workspaces/<id>/invitations/` | admin+ `{email, role?}` → 201 `{id, email, role, token, link, created_at}` where `link = settings.FRONTEND_ORIGIN + "/invite/" + token`; fires celery task `send_invitation_email` (console email backend) |
| POST `invitations/accept/` | `{token}` (authenticated) → joins workspace (idempotent; 400 if expired), adds user to `#general`, sets `accepted_at`, broadcasts `workspace.member.joined` → `{workspace: Workspace}` |

### 4.3 chat (`chat/urls.py`, mounted at `/api/`)

ConversationSerializer: `{id, workspace_id, type, name, topic, description, is_archived,
created_by: UserLite|null, created_at, member_count, is_member, unread_count,
last_message_at, other_users: [UserLite]}`.
`other_users` only for dm/group_dm (members excluding requester). `unread_count` = top-level,
non-own messages with `created_at > my last_read_at` (0 for non-members).

MessageSerializer: `{id, conversation_id, parent_id, sender: UserLite|null, content,
created_at, edited_at, is_deleted, reply_count, last_reply_at,
reactions: [{emoji, count, users: [UserLite]}], attachments: [AttachmentSerializer],
mentioned_user_ids: [int]}`. Deleted messages serialize with `content: ""` and `is_deleted: true`.

AttachmentSerializer: `{id, url, original_name, content_type, size, image_width, image_height}`.

| Method & path | Notes |
|---|---|
| GET `workspaces/<id>/conversations/` | all conversations visible to me: every public channel (+`is_member` flag), private/dm/group_dm where I'm a member. Excludes archived unless `?archived=1`. |
| POST `workspaces/<id>/conversations/` | `{name, type: public|private, description?}` → creates channel + creator membership; broadcast `conversation.created` (workspace group if public, member user groups if private) → 201 |
| POST `workspaces/<id>/dms/` | `{user_ids: [..]}` → get-or-create by `dm_key` (requester auto-included; 1 other user → `dm`, 2+ → `group_dm`); all participants become members; on create broadcast `conversation.created` to each member's user group → 200/201 Conversation |
| GET `conversations/<id>/` | member or public-in-my-workspace |
| PATCH `conversations/<id>/` | `{name?, topic?, description?, is_archived?}` — members only (channels only); broadcast `conversation.updated` to workspace group |
| POST `conversations/<id>/join/` | public channels only → membership; broadcast `member.joined` |
| POST `conversations/<id>/leave/` | channels & group_dm; 400 for dm; broadcast `member.left` |
| GET `conversations/<id>/members/` | → [MemberLite = UserLite + `{joined_at}`] |
| POST `conversations/<id>/members/` | `{user_ids}` any member may add workspace members; creates `channel_added` notifications; broadcast `member.joined` per user |
| DELETE `conversations/<id>/members/<user_id>/` | self, or workspace admin |
| GET `conversations/<id>/messages/?limit=50&before=<message_id>` | top-level only (`parent__isnull=True`), ordered **newest-first**, limit≤100 → `{results, has_more}`. Readable if member or public. |
| POST `conversations/<id>/messages/` | `{content?, parent_id?, attachment_ids?}` — content required unless attachments; must be member (or public channel → posting **auto-joins**); links attachments (must belong to sender & be unlinked); if `parent_id`: same conversation, parent is top-level; update parent `reply_count`/`last_reply_at`; run mentions (§3.3); broadcast `message.created`; → 201 Message |
| PATCH `messages/<id>/` | `{content}` sender only → sets `edited_at`; broadcast `message.updated` |
| DELETE `messages/<id>/` | sender or workspace admin; soft delete (`is_deleted=True`, content cleared, `deleted_at`); decrement parent reply_count if reply; broadcast `message.deleted` |
| GET `messages/<id>/replies/` | → `{parent: Message, results: [replies chronological]}` |
| POST `messages/<id>/reactions/` | `{emoji}` toggle (create if absent, delete if present) → `{message_id, conversation_id, reactions}`; broadcast `reaction.updated` |
| POST `conversations/<id>/read/` | sets my `last_read_at=now` → `{conversation_id, last_read_at}`; broadcast `read.updated` to **my** user group |
| GET `workspaces/<id>/search/?q=&limit=20` | → `{messages: [Message + {conversation: {id, name, type}}], channels: [Conversation], users: [UserPublic]}`. Messages: Postgres FTS (`SearchVector("content")` + `SearchQuery`, `SearchRank` ordering) OR `icontains` fallback, only in conversations I can see, excluding deleted. Channels: name/topic icontains (public + my private). Users: username/display_name icontains among workspace members. |
| POST `uploads/` | multipart `{file}` (≤20MB) → 201 Attachment (message=null) |
| GET `conversations/<id>/pins/` | → `[{id, message: Message, pinned_by: UserLite, created_at}]` |
| POST `conversations/<id>/pins/` | `{message_id}` member only → 201 |
| DELETE `conversations/<id>/pins/<message_id>/` | → 204 |
| POST `messages/<id>/save/` | toggle → `{saved: bool}` |
| GET `workspaces/<id>/saved/` | my saved messages (newest first) → `[Message + {conversation: {id, name, type}}]` |

### 4.4 notifications (`notifications/urls.py`, mounted at `/api/`)

| Method & path | Notes |
|---|---|
| GET `notifications/?workspace=<id>&unread=1` | mine, newest first, limit 50 |
| POST `notifications/<id>/read/` | → `{id, is_read: true}` |
| POST `notifications/read_all/` | `{workspace}` → `{updated: n}` |

## 5. WebSocket contract

Endpoint: `ws://host/ws/workspaces/<workspace_id>/?token=<jwt access>`
(`realtime/routing.py`, JWT middleware in `realtime/middleware.py` validates the token with
SimpleJWT and sets `scope["user"]`; anonymous or non-member connections are closed with code 4403).

**Groups**: `workspace_{id}`, `user_{user_id}`, `conv_{conversation_id}`.
On connect the consumer joins the workspace group, its user group, and the conv group of every
conversation it's a member of, then sends `{"type": "ready", "online_user_ids": [...]}`.

The consumer implements handler `forward_event(self, message)` → `send_json(message["event"])`.
All broadcasts use `{"type": "forward.event", "event": {...}}` (see `chat/broadcast.py`).

### Client → server

| Message | Behavior |
|---|---|
| `{"type": "ping"}` | refresh presence TTL; reply `{"type": "pong"}` |
| `{"type": "typing", "conversation_id": N}` | broadcast `typing` to conv group (if sender may see it) |
| `{"type": "subscribe", "conversation_id": N}` | join conv group if public or member (silently ignore otherwise) |
| `{"type": "unsubscribe", "conversation_id": N}` | leave conv group |

### Server → client events (each is a flat JSON object with `type`)

| `type` | Payload | Group |
|---|---|---|
| `ready` | `{online_user_ids}` | (on connect) |
| `message.created` | `{message: Message}` | conv |
| `message.updated` | `{message: Message}` | conv |
| `message.deleted` | `{message_id, conversation_id, parent_id}` | conv |
| `reaction.updated` | `{message_id, conversation_id, reactions}` | conv |
| `typing` | `{conversation_id, user: UserLite}` | conv |
| `conversation.created` | `{conversation: Conversation}` | workspace (public) / member user groups (private, dm) |
| `conversation.updated` | `{conversation: Conversation}` | workspace |
| `member.joined` | `{conversation_id, user: UserLite}` | conv |
| `member.left` | `{conversation_id, user_id}` | conv |
| `presence` | `{user_id, status: "online"|"offline"}` | workspace |
| `notification.created` | `{notification: Notification}` | user |
| `read.updated` | `{conversation_id, last_read_at}` | user |
| `workspace.member.joined` | `{member: MemberSerializer-shape}` | workspace |

## 6. Presence

`realtime/presence.py` — uses `redis` package directly (installed via celery/channels-redis),
both a sync client and an `redis.asyncio` client from `settings.REDIS_URL`:

- Keys: set `banter:online:{ws_id}` of user ids; counter `banter:conn:{ws_id}:{user_id}`
  (INCR on connect, DECR on disconnect, EXPIRE 300s refreshed on ping).
- `async connect(ws_id, user_id) -> bool` (True if user just came online → broadcast `presence` online)
- `async disconnect(ws_id, user_id) -> bool` (True if counter ≤ 0 → SREM, broadcast offline)
- `async touch(ws_id, user_id)` (on ping)
- `async online_ids(ws_id) -> list[int]`, plus sync `online_ids_sync(ws_id)` for the
  workspace members endpoint.

Known accepted limitation: a crashed server can leave stale set entries until reconnect.

## 7. Frontend architecture

### 7.1 Routes (FROZEN — `src/router/index.js`)

`/login`, `/register` (public) · `/invite/:token` · `/` → WorkspacePickerView ·
`/w/:workspaceId` → WorkspaceLayout with children `''` → WorkspaceHomeView (redirects to first
channel, prefers `general`) and `c/:conversationId` (name `"conversation"`) → ConversationView.
Guard: non-public routes require `localStorage["banter.access"]`.

Auth tokens live in `localStorage` keys `banter.access` / `banter.refresh` (see `lib/api.js`,
which auto-refreshes on 401).

### 7.2 Store contracts (Pinia, setup-style or options — pick one, be consistent)

All stores expose exactly these names (other agents' components rely on them):

**auth** (fe-core): state `user`; actions `login(identifier, password)`, `register(payload)`,
`fetchMe()`, `updateMe(payloadOrFormData)`, `logout()` (clears tokens, router → /login).

**workspaces** (fe-core): state `items`, `current`, `members`; getters `membersById`,
`membersByUsername` (lowercase username → member), `myRole`; actions `fetchAll()`,
`fetchOne(id)` (sets `current`, loads members), `create(name)`, `invite(email, role)` → invitation
(incl. `link`), `acceptInvite(token)` → workspace; `handleRealtimeEvent(event)`
(`workspace.member.joined`).

**conversations** (fe-chat): state `items` (current workspace), `activeId`; getters `byId`,
`channels` (public+private, alphabetical), `dms` (by `last_message_at` desc), `totalUnread`;
actions `fetch(workspaceId)`, `createChannel({name, type, description})`, `openDm(userIds)` →
conversation, `join(id)`, `leave(id)`, `update(id, patch)`, `addMembers(id, userIds)`,
`markRead(id)` (optimistically zeroes `unread_count`), `handleRealtimeEvent(event)`
(`conversation.*`, `member.*`, `message.created` bumps `unread_count`/`last_message_at` when not
active, `read.updated`).

**messages** (fe-chat): per-conversation map `{items (oldest→newest), hasMore, loading}`;
thread state `activeThread {parentId, replies}`; actions `fetchInitial(convId)`,
`fetchOlder(convId)`, `send(convId, {content, parentId?, attachmentIds?})`, `edit(id, content)`,
`remove(id)`, `toggleReaction(messageId, emoji)`, `openThread(message)`, `closeThread()`,
`fetchReplies(parentId)`, `upload(file)` → attachment; `handleRealtimeEvent(event)`
(`message.*`, `reaction.updated` — update both main list and open thread).

**realtime** (fe-core): wraps `lib/ws.js`. State `onlineUserIds` (Set), `typing` (map convId →
`[{user, at}]`, entries expire after 4s); actions `connect(workspaceId)` (creates socket, wires
`socket.on("*", ...)` to call `handleRealtimeEvent` on the workspaces/conversations/messages/
notifications stores and updates presence/typing/ready itself), `disconnect()`,
`sendTyping(convId)` (throttled 3s), `subscribe(convId)`, `isOnline(userId)`,
`typingUsers(convId)`.

**notifications** (fe-core): state `items`, getter `unreadCount`; actions `fetch(workspaceId)`,
`markRead(id)`, `markAllRead()`, `handleRealtimeEvent(event)`.

### 7.3 fe-core surfaces

- **LoginView/RegisterView**: centered card on a deep-purple gradient, "💬 Banter" wordmark,
  error display, link between the two. Login field label "Username or email". After auth →
  `fetchMe()` → redirect (`?next` honored).
- **InviteAcceptView**: if unauthenticated, buttons to login/register preserving
  `?next=/invite/<token>`; if authenticated, auto-accepts and redirects to `/w/<id>`.
- **WorkspacePickerView**: grid of my workspaces (avatar letter tile, name, member count) +
  "Create workspace" card (name input) + logout in a corner menu.
- **WorkspaceLayout**: full-height flex. Purple sidebar (w-64, `bg-banter-sidebar`):
  workspace name button (dropdown: Invite people → InvitePeopleModal, copy invite link after
  create; Workspace members; Logout), Search button (opens SearchModal, also Ctrl+K),
  Notifications bell with unread badge (NotificationsPopover), nav sections **Channels**
  (SidebarChannelList: `#name`, bold+badge when unread, + button → CreateChannelModal with a
  "Browse channels" tab listing joinable public channels) and **Direct messages**
  (SidebarDMList: avatar + PresenceDot + name, + button → member-picker modal for DM/group DM).
  On mount / workspaceId change: `workspaces.fetchOne`, `conversations.fetch`,
  `notifications.fetch`, `realtime.connect`; on unmount `disconnect`. `<RouterView />` fills
  the main area (white).
- **SearchModal**: centered overlay, debounced (300ms) call to search endpoint, sections
  Messages (sender, channel name, snippet, time → navigate to conversation) / Channels
  (join/open) / People (open DM). Esc closes.
- **NotificationsPopover**: list with actor avatar, verb line ("mentioned you in #general",
  "replied in a thread", "added you to #design"), preview, relative time; unread highlighted;
  click → markRead + navigate; "Mark all read".
- **Modals** (`components/modals/`): CreateChannelModal, InvitePeopleModal (email+role →
  shows copyable invite link on success), DmPickerModal, WorkspaceMembersModal (list + role
  select for admins + remove). Shared `components/common/BaseModal.vue` (`title` prop, close on
  Esc/backdrop, slot).
- **common/**: `UserAvatar.vue` (props `user`, `size` px; image or colored-initial fallback),
  `PresenceDot.vue` (props `online`), BaseModal.

### 7.4 fe-chat surfaces

- **ConversationView**: header (`#name` or DM partner names + PresenceDot, topic — click to
  edit inline for channels, members count button → MembersPanel slide-over, pins button →
  popover list, join button when previewing a public channel I'm not in), MessageList,
  TypingIndicator, MessageComposer, ThreadPanel (right side, 384px, when open).
  On conversationId change: `fetchInitial`, `realtime.subscribe`, `conversations.markRead(id)`;
  also markRead when new messages arrive while the tab is focused.
- **MessageList**: reverse-infinite scroll (load older when near top, keep scroll position),
  day dividers ("Today", "Yesterday", else "MMMM d, yyyy"), consecutive messages from the same
  sender within 5 min render compact (no avatar/name). Auto-stick to bottom when already there.
- **MessageItem**: avatar, name, time (HH:mm, title=full); content rendered via
  `lib/markdown.js` `renderMessage(content, membersByUsername)` inside
  `<div class="message-content">`; "(edited)" suffix; deleted → italic gray
  "This message was deleted"; AttachmentList (image attachments → inline thumbnail
  max-h-64 rounded, click opens in new tab; other files → card with icon, name, size, download
  link); ReactionChips (emoji + count, highlighted when I reacted, click toggles);
  reply summary bar ("N replies, last at HH:mm" → opens thread). Hover toolbar: react
  (ReactionPicker), reply in thread, edit (own; inline textarea, Enter save / Esc cancel),
  delete (own or admin, confirm), pin/unpin, save/unsave.
- **MessageComposer**: auto-growing textarea (Enter send, Shift+Enter newline), placeholder
  "Message #general", attach button (multi-file → `messages.upload` each → pending chips with
  remove), emoji button (ReactionPicker inserts at cursor), **@mention autocomplete** (popup
  filtering workspace members on `@prefix`, ↑↓/Enter/Tab to pick, inserts `@username `),
  sends typing signal on input (throttled). Used for both main and thread composers
  (prop `parentId`).
- **ThreadPanel**: parent message, replies (chronological), its own composer with
  `parentId`; close button.
- **ReactionPicker**: popover grid of ~48 common emoji (static list in the component), search
  input filtering by name, emits chosen emoji.
- **TypingIndicator**: "Alice is typing…" / "Alice and Bob are typing…" / "Several people are
  typing…" (from `realtime.typingUsers`).
- **MembersPanel**: slide-over listing conversation members (avatar, name, presence), "Add
  people" (workspace member picker) for channels, remove (self or admin).

### 7.5 Styling

Tailwind tokens (already configured): `banter.sidebar #2B2138`, `banter.sidebarhover #3A2C49`,
`banter.sidebaractive #6D28D9`, `banter.accent #7C3AED`, `banter.green #16A34A`,
`banter.mention #FDE68A`. Sidebar text: white at 70% opacity, 100% on hover/active.
Main area: white, `text-gray-900`, 15px base for messages. Buttons: `bg-banter-accent` primary.
Density comparable to Slack: message rows `px-5 py-1`, 36px avatars (20px in compact rows).

## 8. Side-effect & broadcast matrix

| REST action | Side effects |
|---|---|
| Create workspace | owner membership; `#general` + `#random` channels (signal) |
| Accept invitation | workspace membership; join `#general`; `workspace.member.joined` |
| Create channel | creator membership; `conversation.created` |
| Open DM | memberships; `conversation.created` (only when newly created) |
| Post message | attachments linked; parent `reply_count`/`last_reply_at`; mention + thread_reply notifications (+`notification.created` to user groups); `message.created` to conv |
| Edit/delete message | `message.updated` / `message.deleted` |
| Toggle reaction | `reaction.updated` |
| Join/leave/add member | `member.joined` / `member.left`; `channel_added` notifications on add |
| Update channel | `conversation.updated` |
| Mark read | `read.updated` to own user group |
| WS connect/disconnect | presence set changes → `presence` to workspace group |

## 9. Seed command (`chat/management/commands/seed_demo.py` — integrate agent)

Idempotent (`get_or_create` everywhere). Creates:
- Users (password `password123`): `demo` (demo@banter.dev, "Demo User"), `alice` (Alice Nguyen),
  `bob` (Bob Martinez), `carol` (Carol Osei) — with titles.
- Workspace **Banter HQ** (slug `banter-hq`, owner demo); alice admin, bob & carol members.
- Channels: general, random (from signal) + `engineering`, `design` (public) + `leadership`
  (private, demo+alice). All demo users join the public channels.
- ~40 messages spread across channels with realistic content, a thread on two of them
  (3–5 replies), reactions (👍 🎉 😂 ❤️) from various users, one @mention of demo,
  a DM demo↔alice with a few messages, a group DM demo/alice/bob.
- Prints a summary + login credentials.

## 10. Testing requirements (pytest; fixtures in FROZEN `backend/conftest.py`)

Fixtures available: `api_client`, `user` (alice/pass12345), `other_user` (bob), `auth_client`
(authenticated as `user`), `workspace` (Acme, owner=user), `membership` (bob as member).
`pytest.ini` uses `--nomigrations`; tests run inside the api container (Postgres + Redis live).

Minimum coverage:
- **accounts** (≥6): register ok / duplicate email; token via username and via email; 401 without
  token; GET+PATCH `users/me/`.
- **workspaces** (≥7): create → owner role + `#general`/`#random` exist; list only mine;
  invitation create (admin-only) + accept (joins general) + expired 400; member role change
  permission matrix; remove member.
- **chat** (≥16): channel create + duplicate-name 400 + bad-name 400; join/leave public;
  private hidden & 403/404 for non-member; DM open-twice dedupe; group DM; message post +
  in list; pagination `before`+`has_more`; auto-join on posting to public channel; thread reply
  updates `reply_count` and shows in `replies/`; edit only-sender + `edited_at`; soft delete;
  reaction toggle on/off; unread_count then `read/` resets it; search finds by content
  respecting visibility; upload → attach to message; pins add/list/remove; save toggle +
  saved list; mention creates notification.
- **notifications** (≥3): list mine only; mark read; read_all.
- **realtime** (≥3, `WebsocketCommunicator` against `config.asgi.application`): valid-token
  member connects & gets `ready`; invalid token / non-member rejected; `chat.broadcast
  .to_conversation` delivers `message.created` to a connected member; typing round-trip.

## 11. Desktop app (`desktop/`)

Electron shell around the web frontend (Slack's own architecture). Not part of the Phase-1
agent build; added after.

- `desktop/src/main.js` — window (1280×800, min 940×600, purple `#2B2138`), single-instance
  lock, settings persisted to `userData/settings.json` (`serverUrl`, window `bounds`),
  first-run server picker (`server-picker.html`, validates `GET /api/health/` before
  switching), `BANTER_SERVER_URL` env override, system tray (click to show; close hides to
  tray, quit via menu/tray/Ctrl+Q), external links → default browser, in-window navigation
  locked to the server origin, notifications permission auto-granted,
  `--smoke` flag prints `SMOKE_OK <url>` after load then quits (CI check).
- Unread badge contract: the web app titles itself `(N) Banter` (see `App.vue`, summing
  `conversations.totalUnread + notifications.unreadCount`); main.js parses the title to
  flash the taskbar on new unreads and set the tray tooltip.
- `desktop/src/preload.js` exposes `window.banterDesktop = {isDesktop, setServer, getInfo}`
  (contextIsolation on, nodeIntegration off).
- Native notifications live in the web app (`frontend/src/lib/notify.js`, called from
  `stores/realtime.js`): mention/thread_reply/channel_added notifications and DM/group-DM
  messages notify when the window is unfocused; clicking focuses and navigates.
- Packaging: electron-builder, Windows `nsis` + `portable`, icon `desktop/assets/icon.png`.

## 12. Definition of done (integrate & verify agents)

1. `docker compose up -d` → all services healthy; `GET :8015/api/health/` → `{"status":"ok"}`.
2. `makemigrations` + `migrate` clean; `seed_demo` succeeds.
3. `docker compose exec -T api pytest` fully green.
4. `docker compose exec -T web npm run build` exits 0.
5. REST smoke (curl): register fresh user → 201; token → 200; create workspace → 201 and
   conversations list contains general+random; login as `demo`, post message to #general → 201;
   GET messages contains it; toggle reaction → 200; search `?q=` finds seeded content → 200.
6. Vite dev server serves the app at :5185 (HTTP 200 on `/`).
