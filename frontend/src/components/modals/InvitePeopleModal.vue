<script setup>
import { Check, Copy, Loader2, Mail } from "lucide-vue-next";
import { ref } from "vue";

import BaseModal from "@/components/common/BaseModal.vue";
import { extractApiError } from "@/stores/auth";
import { useWorkspacesStore } from "@/stores/workspaces";

const emit = defineEmits(["close"]);

const workspaces = useWorkspacesStore();

const email = ref("");
const role = ref("member");
const invitation = ref(null);
const error = ref("");
const submitting = ref(false);
const copied = ref(false);
let copiedTimer = null;

async function submit() {
  if (!email.value.trim() || submitting.value) return;
  submitting.value = true;
  error.value = "";
  try {
    invitation.value = await workspaces.invite(email.value.trim(), role.value);
  } catch (err) {
    error.value = extractApiError(err);
  } finally {
    submitting.value = false;
  }
}

async function copyLink() {
  if (!invitation.value?.link) return;
  try {
    await navigator.clipboard.writeText(invitation.value.link);
  } catch {
    const input = document.getElementById("invite-link");
    input?.select();
    document.execCommand("copy");
  }
  copied.value = true;
  clearTimeout(copiedTimer);
  copiedTimer = setTimeout(() => {
    copied.value = false;
  }, 2000);
}

function inviteAnother() {
  invitation.value = null;
  email.value = "";
  role.value = "member";
  error.value = "";
  copied.value = false;
}
</script>

<template>
  <BaseModal
    :title="`Invite people to ${workspaces.current?.name || 'this workspace'}`"
    @close="emit('close')"
  >
    <div
      v-if="error"
      class="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700"
    >
      {{ error }}
    </div>

    <form v-if="!invitation" class="space-y-4" @submit.prevent="submit">
      <div>
        <label class="mb-1 block text-sm font-medium text-gray-700" for="invite-email">
          Email address
        </label>
        <input
          id="invite-email"
          v-model="email"
          type="email"
          required
          autofocus
          placeholder="colleague@example.com"
          class="w-full rounded-lg border border-gray-300 px-3 py-2 text-[15px] focus:border-banter-accent focus:outline-none focus:ring-2 focus:ring-banter-accent/30"
        />
      </div>
      <div>
        <label class="mb-1 block text-sm font-medium text-gray-700" for="invite-role">
          Invite as
        </label>
        <select
          id="invite-role"
          v-model="role"
          class="w-full rounded-lg border border-gray-300 px-3 py-2 text-[15px] focus:border-banter-accent focus:outline-none focus:ring-2 focus:ring-banter-accent/30"
        >
          <option value="member">Member</option>
          <option value="admin">Admin</option>
        </select>
      </div>
      <div class="flex justify-end">
        <button
          type="submit"
          :disabled="submitting"
          class="flex items-center gap-2 rounded-lg bg-banter-accent px-4 py-2 text-sm font-semibold text-white hover:bg-violet-700 disabled:opacity-50"
        >
          <Loader2 v-if="submitting" class="h-4 w-4 animate-spin" />
          <Mail v-else class="h-4 w-4" />
          Send invitation
        </button>
      </div>
    </form>

    <div v-else class="space-y-4">
      <div class="rounded-lg bg-green-50 px-3 py-2.5 text-sm text-green-800">
        Invitation sent to <strong>{{ invitation.email }}</strong> as
        {{ invitation.role }}. Share this link so they can join right away:
      </div>
      <div class="flex gap-2">
        <input
          id="invite-link"
          :value="invitation.link"
          readonly
          class="min-w-0 flex-1 rounded-lg border border-gray-300 bg-gray-50 px-3 py-2 text-sm text-gray-700 focus:outline-none"
          @focus="$event.target.select()"
        />
        <button
          type="button"
          class="flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-semibold"
          :class="
            copied
              ? 'bg-green-100 text-green-700'
              : 'bg-banter-accent text-white hover:bg-violet-700'
          "
          @click="copyLink"
        >
          <Check v-if="copied" class="h-4 w-4" />
          <Copy v-else class="h-4 w-4" />
          {{ copied ? "Copied!" : "Copy" }}
        </button>
      </div>
      <div class="flex justify-between">
        <button
          type="button"
          class="text-sm font-medium text-banter-accent hover:underline"
          @click="inviteAnother"
        >
          Invite someone else
        </button>
        <button
          type="button"
          class="rounded-lg bg-gray-100 px-4 py-2 text-sm font-semibold text-gray-700 hover:bg-gray-200"
          @click="emit('close')"
        >
          Done
        </button>
      </div>
    </div>
  </BaseModal>
</template>
