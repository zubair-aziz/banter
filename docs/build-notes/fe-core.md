# Build note — fe-core

## Files created

**Stores** (Pinia options-style, consistent across all four)
- `frontend/src/stores/auth.js` — contract actions + exported `extractApiError(error)` helper (flattens DRF `{detail}` / field-map errors; imported by fe-core views/modals to avoid duplicating it — placed here because fe-core owns no utils file).
- `frontend/src/stores/workspaces.js` — contract state/getters/actions plus extras `fetchMembers` (inline in fetchOne), `setMemberRole(userId, role)`, `removeMember(userId)` (needed by WorkspaceMembersModal).
- `frontend/src/stores/notifications.js` — contract names plus `workspaceId` state (needed for `read_all` body and to filter incoming `notification.created` events).
- `frontend/src/stores/realtime.js` — wraps `lib/ws.js`; socket kept as module-level non-reactive variable. Handles `ready`/`presence`/`typing` itself, then forwards **every** event to `handleRealtimeEvent` on workspaces/conversations/messages/notifications stores. Extras: `connected` flag, `unsubscribe(convId)`, typing prune helpers. Typing entries expire after 4s (setTimeout prune + time filter in `typingUsers`); own user's typing events are filtered out; `sendTyping` throttled 3s per conversation.

**Views**: `LoginView.vue`, `RegisterView.vue`, `InviteAcceptView.vue`, `WorkspacePickerView.vue`, `WorkspaceHomeView.vue`
**Layout**: `layouts/WorkspaceLayout.vue`
**Sidebar**: `components/sidebar/SidebarChannelList.vue`, `SidebarDMList.vue`
**Common**: `components/common/UserAvatar.vue`, `PresenceDot.vue`, `BaseModal.vue`
**Modals**: `components/modals/CreateChannelModal.vue` (Create + Browse-channels tabs), `InvitePeopleModal.vue` (copyable link), `DmPickerModal.vue` (multi-select), `WorkspaceMembersModal.vue` (role select + remove for admins)
**Top-level**: `components/SearchModal.vue` (Ctrl/Cmd+K, 300ms debounce, Messages/Channels/People sections), `components/NotificationsPopover.vue`

## Decisions where the spec was silent

- **Store export names**: assumed the Pinia convention `useAuthStore` / `useWorkspacesStore` / `useNotificationsStore` / `useRealtimeStore`, and consume fe-chat's stores as `useConversationsStore` from `@/stores/conversations` and `useMessagesStore` from `@/stores/messages`.
- **Sidebar channel list** shows only channels where `is_member` (plus the currently-active channel if previewing a non-member public one); discovery lives in the Browse tab. Collapse chevrons on both sections.
- **Unread badges**: red pill with count (capped "99+"), hidden on the active conversation row; unread rows render bold white per §7.5.
- **Group DMs in sidebar**: first other user's avatar with a small member-count chip; name = other users' names comma-joined. 1:1 DMs get a PresenceDot overlay.
- **WorkspaceHomeView** redirect priority: member `#general` → any member channel → any `#general` → first channel; `watchEffect` so it fires once the layout's `conversations.fetch` resolves.
- **WorkspaceLayout load flow**: on workspaceId change → `realtime.disconnect()` → parallel `workspaces.fetchOne` + `conversations.fetch` + `notifications.fetch` (+`fetchMe` if needed) → `realtime.connect(id)`; on any load failure redirects to `/` (handles 403/404 non-member). `Ctrl+K`/`Cmd+K` toggles SearchModal globally.
- **CreateChannelModal** name input auto-sanitizes (lowercase, spaces→`-`, strips invalid chars) and validates against `^[a-z0-9][a-z0-9_-]{0,79}$`; submit navigates to the new channel (falls back to lookup by name if `createChannel` returns nothing).
- **createChannel/join/openDm return values**: coded defensively — if the action returns a conversation object it is used directly, otherwise looked up in `conversations.items`.
- **SearchModal**: filters the requester out of People results (no self-DM); channels list gets a Join button for non-member public channels; message snippets are raw content truncated to 120 chars.
- **NotificationsPopover** verb lines resolve channel names from `conversations.items`; DM conversations render as "a direct message". thread_reply navigates to the conversation (thread auto-open from a route isn't in the contract).
- **notifications.markRead / markAllRead** are optimistic (state first, then POST).
- **UserAvatar** fallback: deterministic color from username hash over a 10-color palette; handles `null` user (deleted sender) with a gray "?".
- **BaseModal** extra optional prop `maxWidth` (default `max-w-md`) — `title`/Esc/backdrop/slot contract unchanged.
- **presence event for self**: layout footer dot uses `realtime.connected` rather than the presence set.

## Integration risks

- **fe-chat store contracts**: I call `conversations.fetch/createChannel/openDm/join/items/channels/dms` and `messages.handleRealtimeEvent` exactly as in §7.2; `byId` getter is *not* consumed (ambiguous shape — I use `items.find` instead). If fe-chat's `openDm`/`createChannel` don't return the conversation, my fallbacks cover it.
- **`conversation.unread_count` mutations** on realtime `message.created` are fe-chat's responsibility per §7.2; sidebar badges read whatever `items` holds.
- **Typing events**: sender's own events are echoed back by the server (sender is in the conv group); realtime store drops them by comparing against `auth.user.id`, so `fetchMe` must have run (layout guarantees it).
- **Search endpoint** returns `users` including the requester; SearchModal filters it client-side — harmless if be-chat also filters.
- **Members PATCH response** is assumed to be (a superset of) MemberSerializer; merged defensively with spread.
