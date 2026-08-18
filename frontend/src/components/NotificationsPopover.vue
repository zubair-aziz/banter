<script setup>
import { formatDistanceToNow } from "date-fns";
import { CheckCheck, Inbox } from "lucide-vue-next";
import { useRouter } from "vue-router";

import UserAvatar from "@/components/common/UserAvatar.vue";
import { useConversationsStore } from "@/stores/conversations";
import { useNotificationsStore } from "@/stores/notifications";

const emit = defineEmits(["close"]);

const router = useRouter();
const conversations = useConversationsStore();
const notifications = useNotificationsStore();

function conversationName(notification) {
  const conv = conversations.items.find(
    (c) => c.id === notification.conversation_id
  );
  if (!conv) return "a conversation";
  if (conv.type === "dm" || conv.type === "group_dm") {
    return "a direct message";
  }
  return `#${conv.name}`;
}

function actorName(notification) {
  return (
    notification.actor?.display_name ||
    notification.actor?.username ||
    "Someone"
  );
}

function verbLine(notification) {
  switch (notification.type) {
    case "mention":
      return `mentioned you in ${conversationName(notification)}`;
    case "thread_reply":
      return "replied in a thread";
    case "channel_added":
      return `added you to ${conversationName(notification)}`;
    default:
      return "sent you a notification";
  }
}

function relativeTime(notification) {
  return formatDistanceToNow(new Date(notification.created_at), {
    addSuffix: true,
  });
}

function open(notification) {
  if (!notification.is_read) notifications.markRead(notification.id);
  emit("close");
  if (notification.conversation_id) {
    router.push({
      name: "conversation",
      params: {
        workspaceId: notification.workspace_id,
        conversationId: notification.conversation_id,
      },
    });
  }
}
</script>

<template>
  <div>
    <div class="fixed inset-0 z-40" @click="emit('close')"></div>
    <div
      class="absolute left-0 top-full z-50 mt-2 flex w-96 max-w-[90vw] flex-col overflow-hidden rounded-xl border border-gray-200 bg-white text-gray-900 shadow-2xl"
    >
      <div
        class="flex shrink-0 items-center justify-between border-b border-gray-100 px-4 py-2.5"
      >
        <h3 class="text-sm font-bold">Notifications</h3>
        <button
          v-if="notifications.unreadCount"
          type="button"
          class="flex items-center gap-1 text-xs font-medium text-banter-accent hover:underline"
          @click="notifications.markAllRead()"
        >
          <CheckCheck class="h-3.5 w-3.5" /> Mark all read
        </button>
      </div>

      <div
        v-if="!notifications.items.length"
        class="flex flex-col items-center gap-2 px-4 py-10 text-gray-400"
      >
        <Inbox class="h-8 w-8" />
        <p class="text-sm">You're all caught up.</p>
      </div>

      <div v-else class="max-h-96 divide-y divide-gray-50 overflow-y-auto">
        <button
          v-for="notification in notifications.items"
          :key="notification.id"
          type="button"
          class="flex w-full items-start gap-3 px-4 py-2.5 text-left hover:bg-gray-50"
          :class="!notification.is_read && 'bg-violet-50 hover:bg-violet-100'"
          @click="open(notification)"
        >
          <UserAvatar :user="notification.actor" :size="28" class="mt-0.5" />
          <span class="min-w-0 flex-1">
            <span class="block text-sm leading-snug">
              <strong class="font-semibold">{{ actorName(notification) }}</strong>
              {{ verbLine(notification) }}
            </span>
            <span
              v-if="notification.message_preview"
              class="mt-0.5 block truncate text-[13px] text-gray-500"
            >
              {{ notification.message_preview }}
            </span>
            <span class="mt-0.5 block text-xs text-gray-400">
              {{ relativeTime(notification) }}
            </span>
          </span>
          <span
            v-if="!notification.is_read"
            class="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-banter-accent"
          ></span>
        </button>
      </div>
    </div>
  </div>
</template>
