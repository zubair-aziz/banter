<script setup>
import { Check, Loader2, X } from "lucide-vue-next";
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";

import BaseModal from "@/components/common/BaseModal.vue";
import PresenceDot from "@/components/common/PresenceDot.vue";
import UserAvatar from "@/components/common/UserAvatar.vue";
import { extractApiError, useAuthStore } from "@/stores/auth";
import { useConversationsStore } from "@/stores/conversations";
import { useRealtimeStore } from "@/stores/realtime";
import { useWorkspacesStore } from "@/stores/workspaces";

const emit = defineEmits(["close"]);

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const workspaces = useWorkspacesStore();
const conversations = useConversationsStore();
const realtime = useRealtimeStore();

const query = ref("");
const selectedIds = ref([]);
const error = ref("");
const submitting = ref(false);

const candidates = computed(() => {
  const q = query.value.trim().toLowerCase();
  return workspaces.members
    .filter((member) => member.id !== auth.user?.id)
    .filter(
      (member) =>
        !q ||
        member.username.toLowerCase().includes(q) ||
        (member.display_name || "").toLowerCase().includes(q)
    );
});

const selectedMembers = computed(() =>
  selectedIds.value
    .map((id) => workspaces.members.find((member) => member.id === id))
    .filter(Boolean)
);

function memberName(member) {
  return member.display_name || member.username;
}

function toggle(member) {
  const index = selectedIds.value.indexOf(member.id);
  if (index === -1) selectedIds.value.push(member.id);
  else selectedIds.value.splice(index, 1);
}

async function submit() {
  if (!selectedIds.value.length || submitting.value) return;
  submitting.value = true;
  error.value = "";
  try {
    const conversation = await conversations.openDm([...selectedIds.value]);
    emit("close");
    if (conversation?.id) {
      router.push({
        name: "conversation",
        params: {
          workspaceId: route.params.workspaceId,
          conversationId: conversation.id,
        },
      });
    }
  } catch (err) {
    error.value = extractApiError(err);
    submitting.value = false;
  }
}
</script>

<template>
  <BaseModal title="New message" @close="emit('close')">
    <div
      v-if="error"
      class="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700"
    >
      {{ error }}
    </div>

    <div
      v-if="selectedMembers.length"
      class="mb-2 flex flex-wrap gap-1.5"
    >
      <span
        v-for="member in selectedMembers"
        :key="member.id"
        class="flex items-center gap-1 rounded-full bg-violet-100 py-0.5 pl-1 pr-1.5 text-sm font-medium text-violet-800"
      >
        <UserAvatar :user="member" :size="18" />
        {{ memberName(member) }}
        <button
          type="button"
          class="rounded-full p-0.5 hover:bg-violet-200"
          :aria-label="`Remove ${memberName(member)}`"
          @click="toggle(member)"
        >
          <X class="h-3 w-3" />
        </button>
      </span>
    </div>

    <input
      v-model="query"
      type="text"
      autofocus
      placeholder="Search people"
      class="mb-3 w-full rounded-lg border border-gray-300 px-3 py-2 text-[15px] focus:border-banter-accent focus:outline-none focus:ring-2 focus:ring-banter-accent/30"
    />

    <p
      v-if="!candidates.length"
      class="py-6 text-center text-sm text-gray-500"
    >
      No matching people.
    </p>
    <ul v-else class="max-h-64 space-y-px overflow-y-auto">
      <li v-for="member in candidates" :key="member.id">
        <button
          type="button"
          class="flex w-full items-center gap-3 rounded-lg px-2 py-1.5 text-left hover:bg-gray-50"
          @click="toggle(member)"
        >
          <span class="relative shrink-0">
            <UserAvatar :user="member" :size="32" />
            <span class="absolute -bottom-0.5 -right-0.5 rounded-full bg-white p-px">
              <PresenceDot :online="realtime.isOnline(member.id)" />
            </span>
          </span>
          <span class="min-w-0 flex-1">
            <span class="block truncate text-[15px] font-medium text-gray-900">
              {{ memberName(member) }}
            </span>
            <span class="block truncate text-xs text-gray-500">
              @{{ member.username
              }}<template v-if="member.title"> · {{ member.title }}</template>
            </span>
          </span>
          <span
            class="flex h-5 w-5 shrink-0 items-center justify-center rounded border"
            :class="
              selectedIds.includes(member.id)
                ? 'border-banter-accent bg-banter-accent text-white'
                : 'border-gray-300'
            "
          >
            <Check
              v-if="selectedIds.includes(member.id)"
              class="h-3.5 w-3.5"
            />
          </span>
        </button>
      </li>
    </ul>

    <div class="mt-4 flex justify-end">
      <button
        type="button"
        :disabled="!selectedIds.length || submitting"
        class="flex items-center gap-2 rounded-lg bg-banter-accent px-4 py-2 text-sm font-semibold text-white hover:bg-violet-700 disabled:cursor-not-allowed disabled:opacity-50"
        @click="submit"
      >
        <Loader2 v-if="submitting" class="h-4 w-4 animate-spin" />
        Start conversation
      </button>
    </div>
  </BaseModal>
</template>
