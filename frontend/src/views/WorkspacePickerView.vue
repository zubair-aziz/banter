<script setup>
import { Loader2, LogOut, Plus } from "lucide-vue-next";
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";

import UserAvatar from "@/components/common/UserAvatar.vue";
import { extractApiError, useAuthStore } from "@/stores/auth";
import { useWorkspacesStore } from "@/stores/workspaces";

const router = useRouter();
const auth = useAuthStore();
const workspaces = useWorkspacesStore();

const loading = ref(true);
const menuOpen = ref(false);
const newName = ref("");
const creating = ref(false);
const error = ref("");

onMounted(async () => {
  try {
    const jobs = [workspaces.fetchAll()];
    if (!auth.user) jobs.push(auth.fetchMe());
    await Promise.all(jobs);
  } catch (err) {
    error.value = extractApiError(err);
  } finally {
    loading.value = false;
  }
});

async function createWorkspace() {
  const name = newName.value.trim();
  if (!name || creating.value) return;
  creating.value = true;
  error.value = "";
  try {
    const workspace = await workspaces.create(name);
    router.push(`/w/${workspace.id}`);
  } catch (err) {
    error.value = extractApiError(err);
    creating.value = false;
  }
}

function tileInitial(workspace) {
  return (workspace.name || "?").trim().charAt(0).toUpperCase();
}
</script>

<template>
  <div
    class="min-h-screen bg-gradient-to-br from-[#1B1226] via-banter-sidebar to-[#5B21B6]"
  >
    <header class="mx-auto flex max-w-3xl items-center justify-between px-6 py-6">
      <div class="flex items-center gap-2 text-xl font-extrabold text-white">
        <span>💬</span> Banter
      </div>
      <div class="relative">
        <button
          type="button"
          class="rounded-lg ring-white/30 hover:ring-2"
          @click="menuOpen = !menuOpen"
        >
          <UserAvatar :user="auth.user" :size="36" />
        </button>
        <template v-if="menuOpen">
          <div class="fixed inset-0 z-30" @click="menuOpen = false"></div>
          <div
            class="absolute right-0 top-full z-40 mt-2 w-56 overflow-hidden rounded-lg border border-gray-200 bg-white py-1 text-sm shadow-xl"
          >
            <div class="border-b border-gray-100 px-3 py-2">
              <p class="truncate font-semibold text-gray-900">
                {{ auth.user?.display_name || auth.user?.username }}
              </p>
              <p class="truncate text-xs text-gray-500">{{ auth.user?.email }}</p>
            </div>
            <button
              type="button"
              class="flex w-full items-center gap-2 px-3 py-2 text-left text-red-600 hover:bg-red-50"
              @click="auth.logout()"
            >
              <LogOut class="h-4 w-4" /> Sign out
            </button>
          </div>
        </template>
      </div>
    </header>

    <main class="mx-auto max-w-3xl px-6 pb-16">
      <h1 class="mb-6 text-2xl font-bold text-white">Your workspaces</h1>

      <div
        v-if="error"
        class="mb-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700"
      >
        {{ error }}
      </div>

      <div v-if="loading" class="flex justify-center py-16 text-white/60">
        <Loader2 class="h-7 w-7 animate-spin" />
      </div>

      <div v-else class="grid gap-4 sm:grid-cols-2">
        <button
          v-for="workspace in workspaces.items"
          :key="workspace.id"
          type="button"
          class="flex items-center gap-4 rounded-xl bg-white p-5 text-left shadow transition hover:-translate-y-0.5 hover:shadow-xl"
          @click="router.push(`/w/${workspace.id}`)"
        >
          <img
            v-if="workspace.image_url"
            :src="workspace.image_url"
            :alt="workspace.name"
            class="h-12 w-12 shrink-0 rounded-xl object-cover"
          />
          <span
            v-else
            class="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-banter-accent text-xl font-bold text-white"
          >
            {{ tileInitial(workspace) }}
          </span>
          <span class="min-w-0">
            <span class="block truncate text-lg font-bold text-gray-900">
              {{ workspace.name }}
            </span>
            <span class="block text-sm text-gray-500">
              {{ workspace.member_count }}
              {{ workspace.member_count === 1 ? "member" : "members" }}
            </span>
          </span>
        </button>

        <form
          class="flex flex-col justify-center gap-3 rounded-xl border-2 border-dashed border-white/30 p-5"
          @submit.prevent="createWorkspace"
        >
          <p class="text-sm font-semibold text-white">Create a workspace</p>
          <input
            v-model="newName"
            type="text"
            maxlength="80"
            placeholder="e.g. Acme Inc"
            class="w-full rounded-lg border-0 bg-white/10 px-3 py-2 text-[15px] text-white placeholder-white/40 focus:bg-white/20 focus:outline-none focus:ring-2 focus:ring-banter-accent"
          />
          <button
            type="submit"
            :disabled="!newName.trim() || creating"
            class="flex items-center justify-center gap-2 rounded-lg bg-banter-accent py-2 text-sm font-semibold text-white hover:bg-violet-700 disabled:opacity-50"
          >
            <Loader2 v-if="creating" class="h-4 w-4 animate-spin" />
            <Plus v-else class="h-4 w-4" />
            Create workspace
          </button>
        </form>
      </div>
    </main>
  </div>
</template>
