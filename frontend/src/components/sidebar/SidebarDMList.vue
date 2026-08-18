<script setup>
import { ChevronDown, Plus } from "lucide-vue-next";
import { computed, ref } from "vue";
import { useRoute } from "vue-router";

import PresenceDot from "@/components/common/PresenceDot.vue";
import UserAvatar from "@/components/common/UserAvatar.vue";
import { useConversationsStore } from "@/stores/conversations";
import { useRealtimeStore } from "@/stores/realtime";

const emit = defineEmits(["create"]);

const route = useRoute();
const conversations = useConversationsStore();
const realtime = useRealtimeStore();
const collapsed = ref(false);

const activeId = computed(() => Number(route.params.conversationId) || null);
const dms = computed(() => conversations.dms);

function dmName(conversation) {
  const others = conversation.other_users || [];
  if (!others.length) return "Just you";
  return others.map((u) => u.display_name || u.username).join(", ");
}

function isDmOnline(conversation) {
  const other = (conversation.other_users || [])[0];
  return other ? realtime.isOnline(other.id) : false;
}

function itemClass(conversation) {
  if (conversation.id === activeId.value) {
    return "bg-banter-sidebaractive text-white";
  }
  if (conversation.unread_count > 0) {
    return "font-semibold text-white hover:bg-banter-sidebarhover";
  }
  return "hover:bg-banter-sidebarhover hover:text-white";
}

function badge(count) {
  return count > 99 ? "99+" : String(count);
}
</script>

<template>
  <div class="mt-4 px-2">
    <div class="group flex items-center justify-between px-2 py-1">
      <button
        type="button"
        class="flex items-center gap-1 text-[13px] font-medium hover:text-white"
        @click="collapsed = !collapsed"
      >
        <ChevronDown
          class="h-3.5 w-3.5 transition-transform"
          :class="collapsed && '-rotate-90'"
        />
        Direct messages
      </button>
      <button
        type="button"
        class="rounded p-0.5 opacity-0 transition hover:bg-banter-sidebarhover hover:text-white group-hover:opacity-100"
        title="New direct message"
        @click="emit('create')"
      >
        <Plus class="h-4 w-4" />
      </button>
    </div>

    <ul v-if="!collapsed" class="space-y-px">
      <li v-for="conversation in dms" :key="conversation.id">
        <RouterLink
          :to="{
            name: 'conversation',
            params: {
              workspaceId: route.params.workspaceId,
              conversationId: conversation.id,
            },
          }"
          class="flex items-center gap-2 rounded-md px-2 py-1 text-[15px]"
          :class="itemClass(conversation)"
        >
          <span class="relative shrink-0">
            <UserAvatar
              :user="(conversation.other_users || [])[0]"
              :size="20"
            />
            <span
              v-if="conversation.type === 'group_dm'"
              class="absolute -bottom-1 -right-1 flex h-3.5 min-w-[14px] items-center justify-center rounded bg-gray-200 px-0.5 text-[9px] font-bold text-gray-700"
            >
              {{ (conversation.other_users || []).length }}
            </span>
            <span
              v-else
              class="absolute -bottom-0.5 -right-0.5 rounded-full bg-banter-sidebar p-px"
            >
              <PresenceDot :online="isDmOnline(conversation)" />
            </span>
          </span>
          <span class="min-w-0 flex-1 truncate">{{ dmName(conversation) }}</span>
          <span
            v-if="conversation.unread_count > 0 && conversation.id !== activeId"
            class="flex h-[18px] min-w-[18px] shrink-0 items-center justify-center rounded-full bg-red-500 px-1.5 text-[11px] font-bold text-white"
          >
            {{ badge(conversation.unread_count) }}
          </span>
        </RouterLink>
      </li>
    </ul>

    <button
      v-if="!collapsed"
      type="button"
      class="mt-0.5 flex w-full items-center gap-2 rounded-md px-2 py-1 text-[13px] hover:bg-banter-sidebarhover hover:text-white"
      @click="emit('create')"
    >
      <span
        class="flex h-5 w-5 items-center justify-center rounded bg-white/10"
      >
        <Plus class="h-3.5 w-3.5" />
      </span>
      New message
    </button>
  </div>
</template>
