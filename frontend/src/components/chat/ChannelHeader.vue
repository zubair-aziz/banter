<script setup>
import { Hash, Lock, Pin, Users, X } from "lucide-vue-next";
import { computed, nextTick, ref } from "vue";

import {
  conversationTitle,
  formatTime,
  useClickOutside,
  userName,
} from "@/components/chat/utils";
import PresenceDot from "@/components/common/PresenceDot.vue";
import { useConversationsStore } from "@/stores/conversations";
import { useRealtimeStore } from "@/stores/realtime";

const props = defineProps({
  conversation: { type: Object, required: true },
  pins: { type: Array, default: () => [] },
});
const emit = defineEmits(["toggle-members", "unpin"]);

const conversations = useConversationsStore();
const realtime = useRealtimeStore();

const isChannel = computed(() =>
  ["public", "private"].includes(props.conversation.type)
);
const isDm = computed(() => props.conversation.type === "dm");
const title = computed(() => conversationTitle(props.conversation));
const dmPartner = computed(() =>
  isDm.value ? (props.conversation.other_users || [])[0] || null : null
);
const showJoinBanner = computed(
  () => props.conversation.type === "public" && !props.conversation.is_member
);

// --- topic inline editing ---
const editingTopic = ref(false);
const topicDraft = ref("");
const topicInputRef = ref(null);
const savingTopic = ref(false);

async function startTopicEdit() {
  if (!isChannel.value || !props.conversation.is_member) return;
  topicDraft.value = props.conversation.topic || "";
  editingTopic.value = true;
  await nextTick();
  topicInputRef.value?.focus();
}

function cancelTopicEdit() {
  editingTopic.value = false;
  topicDraft.value = "";
}

async function saveTopic() {
  if (savingTopic.value) return;
  const topic = topicDraft.value.trim();
  if (topic === (props.conversation.topic || "")) {
    cancelTopicEdit();
    return;
  }
  savingTopic.value = true;
  try {
    await conversations.update(props.conversation.id, { topic });
    cancelTopicEdit();
  } finally {
    savingTopic.value = false;
  }
}

// --- pins popover ---
const pinsOpen = ref(false);
const pinsWrapRef = ref(null);
useClickOutside(pinsWrapRef, () => (pinsOpen.value = false));

function pinSnippet(message) {
  if (!message || message.is_deleted) return "This message was deleted";
  if (message.content) {
    return message.content.length > 140
      ? `${message.content.slice(0, 140)}…`
      : message.content;
  }
  const count = message.attachments?.length || 0;
  return count ? `${count} ${count === 1 ? "attachment" : "attachments"}` : "";
}

// --- join ---
const joining = ref(false);

async function joinChannel() {
  if (joining.value) return;
  joining.value = true;
  try {
    await conversations.join(props.conversation.id);
    conversations.markRead(props.conversation.id);
  } finally {
    joining.value = false;
  }
}
</script>

<template>
  <header class="shrink-0 border-b border-gray-200 bg-white">
    <div class="flex items-center gap-3 px-5 py-2.5">
      <!-- Title -->
      <div class="flex min-w-0 items-center gap-1.5">
        <template v-if="isChannel">
          <Lock v-if="conversation.type === 'private'" :size="17" class="shrink-0 text-gray-500" />
          <Hash v-else :size="17" class="shrink-0 text-gray-500" />
          <h1 class="truncate text-[17px] font-bold text-gray-900">{{ conversation.name }}</h1>
        </template>
        <template v-else>
          <h1 class="truncate text-[17px] font-bold text-gray-900">{{ title }}</h1>
          <PresenceDot v-if="dmPartner" :online="realtime.isOnline(dmPartner.id)" />
        </template>
      </div>

      <!-- Topic -->
      <div v-if="isChannel" class="min-w-0 flex-1 border-l border-gray-200 pl-3">
        <input
          v-if="editingTopic"
          ref="topicInputRef"
          v-model="topicDraft"
          type="text"
          maxlength="250"
          placeholder="Add a topic"
          class="w-full rounded-md border border-gray-300 px-2 py-1 text-sm outline-none focus:border-banter-accent"
          @keydown.enter.prevent="saveTopic"
          @keydown.esc.prevent="cancelTopicEdit"
          @blur="cancelTopicEdit"
        />
        <button
          v-else-if="conversation.is_member"
          type="button"
          class="max-w-full truncate text-left text-sm text-gray-500 hover:text-gray-800 hover:underline"
          title="Click to edit the topic"
          @click="startTopicEdit"
        >
          {{ conversation.topic || "Add a topic" }}
        </button>
        <p v-else-if="conversation.topic" class="truncate text-sm text-gray-500">
          {{ conversation.topic }}
        </p>
      </div>
      <div v-else class="flex-1"></div>

      <!-- Actions -->
      <div class="flex shrink-0 items-center gap-1">
        <div ref="pinsWrapRef" class="relative">
          <button
            type="button"
            title="Pinned messages"
            class="flex items-center gap-1 rounded-lg px-2 py-1.5 text-sm text-gray-500 hover:bg-gray-100 hover:text-gray-800"
            @click="pinsOpen = !pinsOpen"
          >
            <Pin :size="16" />
            <span v-if="pins.length" class="text-xs font-semibold">{{ pins.length }}</span>
          </button>
          <div
            v-if="pinsOpen"
            class="absolute right-0 top-full z-30 mt-1 max-h-96 w-96 overflow-y-auto rounded-xl border border-gray-200 bg-white shadow-xl"
          >
            <p class="border-b border-gray-200 px-4 py-2.5 text-sm font-bold text-gray-900">
              Pinned messages
            </p>
            <p v-if="!pins.length" class="px-4 py-4 text-sm text-gray-500">
              No pinned messages yet. Hover a message and choose the pin icon to keep it here.
            </p>
            <div
              v-for="pin in pins"
              :key="pin.id"
              class="group flex items-start gap-2 border-b border-gray-100 px-4 py-2.5 last:border-b-0"
            >
              <div class="min-w-0 flex-1">
                <p class="text-xs text-gray-500">
                  <span class="font-semibold text-gray-800">{{ userName(pin.message?.sender) }}</span>
                  · {{ formatTime(pin.message?.created_at) }}
                  · pinned by {{ userName(pin.pinned_by) }}
                </p>
                <p class="mt-0.5 break-words text-sm text-gray-800">
                  {{ pinSnippet(pin.message) }}
                </p>
              </div>
              <button
                v-if="conversation.is_member"
                type="button"
                title="Unpin"
                class="mt-0.5 hidden shrink-0 text-gray-400 hover:text-red-600 group-hover:block"
                @click="emit('unpin', pin.message)"
              >
                <X :size="14" />
              </button>
            </div>
          </div>
        </div>

        <button
          type="button"
          title="View members"
          class="flex items-center gap-1 rounded-lg px-2 py-1.5 text-sm text-gray-500 hover:bg-gray-100 hover:text-gray-800"
          @click="emit('toggle-members')"
        >
          <Users :size="16" />
          <span class="text-xs font-semibold">{{ conversation.member_count }}</span>
        </button>
      </div>
    </div>

    <!-- Public-channel preview banner -->
    <div
      v-if="showJoinBanner"
      class="flex items-center justify-between gap-3 border-t border-purple-100 bg-purple-50 px-5 py-2.5"
    >
      <p class="text-sm text-gray-700">
        You're previewing <span class="font-semibold">#{{ conversation.name }}</span> — join to
        send messages and get updates.
      </p>
      <button
        type="button"
        class="shrink-0 rounded-lg bg-banter-accent px-3 py-1.5 text-sm font-semibold text-white hover:bg-banter-sidebaractive disabled:opacity-50"
        :disabled="joining"
        @click="joinChannel"
      >
        {{ joining ? "Joining…" : "Join channel" }}
      </button>
    </div>
  </header>
</template>
