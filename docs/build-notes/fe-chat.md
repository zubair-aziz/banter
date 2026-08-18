# Build note — fe-chat

## Files created

- `frontend/src/stores/conversations.js` — full §7.2 contract (`items`, `activeId`, `byId`, `channels`, `dms`, `totalUnread`, `fetch`, `createChannel`, `openDm`, `join`, `leave`, `update`, `addMembers`, `markRead`, `handleRealtimeEvent`) plus internal extras `workspaceId` (remembered from `fetch` so `createChannel`/`openDm` need no ws arg) and `ensure(id)` (GET single conversation, used for deep links / being added to a private channel).
- `frontend/src/stores/messages.js` — `byConversation` map (`{items oldest→newest, hasMore, loading, loaded}`), `activeThread` (`{parentId, conversationId, parent, replies, loading}`), and all contract actions. All REST responses and WS events funnel through one `applyIncoming`, deduped by message id; reply-count bumps are deduped via a non-reactive `countedReplyIds` set so the REST response and its WS echo never double-increment.
- `frontend/src/views/ConversationView.vue` — header/list/typing/composer/thread/members wiring; owns pins state + saved-message ids (seeded from `GET workspaces/<id>/saved/`) and provides `{pinnedIds, savedIds, togglePin, toggleSave}` via `provide("banterChat")` to MessageItem.
- `frontend/src/components/chat/` — `MessageList.vue`, `MessageItem.vue`, `MessageComposer.vue`, `ThreadPanel.vue`, `ChannelHeader.vue`, `MembersPanel.vue`, `ReactionPicker.vue`, `ReactionChips.vue`, `TypingIndicator.vue`, `AttachmentList.vue`, `utils.js` (time/day/file-size formatting via date-fns, `conversationTitle`, `userName`, `useClickOutside`).

## Decisions where the spec was silent

- **`conversations.byId` is a plain object map** (`byId[id]`), consistent with the map-style `membersByUsername` in the workspaces contract. If fe-core assumed a function form, that's a one-line integrate fix.
- **Stores are Pinia setup-style.**
- Unread bump: `message.created` increments `unread_count` when the conversation is not active **or** the window is unfocused (top-level, non-own, member-only); ConversationView calls `markRead` on conversation change, on new arrivals while focused, and on window focus when unread > 0. `markRead` is skipped for public channels I haven't joined (no ConversationMember row to update).
- Compact rows show a hover timestamp in the 36px gutter instead of a 20px avatar (§7.4 says compact = no avatar/name; §7.5's "20px avatars in compact rows" read as the gutter slot).
- Join-channel banner lives inside ChannelHeader (purple strip under the title row); the composer is hidden entirely for public non-members.
- Pin/saved state isn't in MessageSerializer, so ConversationView owns it: pins fetched per conversation, saved ids seeded per workspace from the saved endpoint; toggles refresh/patch those local sets.
- Pin toggle re-fetches the pins list after POST/DELETE rather than trusting response shape.
- Topic editing: Enter saves, Esc/blur cancels; only members of channels get the affordance.
- Delete uses `window.confirm`; deleted messages stay in place as italic gray "This message was deleted".
- Threads: replies list has no day dividers but does compact-group; own thread replies always have the panel open, and `fetchReplies` marks fetched ids as counted so WS races can't double-count.
- `leave()` / `member.left`(me) removes private/group_dm conversations from `items` (no longer visible); public channels just flip `is_member`. ConversationView redirects to `/w/<id>` if the active conversation disappears.
- MembersPanel refetches its list whenever `member_count` changes (driven by `member.joined`/`member.left` in the conversations store).
- ReactionPicker: 48 static emoji with keyword names, searchable, also reused as the composer emoji picker (inserts at cursor).
- Mention autocomplete triggers on `@` at start/after whitespace, filters `workspaces.members` by username/display_name, max 8, ↑↓/Enter/Tab/click to pick, Esc closes; Enter-send is suppressed while it's open (and during IME composition).

## Integration points / risks

- Imports from fe-core (per contract): `@/stores/auth` (`user`), `@/stores/workspaces` (`members`, `membersByUsername`, `myRole`), `@/stores/realtime` (`sendTyping`, `subscribe`, `isOnline`, `typingUsers`), `@/components/common/UserAvatar.vue` (`user`, `size`), `@/components/common/PresenceDot.vue` (`online`).
- `realtime.typingUsers(convId)` is consumed defensively: entries may be `{user, at}` or bare UserLite.
- fe-core's realtime store must dispatch every event to `conversations.handleRealtimeEvent` and `messages.handleRealtimeEvent`; both ignore unknown types.
- `conversations.byId` map-vs-function form (above) is the only contract shape I had to guess.
- Message rows assume `sender` may be null (deleted users render as "Former member").
- Could not run `npm run build` (no node_modules; installs are out of scope) — all `<script setup>` blocks and stores pass `node --check`.
