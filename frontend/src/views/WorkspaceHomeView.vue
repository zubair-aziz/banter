<script setup>
import { Loader2 } from "lucide-vue-next";
import { watchEffect } from "vue";
import { useRoute, useRouter } from "vue-router";

import { useConversationsStore } from "@/stores/conversations";

const route = useRoute();
const router = useRouter();
const conversations = useConversationsStore();

watchEffect(() => {
  if (route.name !== "workspace-home") return;
  const workspaceId = Number(route.params.workspaceId);
  const channels = conversations.items.filter(
    (c) =>
      c.workspace_id === workspaceId &&
      (c.type === "public" || c.type === "private")
  );
  if (!channels.length) return;
  const target =
    channels.find((c) => c.name === "general" && c.is_member) ||
    channels.find((c) => c.is_member) ||
    channels.find((c) => c.name === "general") ||
    channels[0];
  router.replace({
    name: "conversation",
    params: { workspaceId, conversationId: target.id },
  });
});
</script>

<template>
  <div class="flex h-full flex-1 items-center justify-center text-gray-300">
    <Loader2 class="h-6 w-6 animate-spin" />
  </div>
</template>
