<script setup>
import { ChevronDown, Hash, Lock, Plus } from "lucide-vue-next";
import { computed, ref } from "vue";
import { useRoute } from "vue-router";

import { useConversationsStore } from "@/stores/conversations";

const emit = defineEmits(["create"]);

const route = useRoute();
const conversations = useConversationsStore();
const collapsed = ref(false);

const activeId = computed(() => Number(route.params.conversationId) || null);
const channels = computed(() =>
  conversations.channels.filter(
    (channel) => channel.is_member || channel.id === activeId.value
  )
);

function itemClass(channel) {
  if (channel.id === activeId.value) {
    return "bg-banter-sidebaractive text-white";
  }
  if (channel.unread_count > 0) {
    return "font-semibold text-white hover:bg-banter-sidebarhover";
  }
  return "hover:bg-banter-sidebarhover hover:text-white";
}

function badge(count) {
  return count > 99 ? "99+" : String(count);
}
</script>

<template>
  <div class="mt-3 px-2">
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
        Channels
      </button>
      <button
        type="button"
        class="rounded p-0.5 opacity-0 transition hover:bg-banter-sidebarhover hover:text-white group-hover:opacity-100"
        title="Add channels"
        @click="emit('create')"
      >
        <Plus class="h-4 w-4" />
      </button>
    </div>

    <ul v-if="!collapsed" class="space-y-px">
      <li v-for="channel in channels" :key="channel.id">
        <RouterLink
          :to="{
            name: 'conversation',
            params: {
              workspaceId: route.params.workspaceId,
              conversationId: channel.id,
            },
          }"
          class="flex items-center gap-2 rounded-md px-2 py-1 text-[15px]"
          :class="itemClass(channel)"
        >
          <Lock
            v-if="channel.type === 'private'"
            class="h-3.5 w-3.5 shrink-0 opacity-70"
          />
          <Hash v-else class="h-3.5 w-3.5 shrink-0 opacity-70" />
          <span class="min-w-0 flex-1 truncate">{{ channel.name }}</span>
          <span
            v-if="channel.unread_count > 0 && channel.id !== activeId"
            class="flex h-[18px] min-w-[18px] shrink-0 items-center justify-center rounded-full bg-red-500 px-1.5 text-[11px] font-bold text-white"
          >
            {{ badge(channel.unread_count) }}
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
      Add channels
    </button>
  </div>
</template>
