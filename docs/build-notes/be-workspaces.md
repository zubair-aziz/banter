# Build note — be-workspaces

## Files created (all under `backend/workspaces/`)

- `__init__.py`, `apps.py`, `migrations/__init__.py`
- `models.py` — `Workspace` (slug auto-generated from name via `slugify`, numeric `-2`, `-3` suffix on collision, only when slug is blank so fixtures passing an explicit slug are untouched), `WorkspaceMembership` (unique `(workspace, user)`, roles owner/admin/member), `Invitation` (UUID4 token, `expires_at` default now+7d via module-level `default_expires_at` so migrations serialize cleanly, `is_expired` property).
- `permissions.py` — `IsWorkspaceMember` / `IsWorkspaceAdmin` (exact names per spec). `has_permission` resolves the workspace from view kwargs `workspace_id` or `workspace_pk`; `has_object_permission` resolves from a `Workspace` instance or objects carrying `workspace`, `conversation`, or `message`. When no workspace can be resolved the check passes (defers to queryset scoping) — this makes them safe on chat's `conversations/<id>/` style views. `IsWorkspaceAdmin` subclasses `IsWorkspaceMember` with `allowed_roles = ("owner", "admin")`. Also exports helper `get_membership(user, workspace_id)`.
- `serializers.py` — `WorkspaceSerializer` (`{id, name, slug, image_url, owner_id, member_count, my_role, created_at}`), `MemberSerializer` (spec §4.2 shape; `is_online` lazily imports `realtime.presence.online_ids_sync` inside the method and caches the resulting set in serializer context, so a many=True render hits Redis once), `InvitationSerializer` (`link = FRONTEND_ORIGIN + "/invite/" + token`), plus input serializers `WorkspaceCreateSerializer`, `WorkspaceUpdateSerializer`, `InvitationCreateSerializer`.
- `views.py` — all §4.2 endpoints. Invitation accept lazy-imports `chat.models` (join `#general`) and `chat.broadcast.to_workspace` (broadcasts `{"type": "workspace.member.joined", "member": <MemberSerializer data>}`). Member removal lazy-imports `chat.models.ConversationMember` and deletes the user's conversation memberships across the workspace before deleting the workspace membership.
- `urls.py` — `workspaces/`, `workspaces/<int:workspace_id>/`, `.../members/`, `.../members/<int:user_id>/`, `.../invitations/`, `invitations/accept/` (all mounted at `/api/` by frozen `config/urls.py`).
- `tasks.py` — celery `send_invitation_email(invitation_id)`: loads the invitation, sends via `send_mail` (console backend) including the invite link and expiry; silently no-ops if the invitation was deleted.
- `admin.py` — Workspace (with membership inline), WorkspaceMembership, Invitation.
- `tests/` — `test_workspaces.py` (12 tests) + `test_invitations.py` (8 tests), covering everything in §10 workspaces: create → owner role + general/random, list only mine, invitation create admin-only + accept joins general + expired 400, role-change permission matrix, remove member (+ ConversationMember cleanup).

## Decisions where the spec was silent

- **Non-member workspace access**: `GET/PATCH/DELETE workspaces/<id>/` 404s for non-members (queryset scoped to memberships — object not revealed); member-but-not-admin PATCH/DELETE → 403. Sub-resources guarded by permission classes return 403 for non-members (a nonexistent workspace id also yields 403 there, since "not a member" is indistinguishable by design).
- **Owner protection responses**: changing the owner's role or removing the owner returns **400** with a `detail` message (treated as a validation error, not a permission failure).
- **Invitation accept is token-bearer**: the accepting user's email does not have to match `invitation.email` (Slack-like shareable link; supports the register-then-accept flow). A token can be used by multiple users while unexpired; `accepted_at` is stamped on first acceptance only. Already-a-member accept returns 200 without touching anything (idempotent, and takes precedence over the expiry check). Unknown or malformed token → 404.
- **"Pending" invitations list** = `accepted_at IS NULL` **and** not expired, newest first.
- **PATCH workspace does not regenerate the slug** (workspace URLs use the id; keeping the slug stable is the simplest behavior).
- **Duplicate invitations** to the same email are allowed (each gets its own token).
- **Invitation role choices** are `member`/`admin` only (owner can never be granted via invite; accept also clamps defensively).
- **Orderings**: workspaces by `created_at`, members by `username`, invitations newest-first.
- Workspace `image` uploads go to `workspaces/`.

## Integration risks / notes for integrate agent

- `views.py` lazily imports `chat.models.Conversation`, `chat.models.ConversationMember`, and `chat.broadcast.to_workspace`; signatures assumed per spec: `to_workspace(ws_id, event)` with flat event dict. `Conversation` is looked up with `type="public", name="general"`; `ConversationMember` is created with just `(conversation, user)` — all other fields must have defaults (spec says they do).
- `MemberSerializer.get_is_online` calls `realtime.presence.online_ids_sync(workspace_id)`; tests monkeypatch `realtime.presence.online_ids_sync`, `chat.broadcast.to_workspace`, and `workspaces.views.send_invitation_email` (autouse), so workspaces tests do not require Redis/broker/worker behavior — but they DO import `chat.models`, `chat.broadcast`, and `realtime.presence`, so they only pass once those apps exist.
- Tests rely on chat's `Workspace` post_save signal creating `#general`/`#random` (used by the create-workspace test and the accept-joins-general test).
- `conftest.py`'s `workspace` fixture passes an explicit slug — model only auto-slugs when blank, so no conflict.
- Invitation create publishes the celery task with `.delay(invitation.id)`; at runtime this needs the Redis broker (present in compose). Emails print to console backend.
