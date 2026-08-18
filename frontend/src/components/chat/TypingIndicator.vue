<script setup>
import { computed } from "vue";

import { userName } from "@/components/chat/utils";
import { useRealtimeStore } from "@/stores/realtime";

const props = defineProps({
  conversationId: { type: Number, required: true },
});

const realtime = useRealtimeStore();

const label = computed(() => {
  const entries = realtime.typingUsers(props.conversationId) || [];
  const names = entries.map((entry) => userName(entry.user || entry));
  if (!names.length) return "";
  if (names.length === 1) return `${names[0]} is typing…`;
  if (names.length === 2) return `${names[0]} and ${names[1]} are typing…`;
  return "Several people are typing…";
});
</script>

<template>
  <div class="h-5 shrink-0 px-5 text-xs italic text-gray-500">
    <span v-if="label">{{ label }}</span>
  </div>
</template>
