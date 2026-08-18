<script setup>
import { Loader2 } from "lucide-vue-next";
import { computed, nextTick, ref, watch } from "vue";

import MessageItem from "@/components/chat/MessageItem.vue";
import { conversationTitle, dayKey, dayLabel } from "@/components/chat/utils";
import { useAuthStore } from "@/stores/auth";
import { useConversationsStore } from "@/stores/conversations";
import { useMessagesStore } from "@/stores/messages";

const COMPACT_WINDOW_MS = 5 * 60 * 1000;

const props = defineProps({
  conversationId: { type: Number, required: true },
});

const auth = useAuthStore();
const conversations = useConversationsStore();
const messages = useMessagesStore();

const containerRef = ref(null);
const atBottom = ref(true);

const entry = computed(() => messages.byConversation[props.conversationId] || null);
const items = computed(() => entry.value?.items || []);
const conversation = computed(() => conversations.byId[props.conversationId] || null);

const beginningLabel = computed(() => {
  const c = conversation.value;
  if (!c) return "This is the very beginning of the conversation.";
  if (c.type === "public" || c.type === "private") {
    return `This is the very beginning of #${c.name}.`;
  }
  return `This is the very beginning of your conversation with ${conversationTitle(c)}.`;
});

const rows = computed(() => {
  const out = [];
  let prev = null;
  for (const message of items.value) {
    const key = dayKey(message.created_at);
    if (!prev || dayKey(prev.created_at) !== key) {
      out.push({ kind: "day", key: `day-${key}`, label: dayLabel(message.created_at) });
      prev = null;
    }
    const compact =
      !!prev &&
      !!prev.sender &&
      !!message.sender &&
      prev.sender.id === message.sender.id &&
      new Date(message.created_at) - new Date(prev.created_at) < COMPACT_WINDOW_MS;
    out.push({ kind: "message", key: `m-${message.id}`, message, compact });
    prev = message;
  }
  return out;
});

function scrollToBottom() {
  const el = containerRef.value;
  if (el) el.scrollTop = el.scrollHeight;
}

function onScroll() {
  const el = containerRef.value;
  if (!el) return;
  atBottom.value = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
  if (el.scrollTop < 60) loadOlder();
}

async function loadOlder() {
  const e = entry.value;
  const el = containerRef.value;
  if (!e || !el || e.loading || !e.hasMore || !e.items.length) return;
  const prevHeight = el.scrollHeight;
  const prevTop = el.scrollTop;
  await messages.fetchOlder(props.conversationId);
  await nextTick();
  el.scrollTop = prevTop + (el.scrollHeight - prevHeight);
}

// Jump to the bottom once the initial page for a conversation is in.
watch(
  () => [props.conversationId, entry.value?.loaded],
  async ([, loaded], [oldId] = []) => {
    if (props.conversationId !== oldId) atBottom.value = true;
    if (loaded) {
      await nextTick();
      if (atBottom.value) scrollToBottom();
    }
  },
  { immediate: true }
);

// Stick to the bottom on appended messages (always for my own sends).
watch(
  () => items.value.length,
  async (length, oldLength) => {
    if (length <= (oldLength || 0)) return;
    const last = items.value[items.value.length - 1];
    const own = last?.sender?.id === auth.user?.id;
    if (atBottom.value || own) {
      await nextTick();
      scrollToBottom();
    }
  }
);
</script>

<template>
  <div
    ref="containerRef"
    class="min-h-0 flex-1 overflow-y-auto py-2"
    @scroll.passive="onScroll"
  >
    <div
      v-if="entry?.loading && items.length"
      class="flex items-center justify-center gap-2 py-2 text-xs text-gray-500"
    >
      <Loader2 :size="14" class="animate-spin" /> Loading older messages…
    </div>

    <div v-if="entry?.loaded && !entry.hasMore" class="px-5 pb-2 pt-4">
      <p class="text-sm font-medium text-gray-600">{{ beginningLabel }}</p>
    </div>

    <template v-for="row in rows" :key="row.key">
      <div v-if="row.kind === 'day'" class="relative my-2 flex items-center px-5">
        <div class="h-px flex-1 bg-gray-200"></div>
        <span
          class="mx-2 rounded-full border border-gray-200 bg-white px-3 py-0.5 text-xs font-semibold text-gray-700"
        >
          {{ row.label }}
        </span>
        <div class="h-px flex-1 bg-gray-200"></div>
      </div>
      <MessageItem v-else :message="row.message" :compact="row.compact" />
    </template>

    <div
      v-if="entry?.loaded && !items.length"
      class="flex items-center justify-center py-10 text-sm text-gray-400"
    >
      No messages yet — say hello!
    </div>

    <div
      v-if="!entry || (entry.loading && !items.length)"
      class="flex items-center justify-center gap-2 py-16 text-sm text-gray-400"
    >
      <Loader2 :size="16" class="animate-spin" /> Loading messages…
    </div>
  </div>
</template>
