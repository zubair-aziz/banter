import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { api } from "@/lib/api";
import { useAuthStore } from "@/stores/auth";

export const useConversationsStore = defineStore("conversations", () => {
  const items = ref([]);
  const activeId = ref(null);
  const workspaceId = ref(null);

  const byId = computed(() => {
    const map = {};
    for (const conversation of items.value) map[conversation.id] = conversation;
    return map;
  });

  const channels = computed(() =>
    items.value
      .filter((c) => c.type === "public" || c.type === "private")
      .slice()
      .sort((a, b) => a.name.localeCompare(b.name))
  );

  const dms = computed(() =>
    items.value
      .filter((c) => c.type === "dm" || c.type === "group_dm")
      .slice()
      .sort(
        (a, b) =>
          new Date(b.last_message_at || b.created_at || 0) -
          new Date(a.last_message_at || a.created_at || 0)
      )
  );

  const totalUnread = computed(() =>
    items.value.reduce((sum, c) => sum + (c.unread_count || 0), 0)
  );

  function myId() {
    return useAuthStore().user?.id ?? null;
  }

  function upsert(conversation) {
    const existing = items.value.find((c) => c.id === conversation.id);
    if (existing) {
      Object.assign(existing, conversation);
      return existing;
    }
    items.value.push(conversation);
    return conversation;
  }

  async function fetch(wsId) {
    workspaceId.value = wsId;
    const { data } = await api.get(`/workspaces/${wsId}/conversations/`);
    items.value = data;
  }

  async function ensure(id) {
    if (byId.value[id]) return byId.value[id];
    const { data } = await api.get(`/conversations/${id}/`);
    if (data.workspace_id === workspaceId.value || workspaceId.value === null) {
      return upsert(data);
    }
    return data;
  }

  async function createChannel({ name, type, description }) {
    const { data } = await api.post(`/workspaces/${workspaceId.value}/conversations/`, {
      name,
      type,
      description: description || "",
    });
    return upsert(data);
  }

  async function openDm(userIds) {
    const { data } = await api.post(`/workspaces/${workspaceId.value}/dms/`, {
      user_ids: userIds,
    });
    return upsert(data);
  }

  async function join(id) {
    await api.post(`/conversations/${id}/join/`);
    const conversation = byId.value[id];
    if (conversation && !conversation.is_member) {
      conversation.is_member = true;
      conversation.member_count = (conversation.member_count || 0) + 1;
    }
  }

  async function leave(id) {
    await api.post(`/conversations/${id}/leave/`);
    const conversation = byId.value[id];
    if (!conversation) return;
    if (conversation.type === "private" || conversation.type === "group_dm") {
      items.value = items.value.filter((c) => c.id !== id);
      return;
    }
    if (conversation.is_member) {
      conversation.is_member = false;
      conversation.member_count = Math.max(0, (conversation.member_count || 1) - 1);
      conversation.unread_count = 0;
    }
  }

  async function update(id, patch) {
    const { data } = await api.patch(`/conversations/${id}/`, patch);
    return upsert(data);
  }

  async function addMembers(id, userIds) {
    await api.post(`/conversations/${id}/members/`, { user_ids: userIds });
  }

  async function markRead(id) {
    const conversation = byId.value[id];
    if (conversation) conversation.unread_count = 0;
    try {
      await api.post(`/conversations/${id}/read/`);
    } catch {
      // Non-fatal: unread state will resync on next fetch.
    }
  }

  function handleRealtimeEvent(event) {
    switch (event.type) {
      case "conversation.created": {
        const conversation = event.conversation;
        if (!conversation) return;
        if (workspaceId.value && conversation.workspace_id !== workspaceId.value) return;
        if (!byId.value[conversation.id]) items.value.push(conversation);
        break;
      }
      case "conversation.updated": {
        const conversation = event.conversation;
        if (!conversation) return;
        if (workspaceId.value && conversation.workspace_id !== workspaceId.value) return;
        upsert(conversation);
        break;
      }
      case "member.joined": {
        const conversation = byId.value[event.conversation_id];
        if (!conversation) {
          if (event.user?.id === myId()) ensure(event.conversation_id).catch(() => {});
          return;
        }
        if (event.user?.id === myId()) {
          if (!conversation.is_member) {
            conversation.is_member = true;
            conversation.member_count = (conversation.member_count || 0) + 1;
          }
        } else {
          conversation.member_count = (conversation.member_count || 0) + 1;
        }
        break;
      }
      case "member.left": {
        const conversation = byId.value[event.conversation_id];
        if (!conversation) return;
        if (event.user_id === myId()) {
          if (conversation.type === "private" || conversation.type === "group_dm") {
            items.value = items.value.filter((c) => c.id !== conversation.id);
            return;
          }
          if (conversation.is_member) {
            conversation.is_member = false;
            conversation.member_count = Math.max(0, (conversation.member_count || 1) - 1);
            conversation.unread_count = 0;
          }
        } else {
          conversation.member_count = Math.max(0, (conversation.member_count || 1) - 1);
        }
        break;
      }
      case "message.created": {
        const message = event.message;
        if (!message) return;
        const conversation = byId.value[message.conversation_id];
        if (!conversation) return;
        if (message.parent_id === null || message.parent_id === undefined) {
          conversation.last_message_at = message.created_at;
          const own = message.sender?.id === myId();
          const active =
            conversation.id === activeId.value && document.hasFocus();
          if (!own && !active && conversation.is_member) {
            conversation.unread_count = (conversation.unread_count || 0) + 1;
          }
        }
        break;
      }
      case "read.updated": {
        const conversation = byId.value[event.conversation_id];
        if (conversation) conversation.unread_count = 0;
        break;
      }
      default:
        break;
    }
  }

  return {
    items,
    activeId,
    workspaceId,
    byId,
    channels,
    dms,
    totalUnread,
    fetch,
    ensure,
    createChannel,
    openDm,
    join,
    leave,
    update,
    addMembers,
    markRead,
    handleRealtimeEvent,
  };
});
