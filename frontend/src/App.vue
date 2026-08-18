<script setup>
import { watchEffect } from "vue";

import { useConversationsStore } from "@/stores/conversations";
import { useNotificationsStore } from "@/stores/notifications";

const conversations = useConversationsStore();
const notifications = useNotificationsStore();

// "(N) Banter" drives the browser tab badge and the desktop app's
// taskbar flash / tray tooltip (desktop/src/main.js parses the title).
watchEffect(() => {
  const count = (conversations.totalUnread || 0) + (notifications.unreadCount || 0);
  document.title = count > 0 ? `(${count}) Banter` : "Banter";
});
</script>

<template>
  <RouterView />
</template>
