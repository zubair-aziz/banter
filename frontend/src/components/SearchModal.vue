<script setup>
import { format } from "date-fns";
import { Hash, Loader2, Lock, Search } from "lucide-vue-next";
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import PresenceDot from "@/components/common/PresenceDot.vue";
import UserAvatar from "@/components/common/UserAvatar.vue";
import { api } from "@/lib/api";
import { extractApiError, useAuthStore } from "@/stores/auth";
import { useConversationsStore } from "@/stores/conversations";
import { useRealtimeStore } from "@/stores/realtime";

const emit = defineEmits(["close"]);

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const conversations = useConversationsStore();
const realtime = useRealtimeStore();

const workspaceId = computed(() => Number(route.params.workspaceId));

const inputEl = ref(null);
const query = ref("");
const results = ref(null);
const loading = ref(false);
const error = ref("");
const joiningId = ref(null);

let debounceTimer = null;
let requestSeq = 0;

watch(query, (value) => {
  clearTimeout(debounceTimer);
  error.value = "";
  if (!value.trim()) {
    results.value = null;
    loading.value = false;
    return;
  }
  loading.value = true;
  debounceTimer = setTimeout(runSearch, 300);
});

async function runSearch() {
  const q = query.value.trim();
  if (!q) return;
  const seq = ++requestSeq;
  try {
    const { data } = await api.get(`workspaces/${workspaceId.value}/search/`, {
      params: { q, limit: 20 },
    });
    if (seq === requestSeq) results.value = data;
  } catch (err) {
    if (seq === requestSeq) error.value = extractApiError(err);
  } finally {
    if (seq === requestSeq) loading.value = false;
  }
}

const people = computed(() =>
  (results.value?.users || []).filter((user) => user.id !== auth.user?.id)
);

const isEmpty = computed(
  () =>
    results.value &&
    !loading.value &&
    !results.value.messages?.length &&
    !results.value.channels?.length &&
    !people.value.length
);

function goToConversation(conversationId) {
  emit("close");
  router.push({
    name: "conversation",
    params: { workspaceId: workspaceId.value, conversationId },
  });
}

function openChannel(channel) {
  // Search returns public channels plus my private ones, all viewable.
  goToConversation(channel.id);
}

async function joinChannel(channel) {
  if (joiningId.value) return;
  joiningId.value = channel.id;
  try {
    await conversations.join(channel.id);
    goToConversation(channel.id);
  } catch (err) {
    error.value = extractApiError(err);
  } finally {
    joiningId.value = null;
  }
}

async function openDm(user) {
  try {
    const conversation = await conversations.openDm([user.id]);
    emit("close");
    if (conversation?.id) goToConversation(conversation.id);
  } catch (err) {
    error.value = extractApiError(err);
  }
}

function senderName(message) {
  return (
    message.sender?.display_name || message.sender?.username || "Deleted user"
  );
}

function conversationLabel(message) {
  const conv = message.conversation;
  if (!conv) return "";
  if (conv.type === "dm" || conv.type === "group_dm") return "Direct message";
  return `#${conv.name}`;
}

function snippet(content) {
  const text = (content || "").replace(/\s+/g, " ").trim();
  return text.length > 120 ? `${text.slice(0, 120)}…` : text;
}

function messageTime(message) {
  return format(new Date(message.created_at), "MMM d, HH:mm");
}

function onKeydown(event) {
  if (event.key === "Escape") emit("close");
}

onMounted(() => {
  document.addEventListener("keydown", onKeydown);
  inputEl.value?.focus();
});
onBeforeUnmount(() => {
  document.removeEventListener("keydown", onKeydown);
  clearTimeout(debounceTimer);
});
</script>

<template>
  <Teleport to="body">
    <div
      class="fixed inset-0 z-50 flex items-start justify-center bg-black/50 p-4 pt-[10vh]"
      @mousedown.self="emit('close')"
    >
      <div
        class="flex max-h-[70vh] w-full max-w-xl flex-col overflow-hidden rounded-xl bg-white shadow-2xl"
      >
        <div class="flex items-center gap-3 border-b border-gray-100 px-4 py-3">
          <Search class="h-5 w-5 shrink-0 text-gray-400" />
          <input
            ref="inputEl"
            v-model="query"
            type="text"
            placeholder="Search messages, channels and people"
            class="min-w-0 flex-1 text-[15px] text-gray-900 placeholder-gray-400 focus:outline-none"
          />
          <Loader2 v-if="loading" class="h-4 w-4 shrink-0 animate-spin text-gray-400" />
          <kbd
            class="shrink-0 rounded border border-gray-200 bg-gray-50 px-1.5 py-0.5 text-[10px] font-medium text-gray-400"
          >
            Esc
          </kbd>
        </div>

        <div class="overflow-y-auto">
          <p v-if="error" class="px-4 py-3 text-sm text-red-600">{{ error }}</p>

          <p
            v-if="!results && !loading && !error"
            class="px-4 py-10 text-center text-sm text-gray-400"
          >
            Type to search this workspace.
          </p>

          <p
            v-if="isEmpty"
            class="px-4 py-10 text-center text-sm text-gray-500"
          >
            No results for “{{ query.trim() }}”.
          </p>

          <template v-if="results?.messages?.length">
            <h3
              class="px-4 pb-1 pt-3 text-xs font-bold uppercase tracking-wide text-gray-400"
            >
              Messages
            </h3>
            <button
              v-for="message in results.messages"
              :key="`m-${message.id}`"
              type="button"
              class="flex w-full items-start gap-3 px-4 py-2 text-left hover:bg-gray-50"
              @click="goToConversation(message.conversation_id)"
            >
              <UserAvatar :user="message.sender" :size="28" class="mt-0.5" />
              <span class="min-w-0 flex-1">
                <span class="flex items-baseline gap-2">
                  <span class="truncate text-sm font-semibold text-gray-900">
                    {{ senderName(message) }}
                  </span>
                  <span class="shrink-0 text-xs text-gray-400">
                    {{ conversationLabel(message) }} · {{ messageTime(message) }}
                  </span>
                </span>
                <span class="block truncate text-sm text-gray-600">
                  {{ snippet(message.content) }}
                </span>
              </span>
            </button>
          </template>

          <template v-if="results?.channels?.length">
            <h3
              class="px-4 pb-1 pt-3 text-xs font-bold uppercase tracking-wide text-gray-400"
            >
              Channels
            </h3>
            <div
              v-for="channel in results.channels"
              :key="`c-${channel.id}`"
              class="flex w-full items-center gap-3 px-4 py-2 hover:bg-gray-50"
            >
              <button
                type="button"
                class="flex min-w-0 flex-1 items-center gap-2 text-left"
                @click="openChannel(channel)"
              >
                <Lock
                  v-if="channel.type === 'private'"
                  class="h-4 w-4 shrink-0 text-gray-400"
                />
                <Hash v-else class="h-4 w-4 shrink-0 text-gray-400" />
                <span class="min-w-0">
                  <span class="block truncate text-sm font-semibold text-gray-900">
                    {{ channel.name }}
                  </span>
                  <span class="block truncate text-xs text-gray-500">
                    {{ channel.member_count }}
                    {{ channel.member_count === 1 ? "member" : "members"
                    }}<template v-if="channel.topic"> · {{ channel.topic }}</template>
                  </span>
                </span>
              </button>
              <button
                v-if="!channel.is_member && channel.type === 'public'"
                type="button"
                :disabled="joiningId === channel.id"
                class="shrink-0 rounded-md border border-banter-accent px-2.5 py-1 text-xs font-semibold text-banter-accent hover:bg-banter-accent hover:text-white disabled:opacity-50"
                @click="joinChannel(channel)"
              >
                Join
              </button>
              <span
                v-else
                class="shrink-0 text-xs font-medium text-gray-400"
              >
                {{ channel.is_member ? "Joined" : "" }}
              </span>
            </div>
          </template>

          <template v-if="people.length">
            <h3
              class="px-4 pb-1 pt-3 text-xs font-bold uppercase tracking-wide text-gray-400"
            >
              People
            </h3>
            <button
              v-for="user in people"
              :key="`u-${user.id}`"
              type="button"
              class="flex w-full items-center gap-3 px-4 py-2 text-left hover:bg-gray-50"
              @click="openDm(user)"
            >
              <span class="relative shrink-0">
                <UserAvatar :user="user" :size="28" />
                <span
                  class="absolute -bottom-0.5 -right-0.5 rounded-full bg-white p-px"
                >
                  <PresenceDot :online="realtime.isOnline(user.id)" />
                </span>
              </span>
              <span class="min-w-0 flex-1">
                <span class="block truncate text-sm font-semibold text-gray-900">
                  {{ user.display_name || user.username }}
                </span>
                <span class="block truncate text-xs text-gray-500">
                  @{{ user.username
                  }}<template v-if="user.title"> · {{ user.title }}</template>
                </span>
              </span>
              <span class="shrink-0 text-xs font-medium text-banter-accent">
                Message
              </span>
            </button>
          </template>

          <div class="h-2"></div>
        </div>
      </div>
    </div>
  </Teleport>
</template>
