<script setup>
import { Hash, Loader2, Lock } from "lucide-vue-next";
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";

import BaseModal from "@/components/common/BaseModal.vue";
import { extractApiError } from "@/stores/auth";
import { useConversationsStore } from "@/stores/conversations";

const emit = defineEmits(["close"]);

const route = useRoute();
const router = useRouter();
const conversations = useConversationsStore();

const tab = ref("create");
const name = ref("");
const type = ref("public");
const description = ref("");
const error = ref("");
const submitting = ref(false);
const browseQuery = ref("");
const joiningId = ref(null);

const workspaceId = computed(() => Number(route.params.workspaceId));

const nameValid = computed(() => /^[a-z0-9][a-z0-9_-]{0,79}$/.test(name.value));

const browsable = computed(() => {
  const q = browseQuery.value.trim().toLowerCase();
  return conversations.items
    .filter((c) => c.type === "public" && !c.is_member && !c.is_archived)
    .filter((c) => !q || c.name.includes(q))
    .sort((a, b) => a.name.localeCompare(b.name));
});

function sanitizeName() {
  name.value = name.value
    .toLowerCase()
    .replace(/\s+/g, "-")
    .replace(/[^a-z0-9_-]/g, "")
    .slice(0, 80);
}

function goTo(conversationId) {
  emit("close");
  router.push({
    name: "conversation",
    params: { workspaceId: workspaceId.value, conversationId },
  });
}

async function submit() {
  if (!nameValid.value || submitting.value) return;
  submitting.value = true;
  error.value = "";
  try {
    const created = await conversations.createChannel({
      name: name.value,
      type: type.value,
      description: description.value.trim(),
    });
    const conversation =
      created && created.id
        ? created
        : conversations.items.find(
            (c) =>
              c.name === name.value && c.workspace_id === workspaceId.value
          );
    if (conversation) goTo(conversation.id);
    else emit("close");
  } catch (err) {
    error.value = extractApiError(err);
  } finally {
    submitting.value = false;
  }
}

async function joinChannel(channel) {
  if (joiningId.value) return;
  joiningId.value = channel.id;
  error.value = "";
  try {
    await conversations.join(channel.id);
    goTo(channel.id);
  } catch (err) {
    error.value = extractApiError(err);
  } finally {
    joiningId.value = null;
  }
}
</script>

<template>
  <BaseModal
    :title="tab === 'create' ? 'Create a channel' : 'Browse channels'"
    max-width="max-w-lg"
    @close="emit('close')"
  >
    <div class="mb-4 flex gap-1 rounded-lg bg-gray-100 p-1 text-sm font-medium">
      <button
        type="button"
        class="flex-1 rounded-md py-1.5 transition"
        :class="
          tab === 'create'
            ? 'bg-white text-gray-900 shadow-sm'
            : 'text-gray-500 hover:text-gray-800'
        "
        @click="tab = 'create'"
      >
        Create
      </button>
      <button
        type="button"
        class="flex-1 rounded-md py-1.5 transition"
        :class="
          tab === 'browse'
            ? 'bg-white text-gray-900 shadow-sm'
            : 'text-gray-500 hover:text-gray-800'
        "
        @click="tab = 'browse'"
      >
        Browse channels
      </button>
    </div>

    <div
      v-if="error"
      class="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700"
    >
      {{ error }}
    </div>

    <form v-if="tab === 'create'" class="space-y-4" @submit.prevent="submit">
      <div>
        <label class="mb-1 block text-sm font-medium text-gray-700" for="channel-name">
          Name
        </label>
        <div class="relative">
          <Hash
            class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400"
          />
          <input
            id="channel-name"
            v-model="name"
            type="text"
            required
            autofocus
            maxlength="80"
            placeholder="e.g. marketing"
            class="w-full rounded-lg border border-gray-300 py-2 pl-9 pr-3 text-[15px] focus:border-banter-accent focus:outline-none focus:ring-2 focus:ring-banter-accent/30"
            @input="sanitizeName"
          />
        </div>
        <p class="mt-1 text-xs text-gray-500">
          Lowercase letters, numbers, hyphens and underscores only.
        </p>
      </div>

      <div>
        <label class="mb-1 block text-sm font-medium text-gray-700" for="channel-description">
          Description <span class="font-normal text-gray-400">(optional)</span>
        </label>
        <textarea
          id="channel-description"
          v-model="description"
          rows="2"
          placeholder="What's this channel about?"
          class="w-full resize-none rounded-lg border border-gray-300 px-3 py-2 text-[15px] focus:border-banter-accent focus:outline-none focus:ring-2 focus:ring-banter-accent/30"
        ></textarea>
      </div>

      <label
        class="flex cursor-pointer items-start gap-3 rounded-lg border border-gray-200 p-3 hover:bg-gray-50"
      >
        <input
          type="checkbox"
          class="mt-0.5 h-4 w-4 accent-banter-accent"
          :checked="type === 'private'"
          @change="type = $event.target.checked ? 'private' : 'public'"
        />
        <span>
          <span class="flex items-center gap-1.5 text-sm font-medium text-gray-800">
            <Lock class="h-3.5 w-3.5" /> Make private
          </span>
          <span class="text-xs text-gray-500">
            Only invited people can view and join a private channel.
          </span>
        </span>
      </label>

      <div class="flex justify-end">
        <button
          type="submit"
          :disabled="!nameValid || submitting"
          class="flex items-center gap-2 rounded-lg bg-banter-accent px-4 py-2 text-sm font-semibold text-white hover:bg-violet-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Loader2 v-if="submitting" class="h-4 w-4 animate-spin" />
          Create channel
        </button>
      </div>
    </form>

    <div v-else>
      <input
        v-model="browseQuery"
        type="text"
        placeholder="Search channels"
        class="mb-3 w-full rounded-lg border border-gray-300 px-3 py-2 text-[15px] focus:border-banter-accent focus:outline-none focus:ring-2 focus:ring-banter-accent/30"
      />
      <p
        v-if="!browsable.length"
        class="py-8 text-center text-sm text-gray-500"
      >
        No channels to join — you're in all of them.
      </p>
      <ul v-else class="divide-y divide-gray-100">
        <li
          v-for="channel in browsable"
          :key="channel.id"
          class="flex items-center gap-3 py-2.5"
        >
          <button
            type="button"
            class="min-w-0 flex-1 text-left"
            @click="goTo(channel.id)"
          >
            <span class="flex items-center gap-1 text-[15px] font-semibold text-gray-900">
              <Hash class="h-3.5 w-3.5 text-gray-400" />{{ channel.name }}
            </span>
            <span class="block truncate text-xs text-gray-500">
              {{ channel.member_count }}
              {{ channel.member_count === 1 ? "member" : "members" }}<template
                v-if="channel.description || channel.topic"
              >
                · {{ channel.description || channel.topic }}</template
              >
            </span>
          </button>
          <button
            type="button"
            :disabled="joiningId === channel.id"
            class="flex items-center gap-1.5 rounded-lg border border-banter-accent px-3 py-1.5 text-sm font-semibold text-banter-accent hover:bg-banter-accent hover:text-white disabled:opacity-50"
            @click="joinChannel(channel)"
          >
            <Loader2
              v-if="joiningId === channel.id"
              class="h-3.5 w-3.5 animate-spin"
            />
            Join
          </button>
        </li>
      </ul>
    </div>
  </BaseModal>
</template>
