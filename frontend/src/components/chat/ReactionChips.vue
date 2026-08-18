<script setup>
import { useAuthStore } from "@/stores/auth";
import { userName } from "@/components/chat/utils";

defineProps({
  reactions: { type: Array, required: true },
});
const emit = defineEmits(["toggle"]);

const auth = useAuthStore();

function isMine(reaction) {
  return reaction.users.some((u) => u.id === auth.user?.id);
}

function tooltip(reaction) {
  const names = reaction.users.map((u) => userName(u)).join(", ");
  return `${names} reacted with ${reaction.emoji}`;
}
</script>

<template>
  <div class="mt-1 flex flex-wrap items-center gap-1">
    <button
      v-for="reaction in reactions"
      :key="reaction.emoji"
      type="button"
      :title="tooltip(reaction)"
      class="flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs transition-colors"
      :class="
        isMine(reaction)
          ? 'border-banter-accent bg-purple-50 text-banter-accent'
          : 'border-gray-200 bg-gray-50 text-gray-600 hover:border-gray-300 hover:bg-white'
      "
      @click="emit('toggle', reaction.emoji)"
    >
      <span class="leading-none">{{ reaction.emoji }}</span>
      <span class="font-semibold">{{ reaction.count }}</span>
    </button>
  </div>
</template>
