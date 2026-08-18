import { defineStore } from "pinia";
import { ref } from "vue";

import { api } from "@/lib/api";

export const useMessagesStore = defineStore("messages", () => {
  // conversationId -> { items (oldest -> newest), hasMore, loading, loaded }
  const byConversation = ref({});
  // { parentId, conversationId, parent, replies, loading } | null
  const activeThread = ref(null);

  // Reply ids whose parent reply_count we already bumped locally (dedupes the
  // REST response against the websocket echo of the same message).
  const countedReplyIds = new Set();

  function entry(conversationId) {
    if (!byConversation.value[conversationId]) {
      byConversation.value[conversationId] = {
        items: [],
        hasMore: false,
        loading: false,
        loaded: false,
      };
    }
    return byConversation.value[conversationId];
  }

  function forEachCopy(messageId, fn) {
    for (const e of Object.values(byConversation.value)) {
      const found = e.items.find((m) => m.id === messageId);
      if (found) fn(found);
    }
    const thread = activeThread.value;
    if (thread) {
      if (thread.parent && thread.parent.id === messageId) fn(thread.parent);
      const reply = thread.replies.find((m) => m.id === messageId);
      if (reply) fn(reply);
    }
  }

  function replaceCopies(message) {
    forEachCopy(message.id, (copy) => Object.assign(copy, message));
  }

  function applyIncoming(message) {
    if (message.parent_id === null || message.parent_id === undefined) {
      const e = byConversation.value[message.conversation_id];
      if (e && e.loaded && !e.items.some((m) => m.id === message.id)) {
        e.items.push(message);
      }
      return;
    }
    const thread = activeThread.value;
    if (
      thread &&
      thread.parentId === message.parent_id &&
      !thread.replies.some((m) => m.id === message.id)
    ) {
      thread.replies.push(message);
    }
    if (!countedReplyIds.has(message.id)) {
      countedReplyIds.add(message.id);
      forEachCopy(message.parent_id, (parent) => {
        parent.reply_count = (parent.reply_count || 0) + 1;
        parent.last_reply_at = message.created_at;
      });
    }
  }

  function markDeleted(messageId, parentId) {
    let wasDeleted = null;
    forEachCopy(messageId, (copy) => {
      if (wasDeleted === null) wasDeleted = copy.is_deleted;
    });
    let resolvedParentId = parentId ?? null;
    forEachCopy(messageId, (copy) => {
      if (resolvedParentId === null && copy.parent_id) resolvedParentId = copy.parent_id;
      copy.is_deleted = true;
      copy.content = "";
    });
    if (wasDeleted === false && resolvedParentId) {
      forEachCopy(resolvedParentId, (parent) => {
        parent.reply_count = Math.max(0, (parent.reply_count || 1) - 1);
      });
    }
  }

  async function fetchInitial(conversationId) {
    const e = entry(conversationId);
    if (e.loading) return;
    e.loading = true;
    try {
      const { data } = await api.get(`/conversations/${conversationId}/messages/`, {
        params: { limit: 50 },
      });
      e.items = data.results.slice().reverse();
      e.hasMore = data.has_more;
      e.loaded = true;
    } finally {
      e.loading = false;
    }
  }

  async function fetchOlder(conversationId) {
    const e = entry(conversationId);
    if (e.loading || !e.hasMore || !e.items.length) return;
    e.loading = true;
    try {
      const { data } = await api.get(`/conversations/${conversationId}/messages/`, {
        params: { limit: 50, before: e.items[0].id },
      });
      const older = data.results.slice().reverse();
      const known = new Set(e.items.map((m) => m.id));
      e.items.unshift(...older.filter((m) => !known.has(m.id)));
      e.hasMore = data.has_more;
    } finally {
      e.loading = false;
    }
  }

  async function send(conversationId, { content, parentId, attachmentIds } = {}) {
    const body = { content: (content || "").trim() };
    if (parentId) body.parent_id = parentId;
    if (attachmentIds?.length) body.attachment_ids = attachmentIds;
    const { data } = await api.post(`/conversations/${conversationId}/messages/`, body);
    applyIncoming(data);
    return data;
  }

  async function edit(id, content) {
    const { data } = await api.patch(`/messages/${id}/`, { content });
    replaceCopies(data);
    return data;
  }

  async function remove(id) {
    await api.delete(`/messages/${id}/`);
    markDeleted(id, null);
  }

  async function toggleReaction(messageId, emoji) {
    const { data } = await api.post(`/messages/${messageId}/reactions/`, { emoji });
    forEachCopy(data.message_id, (copy) => {
      copy.reactions = data.reactions;
    });
    return data;
  }

  async function openThread(message) {
    activeThread.value = {
      parentId: message.id,
      conversationId: message.conversation_id,
      parent: { ...message },
      replies: [],
      loading: true,
    };
    await fetchReplies(message.id);
  }

  function closeThread() {
    activeThread.value = null;
  }

  async function fetchReplies(parentId) {
    try {
      const { data } = await api.get(`/messages/${parentId}/replies/`);
      replaceCopies(data.parent);
      const thread = activeThread.value;
      if (thread && thread.parentId === parentId) {
        thread.parent = data.parent;
        thread.replies = data.results;
        for (const reply of data.results) countedReplyIds.add(reply.id);
        thread.loading = false;
      }
      return data;
    } finally {
      const thread = activeThread.value;
      if (thread && thread.parentId === parentId) thread.loading = false;
    }
  }

  async function upload(file) {
    const form = new FormData();
    form.append("file", file);
    const { data } = await api.post("/uploads/", form);
    return data;
  }

  function handleRealtimeEvent(event) {
    switch (event.type) {
      case "message.created":
        if (event.message) applyIncoming(event.message);
        break;
      case "message.updated":
        if (event.message) replaceCopies(event.message);
        break;
      case "message.deleted":
        markDeleted(event.message_id, event.parent_id ?? null);
        break;
      case "reaction.updated":
        forEachCopy(event.message_id, (copy) => {
          copy.reactions = event.reactions;
        });
        break;
      default:
        break;
    }
  }

  return {
    byConversation,
    activeThread,
    entry,
    fetchInitial,
    fetchOlder,
    send,
    edit,
    remove,
    toggleReaction,
    openThread,
    closeThread,
    fetchReplies,
    upload,
    handleRealtimeEvent,
  };
});
