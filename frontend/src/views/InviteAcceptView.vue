<script setup>
import { Loader2, MailOpen } from "lucide-vue-next";
import { onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";

import { extractApiError } from "@/stores/auth";
import { useWorkspacesStore } from "@/stores/workspaces";

const route = useRoute();
const router = useRouter();
const workspaces = useWorkspacesStore();

const token = String(route.params.token);
const authed = !!localStorage.getItem("banter.access");
const status = ref(authed ? "accepting" : "unauthenticated");
const error = ref("");

onMounted(async () => {
  if (!authed) return;
  try {
    const workspace = await workspaces.acceptInvite(token);
    router.replace(`/w/${workspace.id}`);
  } catch (err) {
    status.value = "error";
    error.value = extractApiError(err);
  }
});
</script>

<template>
  <div
    class="flex min-h-screen items-center justify-center bg-gradient-to-br from-[#1B1226] via-banter-sidebar to-[#5B21B6] p-4"
  >
    <div class="w-full max-w-sm">
      <div class="mb-8 text-center">
        <div class="text-4xl">💬</div>
        <h1 class="mt-2 text-3xl font-extrabold tracking-tight text-white">
          Banter
        </h1>
      </div>

      <div class="rounded-2xl bg-white p-6 text-center shadow-2xl">
        <template v-if="status === 'unauthenticated'">
          <MailOpen class="mx-auto h-10 w-10 text-banter-accent" />
          <h2 class="mt-3 text-lg font-bold text-gray-900">
            You've been invited to a workspace
          </h2>
          <p class="mt-1 text-sm text-gray-500">
            Sign in or create an account to accept the invitation.
          </p>
          <div class="mt-5 space-y-2">
            <RouterLink
              :to="{ name: 'login', query: { next: `/invite/${token}` } }"
              class="block w-full rounded-lg bg-banter-accent py-2.5 font-semibold text-white hover:bg-violet-700"
            >
              Sign in
            </RouterLink>
            <RouterLink
              :to="{ name: 'register', query: { next: `/invite/${token}` } }"
              class="block w-full rounded-lg border border-gray-300 py-2.5 font-semibold text-gray-700 hover:bg-gray-50"
            >
              Create an account
            </RouterLink>
          </div>
        </template>

        <template v-else-if="status === 'accepting'">
          <Loader2 class="mx-auto h-8 w-8 animate-spin text-banter-accent" />
          <p class="mt-3 text-sm text-gray-600">Joining workspace…</p>
        </template>

        <template v-else>
          <h2 class="text-lg font-bold text-gray-900">
            This invitation can't be accepted
          </h2>
          <p class="mt-2 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
            {{ error }}
          </p>
          <RouterLink
            to="/"
            class="mt-5 block w-full rounded-lg bg-banter-accent py-2.5 font-semibold text-white hover:bg-violet-700"
          >
            Go to Banter
          </RouterLink>
        </template>
      </div>
    </div>
  </div>
</template>
