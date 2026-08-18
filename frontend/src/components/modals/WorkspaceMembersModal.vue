<script setup>
import { Trash2 } from "lucide-vue-next";
import { computed, ref } from "vue";

import BaseModal from "@/components/common/BaseModal.vue";
import PresenceDot from "@/components/common/PresenceDot.vue";
import UserAvatar from "@/components/common/UserAvatar.vue";
import { extractApiError, useAuthStore } from "@/stores/auth";
import { useRealtimeStore } from "@/stores/realtime";
import { useWorkspacesStore } from "@/stores/workspaces";

const emit = defineEmits(["close"]);

const auth = useAuthStore();
const workspaces = useWorkspacesStore();
const realtime = useRealtimeStore();

const query = ref("");
const error = ref("");
const busyId = ref(null);

const canManage = computed(() =>
  ["owner", "admin"].includes(workspaces.myRole)
);

const filtered = computed(() => {
  const q = query.value.trim().toLowerCase();
  return workspaces.members.filter(
    (member) =>
      !q ||
      member.username.toLowerCase().includes(q) ||
      (member.display_name || "").toLowerCase().includes(q)
  );
});

function memberName(member) {
  return member.display_name || member.username;
}

function manageable(member) {
  return (
    canManage.value && member.role !== "owner" && member.id !== auth.user?.id
  );
}

async function changeRole(member, role) {
  if (role === member.role) return;
  busyId.value = member.id;
  error.value = "";
  try {
    await workspaces.setMemberRole(member.id, role);
  } catch (err) {
    error.value = extractApiError(err);
  } finally {
    busyId.value = null;
  }
}

async function remove(member) {
  if (
    !window.confirm(
      `Remove ${memberName(member)} from ${workspaces.current?.name}?`
    )
  ) {
    return;
  }
  busyId.value = member.id;
  error.value = "";
  try {
    await workspaces.removeMember(member.id);
  } catch (err) {
    error.value = extractApiError(err);
  } finally {
    busyId.value = null;
  }
}
</script>

<template>
  <BaseModal
    :title="`Members · ${workspaces.members.length}`"
    max-width="max-w-lg"
    @close="emit('close')"
  >
    <div
      v-if="error"
      class="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700"
    >
      {{ error }}
    </div>

    <input
      v-model="query"
      type="text"
      placeholder="Search members"
      class="mb-3 w-full rounded-lg border border-gray-300 px-3 py-2 text-[15px] focus:border-banter-accent focus:outline-none focus:ring-2 focus:ring-banter-accent/30"
    />

    <ul class="divide-y divide-gray-100">
      <li
        v-for="member in filtered"
        :key="member.id"
        class="flex items-center gap-3 py-2.5"
        :class="busyId === member.id && 'opacity-60'"
      >
        <span class="relative shrink-0">
          <UserAvatar :user="member" :size="36" />
          <span class="absolute -bottom-0.5 -right-0.5 rounded-full bg-white p-px">
            <PresenceDot :online="realtime.isOnline(member.id)" />
          </span>
        </span>
        <span class="min-w-0 flex-1">
          <span class="block truncate text-[15px] font-semibold text-gray-900">
            {{ memberName(member) }}
            <span
              v-if="member.id === auth.user?.id"
              class="font-normal text-gray-400"
            >
              (you)
            </span>
          </span>
          <span class="block truncate text-xs text-gray-500">
            @{{ member.username
            }}<template v-if="member.title"> · {{ member.title }}</template>
          </span>
        </span>

        <span
          v-if="member.role === 'owner'"
          class="shrink-0 rounded-full bg-violet-100 px-2 py-0.5 text-xs font-semibold text-violet-800"
        >
          Owner
        </span>
        <select
          v-else-if="manageable(member)"
          :value="member.role"
          :disabled="busyId === member.id"
          class="shrink-0 rounded-md border border-gray-300 px-2 py-1 text-xs font-medium text-gray-700 focus:border-banter-accent focus:outline-none"
          @change="changeRole(member, $event.target.value)"
        >
          <option value="member">Member</option>
          <option value="admin">Admin</option>
        </select>
        <span
          v-else
          class="shrink-0 rounded-full bg-gray-100 px-2 py-0.5 text-xs font-medium capitalize text-gray-600"
        >
          {{ member.role }}
        </span>

        <button
          v-if="manageable(member)"
          type="button"
          :disabled="busyId === member.id"
          class="shrink-0 rounded-md p-1.5 text-gray-400 hover:bg-red-50 hover:text-red-600"
          :title="`Remove ${memberName(member)}`"
          @click="remove(member)"
        >
          <Trash2 class="h-4 w-4" />
        </button>
      </li>
    </ul>
  </BaseModal>
</template>
