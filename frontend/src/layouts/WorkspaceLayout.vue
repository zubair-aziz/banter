<script setup>
import {
  Bell,
  ChevronDown,
  LogOut,
  Search,
  UserPlus,
  Users,
} from "lucide-vue-next";
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import NotificationsPopover from "@/components/NotificationsPopover.vue";
import SearchModal from "@/components/SearchModal.vue";
import PresenceDot from "@/components/common/PresenceDot.vue";
import UserAvatar from "@/components/common/UserAvatar.vue";
import CreateChannelModal from "@/components/modals/CreateChannelModal.vue";
import DmPickerModal from "@/components/modals/DmPickerModal.vue";
import InvitePeopleModal from "@/components/modals/InvitePeopleModal.vue";
import WorkspaceMembersModal from "@/components/modals/WorkspaceMembersModal.vue";
import SidebarChannelList from "@/components/sidebar/SidebarChannelList.vue";
import SidebarDMList from "@/components/sidebar/SidebarDMList.vue";
import { useAuthStore } from "@/stores/auth";
import { useConversationsStore } from "@/stores/conversations";
import { useNotificationsStore } from "@/stores/notifications";
import { useRealtimeStore } from "@/stores/realtime";
import { useWorkspacesStore } from "@/stores/workspaces";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const workspaces = useWorkspacesStore();
const conversations = useConversationsStore();
const notifications = useNotificationsStore();
const realtime = useRealtimeStore();

const workspaceId = computed(() => Number(route.params.workspaceId));

const menuOpen = ref(false);
const notifOpen = ref(false);
const showSearch = ref(false);
const showCreateChannel = ref(false);
const showInvite = ref(false);
const showDmPicker = ref(false);
const showMembers = ref(false);

async function load(id) {
  realtime.disconnect();
  menuOpen.value = false;
  notifOpen.value = false;
  const jobs = [
    workspaces.fetchOne(id),
    conversations.fetch(id),
    notifications.fetch(id),
  ];
  if (!auth.user) jobs.push(auth.fetchMe());
  try {
    await Promise.all(jobs);
  } catch {
    router.push("/");
    return;
  }
  realtime.connect(id);
}

watch(
  workspaceId,
  (id) => {
    if (id) load(id);
  },
  { immediate: true }
);

function onKeydown(event) {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    showSearch.value = !showSearch.value;
  }
}

onMounted(() => window.addEventListener("keydown", onKeydown));
onBeforeUnmount(() => {
  window.removeEventListener("keydown", onKeydown);
  realtime.disconnect();
});

const unreadBadge = computed(() => {
  const count = notifications.unreadCount;
  return count > 99 ? "99+" : String(count);
});
</script>

<template>
  <div class="flex h-screen overflow-hidden">
    <aside class="flex w-64 shrink-0 flex-col bg-banter-sidebar text-white/70">
      <div class="relative shrink-0 border-b border-white/10">
        <button
          type="button"
          class="flex w-full items-center justify-between px-4 py-3 text-left hover:bg-banter-sidebarhover"
          @click="menuOpen = !menuOpen"
        >
          <span class="truncate text-[15px] font-bold text-white">
            {{ workspaces.current?.name || "Loading…" }}
          </span>
          <ChevronDown class="h-4 w-4 shrink-0" />
        </button>
        <template v-if="menuOpen">
          <div class="fixed inset-0 z-30" @click="menuOpen = false"></div>
          <div
            class="absolute left-3 right-3 top-full z-40 mt-1 overflow-hidden rounded-lg border border-gray-200 bg-white py-1 text-sm text-gray-800 shadow-xl"
          >
            <button
              type="button"
              class="flex w-full items-center gap-2 px-3 py-2 text-left hover:bg-gray-50"
              @click="
                showInvite = true;
                menuOpen = false;
              "
            >
              <UserPlus class="h-4 w-4 text-gray-400" /> Invite people
            </button>
            <button
              type="button"
              class="flex w-full items-center gap-2 px-3 py-2 text-left hover:bg-gray-50"
              @click="
                showMembers = true;
                menuOpen = false;
              "
            >
              <Users class="h-4 w-4 text-gray-400" /> Workspace members
            </button>
            <div class="my-1 border-t border-gray-100"></div>
            <button
              type="button"
              class="flex w-full items-center gap-2 px-3 py-2 text-left text-red-600 hover:bg-red-50"
              @click="auth.logout()"
            >
              <LogOut class="h-4 w-4" /> Log out
            </button>
          </div>
        </template>
      </div>

      <div class="flex shrink-0 items-center gap-2 px-3 py-2">
        <button
          type="button"
          class="flex min-w-0 flex-1 items-center gap-2 rounded-md border border-white/20 px-2.5 py-1.5 text-[13px] hover:bg-banter-sidebarhover hover:text-white"
          @click="showSearch = true"
        >
          <Search class="h-3.5 w-3.5 shrink-0" />
          <span class="flex-1 truncate text-left">Search</span>
          <kbd class="shrink-0 text-[10px] text-white/40">Ctrl K</kbd>
        </button>
        <div class="relative shrink-0">
          <button
            type="button"
            class="relative rounded-md p-1.5 hover:bg-banter-sidebarhover hover:text-white"
            :class="notifOpen && 'bg-banter-sidebarhover text-white'"
            title="Notifications"
            @click="notifOpen = !notifOpen"
          >
            <Bell class="h-[18px] w-[18px]" />
            <span
              v-if="notifications.unreadCount"
              class="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-red-500 px-1 text-[10px] font-bold text-white"
            >
              {{ unreadBadge }}
            </span>
          </button>
          <NotificationsPopover v-if="notifOpen" @close="notifOpen = false" />
        </div>
      </div>

      <nav class="sidebar-scroll min-h-0 flex-1 overflow-y-auto pb-4">
        <SidebarChannelList @create="showCreateChannel = true" />
        <SidebarDMList @create="showDmPicker = true" />
      </nav>

      <div
        class="flex shrink-0 items-center gap-2 border-t border-white/10 px-3 py-2.5"
      >
        <span class="relative shrink-0">
          <UserAvatar :user="auth.user" :size="28" />
          <span
            class="absolute -bottom-0.5 -right-0.5 rounded-full bg-banter-sidebar p-px"
          >
            <PresenceDot :online="realtime.connected" />
          </span>
        </span>
        <span class="min-w-0">
          <span class="block truncate text-[13px] font-semibold text-white">
            {{ auth.user?.display_name || auth.user?.username }}
          </span>
          <span class="block truncate text-[11px] text-white/50">
            @{{ auth.user?.username }}
          </span>
        </span>
      </div>
    </aside>

    <main class="flex min-w-0 flex-1 flex-col overflow-hidden bg-white">
      <RouterView />
    </main>

    <SearchModal v-if="showSearch" @close="showSearch = false" />
    <CreateChannelModal
      v-if="showCreateChannel"
      @close="showCreateChannel = false"
    />
    <InvitePeopleModal v-if="showInvite" @close="showInvite = false" />
    <DmPickerModal v-if="showDmPicker" @close="showDmPicker = false" />
    <WorkspaceMembersModal v-if="showMembers" @close="showMembers = false" />
  </div>
</template>
