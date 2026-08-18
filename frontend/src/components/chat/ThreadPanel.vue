<script setup>
import { Loader2, X } from "lucide-vue-next";
import { computed, nextTick, ref, watch } from "vue";

import MessageComposer from "@/components/chat/MessageComposer.vue";
import MessageItem from "@/components/chat/MessageItem.vue";
import { conversationTitle } from "@/components/chat/utils";
import { useConversationsStore } from "@/stores/conversations";
import { useMessagesStore } from "@/stores/messages";

const COMPACT_WINDOW_MS = 5 * 60 * 1000;

const conversations = useConversationsStore();
const messages = useMessagesStore();

const bodyRef = ref(null);

const thread = computed(() => messages.activeThread);
const conversation = computed(() =>
  thread.value ? conversations.byId[thread.value.conversationId] || null : null
);

const contextLabel = computed(() => {
  const c = conversation.value;
  if (!c) return "";
  if (c.type === "public" || c.type === "private") return `#${c.name}`;
  return conversationTitle(c);
});

const replyRows = computed(() => {
  const out = [];
  let prev = null;
  for (const reply of thread.value?.replies || []) {
    const compact =
      !!prev &&
      !!prev.sender &&
      !!reply.sender &&
      prev.sender.id === reply.sender.id &&
      new Date(reply.created_at) - new Date(prev.created_at) < COMPACT_WINDOW_MS;
    out.push({ message: reply, compact });
    prev = reply;
  }
  return out;
});

const replyCount = computed(
  () => thread.value?.parent?.reply_count ?? thread.value?.replies.length ?? 0
);

function scrollToBottom() {
  const el = bodyRef.value;
  if (el) el.scrollTop = el.scrollHeight;
}

watch(
  () => thread.value?.replies.length,
  async (length, oldLength) => {
    if (length && length !== oldLength) {
      await nextTick();
      scrollToBottom();
    }
  }
);
</script>

<template>
  <aside
    v-if="thread"
    class="flex w-96 shrink-0 flex-col border-l border-gray-200 bg-white"
  >
    <header class="flex items-center justify-between border-b border-gray-200 px-4 py-3">
      <div class="min-w-0">
        <h2 class="text-[15px] font-bold text-gray-900">Thread</h2>
        <p class="truncate text-xs text-gray-500">{{ contextLabel }}</p>
      </div>
      <button
        type="button"
        title="Close thread"
        class="flex h-8 w-8 items-center justify-center rounded-lg text-gray-500 hover:bg-gray-100 hover:text-gray-800"
        @click="messages.closeThread()"
      >
        <X :size="18" />
      </button>
    </header>

    <div ref="bodyRef" class="min-h-0 flex-1 overflow-y-auto py-2">
      <MessageItem v-if="thread.parent" :message="thread.parent" in-thread />

      <div class="my-1 flex items-center gap-2 px-5">
        <span class="text-xs font-semibold text-gray-500">
          {{ replyCount }} {{ replyCount === 1 ? "reply" : "replies" }}
        </span>
        <div class="h-px flex-1 bg-gray-200"></div>
      </div>

      <div
        v-if="thread.loading"
        class="flex items-center justify-center gap-2 py-4 text-xs text-gray-500"
      >
        <Loader2 :size="14" class="animate-spin" /> Loading replies…
      </div>

      <MessageItem
        v-for="row in replyRows"
        :key="row.message.id"
        :message="row.message"
        :compact="row.compact"
        in-thread
      />
    </div>

    <div class="border-t border-gray-200 p-3">
      <MessageComposer
        :conversation-id="thread.conversationId"
        :parent-id="thread.parentId"
        placeholder="Reply…"
      />
    </div>
  </aside>
</template>
