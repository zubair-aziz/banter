<script setup>
import { Loader2, UserMinus, UserPlus, X } from "lucide-vue-next";
import { computed, ref, watch } from "vue";

import { userName } from "@/components/chat/utils";
import PresenceDot from "@/components/common/PresenceDot.vue";
import UserAvatar from "@/components/common/UserAvatar.vue";
import { api } from "@/lib/api";
import { useAuthStore } from "@/stores/auth";
import { useConversationsStore } from "@/stores/conversations";
import { useRealtimeStore } from "@/stores/realtime";
import { useWorkspacesStore } from "@/stores/workspaces";

const props = defineProps({
  conversation: { type: Object, required: true },
});
const emit = defineEmits(["close"]);

const auth = useAuthStore();
const conversations = useConversationsStore();
const realtime = useRealtimeStore();
const workspaces = useWorkspacesStore();

const members = ref([]);
const loading = ref(false);
const adding = ref(false);
const search = ref("");
const selectedIds = ref(new Set());
const saving = ref(false);

const isChannel = computed(() =>
  ["public", "private"].includes(props.conversation.type)
);
const isAdmin = computed(() => ["owner", "admin"].includes(workspaces.myRole));

async function fetchMembers() {
  loading.value = true;
  try {
    const { data } = await api.get(`/conversations/${props.conversation.id}/members/`);
    members.value = data;
  } finally {
    loading.value = false;
  }
}

watch(() => props.conversation.id, fetchMembers, { immediate: true });
// Refetch when realtime member.joined / member.left bumps the count.
watch(
  () => props.conversation.member_count,
  () => fetchMembers()
);

function canRemove(member) {
  if (props.conversation.type === "dm") return false;
  return member.id === auth.user?.id || isAdmin.value;
}

async function removeMember(member) {
  const self = member.id === auth.user?.id;
  const prompt = self
    ? `Leave ${isChannel.value ? "#" + props.conversation.name : "this conversation"}?`
    : `Remove ${userName(member)} from this conversation?`;
  if (!window.confirm(prompt)) return;
  await api.delete(`/conversations/${props.conversation.id}/members/${member.id}/`);
  if (self) {
    const c = conversations.byId[props.conversation.id];
    if (c && c.is_member) {
      c.is_member = false;
      c.member_count = Math.max(0, (c.member_count || 1) - 1);
    }
    emit("close");
    return;
  }
  fetchMembers();
}

// --- add people ---
const memberIds = computed(() => new Set(members.value.map((m) => m.id)));
const candidates = computed(() => {
  const query = search.value.trim().toLowerCase();
  return (workspaces.members || [])
    .filter((m) => !memberIds.value.has(m.id))
    .filter(
      (m) =>
        !query ||
        m.username.toLowerCase().includes(query) ||
        (m.display_name || "").toLowerCase().includes(query)
    );
});

function toggleSelected(id) {
  const next = new Set(selectedIds.value);
  if (next.has(id)) next.delete(id);
  else next.add(id);
  selectedIds.value = next;
}

async function addSelected() {
  if (!selectedIds.value.size || saving.value) return;
  saving.value = true;
  try {
    await conversations.addMembers(props.conversation.id, [...selectedIds.value]);
    selectedIds.value = new Set();
    search.value = "";
    adding.value = false;
    fetchMembers();
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <aside
    class="absolute inset-y-0 right-0 z-20 flex w-80 flex-col border-l border-gray-200 bg-white shadow-xl"
  >
    <header class="flex items-center justify-between border-b border-gray-200 px-4 py-3">
      <h2 class="text-[15px] font-bold text-gray-900">
        Members
        <span class="ml-1 text-sm font-normal text-gray-500">{{ members.length }}</span>
      </h2>
      <button
        type="button"
        title="Close"
        class="flex h-8 w-8 items-center justify-center rounded-lg text-gray-500 hover:bg-gray-100 hover:text-gray-800"
        @click="emit('close')"
      >
        <X :size="18" />
      </button>
    </header>

    <!-- Add-people view -->
    <template v-if="adding">
      <div class="border-b border-gray-200 px-4 py-2">
        <input
          v-model="search"
          type="text"
          placeholder="Search workspace members"
          class="w-full rounded-lg border border-gray-300 px-2.5 py-1.5 text-sm outline-none focus:border-banter-accent"
        />
      </div>
      <div class="min-h-0 flex-1 overflow-y-auto py-1">
        <label
          v-for="candidate in candidates"
          :key="candidate.id"
          class="flex cursor-pointer items-center gap-2.5 px-4 py-1.5 hover:bg-gray-50"
        >
          <input
            type="checkbox"
            class="h-4 w-4 accent-banter-accent"
            :checked="selectedIds.has(candidate.id)"
            @change="toggleSelected(candidate.id)"
          />
          <UserAvatar :user="candidate" :size="28" />
          <span class="min-w-0">
            <span class="block truncate text-sm font-medium text-gray-900">
              {{ userName(candidate) }}
            </span>
            <span class="block truncate text-xs text-gray-500">@{{ candidate.username }}</span>
          </span>
        </label>
        <p v-if="!candidates.length" class="px-4 py-4 text-sm text-gray-500">
          Everyone in this workspace is already here.
        </p>
      </div>
      <footer class="flex items-center justify-end gap-2 border-t border-gray-200 px-4 py-3">
        <button
          type="button"
          class="rounded-lg px-3 py-1.5 text-sm text-gray-600 hover:bg-gray-100"
          @click="adding = false"
        >
          Cancel
        </button>
        <button
          type="button"
          class="rounded-lg bg-banter-accent px-3 py-1.5 text-sm font-semibold text-white hover:bg-banter-sidebaractive disabled:opacity-50"
          :disabled="!selectedIds.size || saving"
          @click="addSelected"
        >
          {{ saving ? "Adding…" : `Add ${selectedIds.size || ""}`.trim() }}
        </button>
      </footer>
    </template>

    <!-- Members list -->
    <template v-else>
      <div class="min-h-0 flex-1 overflow-y-auto py-1">
        <button
          v-if="isChannel && conversation.is_member"
          type="button"
          class="flex w-full items-center gap-2.5 px-4 py-2 text-sm font-medium text-banter-accent hover:bg-gray-50"
          @click="adding = true"
        >
          <span
            class="flex h-7 w-7 items-center justify-center rounded-lg bg-purple-100 text-banter-accent"
          >
            <UserPlus :size="15" />
          </span>
          Add people
        </button>

        <div
          v-if="loading && !members.length"
          class="flex items-center justify-center gap-2 py-6 text-xs text-gray-500"
        >
          <Loader2 :size="14" class="animate-spin" /> Loading members…
        </div>

        <div
          v-for="member in members"
          :key="member.id"
          class="group flex items-center gap-2.5 px-4 py-1.5 hover:bg-gray-50"
        >
          <UserAvatar :user="member" :size="28" />
          <span class="min-w-0 flex-1">
            <span class="flex items-center gap-1.5">
              <span class="truncate text-sm font-medium text-gray-900">{{ userName(member) }}</span>
              <PresenceDot :online="realtime.isOnline(member.id)" />
            </span>
            <span class="block truncate text-xs text-gray-500">@{{ member.username }}</span>
          </span>
          <button
            v-if="canRemove(member)"
            type="button"
            :title="member.id === auth.user?.id ? 'Leave conversation' : 'Remove from conversation'"
            class="hidden shrink-0 text-gray-400 hover:text-red-600 group-hover:block"
            @click="removeMember(member)"
          >
            <UserMinus :size="15" />
          </button>
        </div>
      </div>
    </template>
  </aside>
</template>
