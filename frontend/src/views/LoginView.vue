<script setup>
import { Loader2 } from "lucide-vue-next";
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";

import { extractApiError, useAuthStore } from "@/stores/auth";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();

const identifier = ref("");
const password = ref("");
const error = ref("");
const loading = ref(false);

async function submit() {
  if (loading.value) return;
  loading.value = true;
  error.value = "";
  try {
    await auth.login(identifier.value.trim(), password.value);
    await auth.fetchMe();
    const next = typeof route.query.next === "string" ? route.query.next : "/";
    router.replace(next);
  } catch (err) {
    error.value = extractApiError(err);
  } finally {
    loading.value = false;
  }
}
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
        <p class="mt-1 text-sm text-white/60">Sign in to your team</p>
      </div>

      <form
        class="space-y-4 rounded-2xl bg-white p-6 shadow-2xl"
        @submit.prevent="submit"
      >
        <div
          v-if="error"
          class="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700"
        >
          {{ error }}
        </div>

        <div>
          <label
            class="mb-1 block text-sm font-medium text-gray-700"
            for="identifier"
          >
            Username or email
          </label>
          <input
            id="identifier"
            v-model="identifier"
            type="text"
            required
            autofocus
            autocomplete="username"
            placeholder="you@example.com"
            class="w-full rounded-lg border border-gray-300 px-3 py-2 text-[15px] focus:border-banter-accent focus:outline-none focus:ring-2 focus:ring-banter-accent/30"
          />
        </div>

        <div>
          <label
            class="mb-1 block text-sm font-medium text-gray-700"
            for="password"
          >
            Password
          </label>
          <input
            id="password"
            v-model="password"
            type="password"
            required
            autocomplete="current-password"
            placeholder="••••••••"
            class="w-full rounded-lg border border-gray-300 px-3 py-2 text-[15px] focus:border-banter-accent focus:outline-none focus:ring-2 focus:ring-banter-accent/30"
          />
        </div>

        <button
          type="submit"
          :disabled="loading"
          class="flex w-full items-center justify-center gap-2 rounded-lg bg-banter-accent py-2.5 font-semibold text-white hover:bg-violet-700 disabled:opacity-60"
        >
          <Loader2 v-if="loading" class="h-4 w-4 animate-spin" />
          Sign in
        </button>

        <p class="text-center text-sm text-gray-500">
          New to Banter?
          <RouterLink
            :to="{ name: 'register', query: route.query }"
            class="font-medium text-banter-accent hover:underline"
          >
            Create an account
          </RouterLink>
        </p>
      </form>
    </div>
  </div>
</template>
