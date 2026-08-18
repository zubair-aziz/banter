# Build note — be-chat

## Files created

```
backend/chat/__init__.py            backend/notifications/__init__.py
backend/chat/apps.py                backend/notifications/apps.py
backend/chat/migrations/__init__.py backend/notifications/migrations/__init__.py
backend/chat/models.py              backend/notifications/models.py
backend/chat/serializers.py         backend/notifications/serializers.py
backend/chat/views.py               backend/notifications/views.py
backend/chat/urls.py                backend/notifications/urls.py
backend/chat/admin.py               backend/notifications/admin.py
backend/chat/broadcast.py           backend/notifications/tests/__init__.py
backend/chat/mentions.py            backend/notifications/tests/test_notifications.py
backend/chat/signals.py
backend/chat/tests/__init__.py
backend/chat/tests/conftest.py
backend/chat/tests/test_channels.py
backend/chat/tests/test_dms_messages.py
backend/chat/tests/test_reactions_read_search.py
backend/chat/tests/test_uploads_pins_saved.py
```

All §3.3/§3.4 models, every §4.3/§4.4 endpoint, broadcast helpers, mentions,
default-channel signal, admin for all 8 models. Tests: 32 chat + 6 notifications
(spec minimums 16/3). `python -m compileall` clean; not executed against a DB
(Docker off-limits for builders).

## Decisions where the spec was silent

- **No dependency on other agents' non-model code.** Workspace membership/admin
  checks are implemented inline in `chat/views.py` (`workspace_or_404`,
  `is_workspace_admin`) instead of importing `workspaces/permissions.py`, whose
  interface (how it locates the workspace) is not specified. Only
  `workspaces.models` (§3.2 contract) is imported. `UserLite`/`UserPublic`
  serializers are defined in `chat/serializers.py`;
  `notifications/serializers.py` imports UserLite from there.
- **Conversation annotations** (`member_count`, `is_member`, `unread_count`,
  `last_message_at`) are correlated subqueries — no join-multiplication issues;
  `unread_count` naturally yields 0 for non-members. Deleted messages are
  excluded from `unread_count`; `last_message_at` considers all messages
  (incl. replies).
- **Archived conversations**: posting to an archived conversation → 400;
  join/read/react still allowed. `?archived=1` returns archived *and* active.
- **Deleted messages** stay in message/replies lists (serialized as tombstones
  per spec); excluded from search; cannot be pinned; can still be edited-denied
  (400). `reply_count`/`last_reply_at` are recomputed from non-deleted replies
  on reply create/delete.
- **Message edit**: sender-only (admins may delete but not edit); requires
  non-blank content; editing a deleted message → 400.
- **DM rules**: `POST dms/` requires ≥1 other user; all participants must be
  workspace members (400 otherwise); 201 on create / 200 on dedupe. `leave` and
  member add/remove → 400 for `dm` type (allowed for `group_dm`).
- **Add members** (`POST conversations/<id>/members/`) returns the full member
  list with 201; creates `channel_added` notifications (also for group_dm —
  the only fitting type) and broadcasts `member.joined` per added user.
- **Auto-join on post** to a public channel broadcasts `member.joined` before
  `message.created`.
- **`read/` for non-members** (e.g. previewing a public channel) is a no-op
  that still returns `{conversation_id, last_read_at}` and broadcasts
  `read.updated` — keeps the frontend markRead call safe.
- **Search**: FTS first, `icontains` fallback when FTS yields nothing (or
  errors); channels section = visible channels (public + my private, archived
  included) matching name/topic; per-section limit clamped 1–50 (default 20).
- **Message cursor**: `before` filters `pk < before` (ids are monotonic with
  `created_at`); ordering `-created_at, -pk`; limit clamped 1–100.
- **Pins**: duplicate pin → 400; unpin requires membership; list newest-first;
  no WS broadcast (none in §8). `Pin.message` is a `OneToOneField` (satisfies
  "FK unique" without Django's W342 warning).
- **Saved list** includes deleted messages (tombstone shape) and messages from
  conversations the user has since left — simplest behavior.
- **Errors**: invisible objects → 404 (private channels for non-members);
  visible-but-forbidden actions → 403; `{"detail": ...}` shapes via DRF
  ValidationError may wrap the string in a list (DRF default behavior).

## Integration notes / risks

1. **Broadcast payloads built without a request** (`notification.created` from
   `mentions.py`) serialize `avatar_url` as a relative `/media/...` URL.
   View-originated broadcasts pass the request and are absolute.
2. **`conversation.created`/`conversation.updated` events** serialize
   `is_member`/`unread_count` from the *acting* user's perspective (group
   broadcasts can't be per-recipient). Private-channel updates go to the
   workspace group exactly as §4.3 specifies.
3. **Tests hit the channel layer** (Redis) on every broadcast — they assume the
   in-container environment per §10. `chat/tests/conftest.py` adds `bob_client`
   and `general` fixtures locally (inside my owned tree).
4. **Signal** `chat.create_default_channels` fires on every
   `Workspace.objects.create` (including the frozen `workspace` fixture and the
   workspaces app's create endpoint); it is idempotent (`get_or_create`) so the
   seed command can rely on it.
5. For the integrate agent: `seed_demo` can use
   `chat.models.Conversation.build_dm_key(workspace_id, user_ids)` for DM keys,
   and `chat.mentions.notify_for_message(message)` if seeded mentions should
   produce notifications.
