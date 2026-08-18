# Build note — be-accounts

## Files created

- `backend/accounts/__init__.py`
- `backend/accounts/apps.py` — `AccountsConfig` (no signals needed).
- `backend/accounts/migrations/__init__.py` (no migration files, per spec).
- `backend/accounts/models.py` — `User(AbstractUser)` per spec §3.1: unique required
  `email`, `display_name(80)`, `avatar` ImageField(`avatars/`), `title(120)`,
  `status_text(120)`, `status_emoji(16)`, `timezone(50, default "UTC")`, `last_seen_at`.
- `backend/accounts/serializers.py` — `UserLiteSerializer`, `UserPublicSerializer`,
  `MeSerializer`, `RegisterSerializer`, `EmailOrUsernameTokenObtainPairSerializer`.
- `backend/accounts/views.py` — `RegisterView`, `EmailOrUsernameTokenObtainPairView`,
  `MeView` (GET+PATCH only; PUT disabled via `http_method_names`), `UserDetailView`.
- `backend/accounts/urls.py` — `auth/register/`, `auth/token/`, `auth/token/refresh/`
  (stock `TokenRefreshView`), `users/me/`, `users/<int:id>/` — mounted at `/api/` by the
  frozen `config/urls.py`.
- `backend/accounts/admin.py` — `User` registered on top of Django's `UserAdmin` with a
  "Profile" fieldset for the extra fields.
- `backend/accounts/tests/__init__.py`, `tests/test_auth.py` (7 tests),
  `tests/test_users.py` (7 tests) — 14 total, covering register ok / duplicate email /
  missing fields, token via username and via email, wrong password 401, refresh,
  401 without token, GET `users/me/`, PATCH profile fields (JSON), read-only field
  immutability, multipart avatar upload with absolute `avatar_url`,
  UserPublic shape (no `email`), 404 for unknown user id.

## Decisions where the spec was silent

1. **Serializer import names**: classes are `UserLiteSerializer` / `UserPublicSerializer`
   / `MeSerializer`, with module-level aliases `UserLite` / `UserPublic` / `Me` so other
   agents can import under either naming convention from `accounts.serializers`.
2. **`avatar_url` without request context**: falls back to the relative `MEDIA_URL` path
   instead of raising, so broadcast-time serialization (no HTTP request) still works;
   with a request it uses `request.build_absolute_uri` per spec.
3. **Register password strength**: runs Django's `AUTH_PASSWORD_VALIDATORS`
   (`validate_password`) in `RegisterSerializer.validate`, with errors surfaced under the
   `"password"` key. `seed_demo`'s `create_user(password="password123")` is unaffected
   (validators only run in the register endpoint).
4. **Email match for login is case-insensitive** (`email__iexact`); identifiers containing
   `@` that match no email fall through to normal username auth (→ 401).
5. **PATCH `users/me/`**: non-editable fields (`username`, `email`, `last_seen_at`) are
   declared read-only and silently ignored (DRF default), not rejected. `avatar` is a
   write-only field (JSON `null` clears it); the response always exposes `avatar_url`.
6. **`users/<id>/`** is visible to any authenticated user (no workspace-overlap check) —
   simplest Slack-like behavior; it only exposes the UserPublic shape.

## Integration risks

- Other agents embedding `UserLite`/`UserPublic` must pass
  `context={"request": request}` for absolute avatar URLs (spec §2 conventions); without
  it they get a relative `/media/...` path rather than an error.
- `last_seen_at` exists but nothing in accounts writes it — assumed the realtime agent
  (presence) or integrate agent updates it if desired.
- Login shape: the token endpoint expects the identifier in the `username` key (even for
  emails), matching spec §4.1 — fe-core's `auth.login(identifier, password)` should post
  `{username: identifier, password}`.
