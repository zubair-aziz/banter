<script setup>
import { computed, onBeforeUnmount, onMounted, provide, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import ChannelHeader from "@/components/chat/ChannelHeader.vue";
import MembersPanel from "@/components/chat/MembersPanel.vue";
import MessageComposer from "@/components/chat/MessageComposer.vue";
import MessageList from "@/components/chat/MessageList.vue";
import ThreadPanel from "@/components/chat/ThreadPanel.vue";
import TypingIndicator from "@/components/chat/TypingIndicator.vue";
import { conversationTitle } from "@/components/chat/utils";
import { api } from "@/lib/api";
import { useConversationsStore } from "@/stores/conversations";
import { useMessagesStore } from "@/stores/messages";
import { useRealtimeStore } from "@/stores/realtime";

const route = useRoute();
const router = useRouter();
const conversations = useConversationsStore();
const messages = useMessagesStore();
const realtime = useRealtimeStore();

const conversationId = computed(() => Number(route.params.conversationId));
const workspaceId = computed(() => Number(route.params.workspaceId));
const conversation = computed(() => conversations.byId[conversationId.value] || null);

const showMembers = ref(false);
const notFound = ref(false);

const canPost = computed(() => !!conversation.value?.is_member);
const composerPlaceholder = computed(() => {
  const c = conversation.value;
  if (!c) return "Message";
  if (c.type === "public" || c.type === "private") return `Message #${c.name}`;
  return `Message ${conversationTitle(c)}`;
});

// --- pins ---
const pins = ref([]);
const pinnedIds = computed(() => new Set(pins.value.map((p) => p.message?.id)));

async function loadPins() {
  const id = conversationId.value;
  try {
    const { data } = await api.get(`/conversations/${id}/pins/`);
    if (id === conversationId.value) pins.value = data;
  } catch {
    if (id === conversationId.value) pins.value = [];
  }
}

async function togglePin(message) {
  const id = conversationId.value;
  try {
    if (pinnedIds.value.has(message.id)) {
      await api.delete(`/conversations/${id}/pins/${message.id}/`);
    } else {
      await api.post(`/conversations/${id}/pins/`, { message_id: message.id });
    }
  } finally {
    loadPins();
  }
}

// --- saved items ---
const savedIds = ref(new Set());

async function loadSaved() {
  const wsId = workspaceId.value;
  if (!wsId) return;
  try {
    const { data } = await api.get(`/workspaces/${wsId}/saved/`);
    if (wsId === workspaceId.value) savedIds.value = new Set(data.map((m) => m.id));
  } catch {
    savedIds.value = new Set();
  }
}

async function toggleSave(message) {
  const { data } = await api.post(`/messages/${message.id}/save/`);
  const next = new Set(savedIds.value);
  if (data.saved) next.add(message.id);
  else next.delete(message.id);
  savedIds.value = next;
}

provide("banterChat", { pinnedIds, savedIds, togglePin, toggleSave });

// --- lifecycle per conversation ---
watch(
  conversationId,
  async (id) => {
    if (!id) return;
    notFound.value = false;
    showMembers.value = false;
    messages.closeThread();
    conversations.activeId = id;
    try {
      await conversations.ensure(id);
    } catch {
      notFound.value = true;
      return;
    }
    messages.fetchInitial(id);
    realtime.subscribe(id);
    if (conversations.byId[id]?.is_member) conversations.markRead(id);
    loadPins();
  },
  { immediate: true }
);

watch(workspaceId, loadSaved, { immediate: true });

// If the active conversation disappears (e.g. I left a private channel from
// another device), fall back to the workspace home.
watch(conversation, (value, oldValue) => {
  if (!value && oldValue && oldValue.id === conversationId.value) {
    router.push(`/w/${workspaceId.value}`);
  }
});

// Mark read when new messages arrive while this conversation is focused.
const lastMessageId = computed(() => {
  const items = messages.byConversation[conversationId.value]?.items;
  return items?.length ? items[items.length - 1].id : null;
});

watch(lastMessageId, (value, oldValue) => {
  if (
    value &&
    oldValue &&
    value !== oldValue &&
    document.hasFocus() &&
    conversation.value?.is_member
  ) {
    conversations.markRead(conversationId.value);
  }
});

function onWindowFocus() {
  const c = conversation.value;
  if (c?.is_member && c.unread_count > 0) conversations.markRead(c.id);
}

onMounted(() => window.addEventListener("focus", onWindowFocus));
onBeforeUnmount(() => {
  window.removeEventListener("focus", onWindowFocus);
  conversations.activeId = null;
  messages.closeThread();
});
</script>

<template>
  <div class="relative flex h-full min-h-0 bg-white">
    <div v-if="notFound" class="flex flex-1 items-center justify-center">
      <div class="text-center">
        <p class="text-lg font-bold text-gray-900">Conversation not found</p>
        <p class="mt-1 text-sm text-gray-500">
          It may have been deleted, or you don't have access to it.
        </p>
      </div>
    </div>

    <template v-else>
      <div class="flex min-w-0 flex-1 flex-col">
        <ChannelHeader
          v-if="conversation"
          :conversation="conversation"
          :pins="pins"
          @toggle-members="showMembers = !showMembers"
          @unpin="togglePin"
        />
        <div v-else class="h-[53px] shrink-0 animate-pulse border-b border-gray-200"></div>

        <MessageList :conversation-id="conversationId" />
        <TypingIndicator :conversation-id="conversationId" />

        <div class="shrink-0 px-5 pb-4 pt-1">
          <MessageComposer
            v-if="canPost"
            :conversation-id="conversationId"
            :placeholder="composerPlaceholder"
          />
        </div>
      </div>

      <ThreadPanel v-if="messages.activeThread" />

      <MembersPanel
        v-if="showMembers && conversation"
        :conversation="conversation"
        @close="showMembers = false"
      />
    </template>
  </div>
</template>
