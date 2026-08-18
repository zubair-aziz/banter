# Build note — be-realtime

## Files created (all under `backend/realtime/`)

- `__init__.py`, `apps.py`, `migrations/__init__.py`, `models.py`, `serializers.py`,
  `views.py`, `urls.py` (empty `urlpatterns`), `admin.py` — minimal per spec §2 app-layout
  convention; the app is WebSocket-only (no models, no REST endpoints, not mounted in
  `config/urls.py`).
- `middleware.py` — `JWTAuthMiddleware`: parses `?token=` from the query string, validates
  with SimpleJWT `AccessToken`, loads the user via `database_sync_to_async` (filtered to
  `is_active=True`), sets `scope["user"]`; `AnonymousUser` on any failure. Signature matches
  the FROZEN `config/asgi.py` usage: `JWTAuthMiddleware(URLRouter(...))`.
- `routing.py` — `websocket_urlpatterns` with `^ws/workspaces/(?P<workspace_id>\d+)/$`.
- `consumers.py` — `WorkspaceConsumer(AsyncJsonWebsocketConsumer)`:
  - rejects anonymous users and non-workspace-members with `close(code=4403)` **before**
    `accept()` (so `WebsocketCommunicator.connect()` returns `(False, 4403)`; browsers see a
    handshake rejection, which the FROZEN `ws.js` treats as any other close → backoff retry);
  - joins `workspace_{id}`, `user_{user_id}`, and `conv_{id}` for every conversation
    membership in this workspace, then sends `{"type": "ready", "online_user_ids": [...]}`;
  - handles `ping` (presence TTL touch + `pong`), `typing` (broadcast to conv group with a
    UserLite payload if the sender may see the conversation), `subscribe` (join conv group if
    public-in-workspace or member; silently ignored otherwise), `unsubscribe`;
  - `forward_event(self, message)` → `send_json(message["event"])` verbatim (§5 contract for
    `chat/broadcast.py`'s `{"type": "forward.event", "event": {...}}` messages);
  - broadcasts `{"type": "presence", "user_id", "status": "online"|"offline"}` to the
    workspace group on first-connection / last-disconnection transitions.
- `presence.py` — redis (sync) + redis.asyncio clients built lazily from
  `settings.REDIS_URL`; keys `banter:online:{ws_id}` (set) and `banter:conn:{ws_id}:{user_id}`
  (counter, EXPIRE 300s refreshed on ping). Exposes `async connect/disconnect/touch/online_ids`
  and sync `online_ids_sync`.
- `tests/__init__.py`, `tests/test_ws.py` — 6 tests via `WebsocketCommunicator` against
  `config.asgi.application`: member connect + `ready` (contains own id), invalid token → 4403,
  non-member valid token → 4403, `chat.broadcast.to_conversation` delivers `message.created`
  to a connected member of `#general`, typing round-trip, ping/pong + `subscribe` then
  broadcast delivery to a newly created public channel.

## Decisions where the spec was silent

- **Reject before accept**: 4403 is sent without accepting the handshake. Test communicators
  receive the code directly; real clients see a rejected handshake (uvicorn → HTTP 403). The
  frozen `ws.js` reconnect logic does not inspect close codes, so behavior is unchanged either
  way.
- **`connect()` "just came online"** is defined as the counter transitioning 0→1 (INCR
  returned 1); SADD is always executed to self-heal a stale set. `disconnect()` deletes the
  counter key and SREMs when the counter reaches ≤0.
- **Async redis client per event loop** (WeakKeyDictionary keyed by running loop): redis.asyncio
  connections are loop-bound and pytest-asyncio creates a fresh loop per test; a plain module
  singleton would raise "attached to a different loop" in the suite. Production (one uvicorn
  loop) uses a single cached client. `decode_responses=True` on both clients.
- **Typing event `user` payload** (UserLite) is built in the consumer rather than importing
  the accounts serializer, since there is no DRF `request` in a WS scope; `avatar_url` is made
  absolute from the WS handshake's `Host` header (scheme `https` iff `wss`), `null` when no
  avatar.
- **Malformed frames**: `decode_json` returns `{}` on JSON errors and non-dict/unknown
  `type` payloads are ignored, instead of crashing the socket.
- **Presence broadcast ordering**: presence `online` is group_sent before `ready` is sent
  directly; the connecting client still always receives `ready` as its first frame (channel-layer
  deliveries are dispatched only after `connect()` returns).
- Tests use `django_db(transaction=True)` (consumer DB access runs in threads) and tolerant
  assertions (`user.id in online_user_ids`, drain-until-type) so stale Redis presence keys from
  earlier runs can't flake them.

## Integration risks

- Spec §4.2 says members' `is_online` comes from `realtime.presence.online_ids()`, but that
  function is **async**; the sync variant for REST code is `online_ids_sync(ws_id)` (§6). The
  workspaces agent must call `online_ids_sync`.
- Consumer queries `workspaces.models.WorkspaceMembership`, `chat.models.Conversation`
  (field `type`, related name `members`) and `chat.models.ConversationMember` — coded exactly
  to spec §3.2/§3.3; imports are function-local so nothing breaks at import time if those apps
  lag.
- Tests import `chat.broadcast.to_conversation` (called via `sync_to_async`, expecting a sync
  `async_to_sync(group_send)` implementation per §3.3) and rely on the chat post_save signal
  creating `#general` with the owner as a ConversationMember.
- Group names are `workspace_{id}` / `user_{user_id}` / `conv_{conversation_id}` — chat's
  `broadcast.py` must use these exact names.
