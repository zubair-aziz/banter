<script setup>
import { Loader2 } from "lucide-vue-next";
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";

import { extractApiError, useAuthStore } from "@/stores/auth";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();

const username = ref("");
const email = ref("");
const displayName = ref("");
const password = ref("");
const error = ref("");
const loading = ref(false);

async function submit() {
  if (loading.value) return;
  loading.value = true;
  error.value = "";
  try {
    const payload = {
      username: username.value.trim(),
      email: email.value.trim(),
      password: password.value,
    };
    if (displayName.value.trim()) payload.display_name = displayName.value.trim();
    await auth.register(payload);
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
        <p class="mt-1 text-sm text-white/60">Create your account</p>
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
          <label class="mb-1 block text-sm font-medium text-gray-700" for="username">
            Username
          </label>
          <input
            id="username"
            v-model="username"
            type="text"
            required
            autofocus
            autocomplete="username"
            placeholder="jane"
            class="w-full rounded-lg border border-gray-300 px-3 py-2 text-[15px] focus:border-banter-accent focus:outline-none focus:ring-2 focus:ring-banter-accent/30"
          />
        </div>

        <div>
          <label class="mb-1 block text-sm font-medium text-gray-700" for="email">
            Email
          </label>
          <input
            id="email"
            v-model="email"
            type="email"
            required
            autocomplete="email"
            placeholder="you@example.com"
            class="w-full rounded-lg border border-gray-300 px-3 py-2 text-[15px] focus:border-banter-accent focus:outline-none focus:ring-2 focus:ring-banter-accent/30"
          />
        </div>

        <div>
          <label class="mb-1 block text-sm font-medium text-gray-700" for="display-name">
            Display name
            <span class="font-normal text-gray-400">(optional)</span>
          </label>
          <input
            id="display-name"
            v-model="displayName"
            type="text"
            maxlength="80"
            autocomplete="name"
            placeholder="Jane Doe"
            class="w-full rounded-lg border border-gray-300 px-3 py-2 text-[15px] focus:border-banter-accent focus:outline-none focus:ring-2 focus:ring-banter-accent/30"
          />
        </div>

        <div>
          <label class="mb-1 block text-sm font-medium text-gray-700" for="password">
            Password
          </label>
          <input
            id="password"
            v-model="password"
            type="password"
            required
            autocomplete="new-password"
            placeholder="At least 8 characters"
            class="w-full rounded-lg border border-gray-300 px-3 py-2 text-[15px] focus:border-banter-accent focus:outline-none focus:ring-2 focus:ring-banter-accent/30"
          />
        </div>

        <button
          type="submit"
          :disabled="loading"
          class="flex w-full items-center justify-center gap-2 rounded-lg bg-banter-accent py-2.5 font-semibold text-white hover:bg-violet-700 disabled:opacity-60"
        >
          <Loader2 v-if="loading" class="h-4 w-4 animate-spin" />
          Create account
        </button>

        <p class="text-center text-sm text-gray-500">
          Already have an account?
          <RouterLink
            :to="{ name: 'login', query: route.query }"
            class="font-medium text-banter-accent hover:underline"
          >
            Sign in
          </RouterLink>
        </p>
      </form>
    </div>
  </div>
</template>
