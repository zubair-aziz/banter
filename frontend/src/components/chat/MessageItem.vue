<script setup>
import {
  Bookmark,
  BookmarkCheck,
  MessageSquareText,
  Pencil,
  Pin,
  PinOff,
  SmilePlus,
  Trash2,
} from "lucide-vue-next";
import { computed, inject, nextTick, ref } from "vue";

import AttachmentList from "@/components/chat/AttachmentList.vue";
import ReactionChips from "@/components/chat/ReactionChips.vue";
import ReactionPicker from "@/components/chat/ReactionPicker.vue";
import { formatFullTime, formatTime, useClickOutside, userName } from "@/components/chat/utils";
import UserAvatar from "@/components/common/UserAvatar.vue";
import { renderMessage } from "@/lib/markdown";
import { useAuthStore } from "@/stores/auth";
import { useMessagesStore } from "@/stores/messages";
import { useWorkspacesStore } from "@/stores/workspaces";

const props = defineProps({
  message: { type: Object, required: true },
  compact: { type: Boolean, default: false },
  inThread: { type: Boolean, default: false },
});

const auth = useAuthStore();
const workspaces = useWorkspacesStore();
const messages = useMessagesStore();

// Provided by ConversationView: { pinnedIds, savedIds, togglePin, toggleSave }
const chat = inject("banterChat", null);

const isOwn = computed(() => props.message.sender?.id === auth.user?.id);
const isAdmin = computed(() => ["owner", "admin"].includes(workspaces.myRole));
const canEdit = computed(() => isOwn.value && !props.message.is_deleted);
const canDelete = computed(() => (isOwn.value || isAdmin.value) && !props.message.is_deleted);

const senderName = computed(() => userName(props.message.sender));
const avatarUser = computed(
  () => props.message.sender || { username: "former-member", display_name: "Former member" }
);

const html = computed(() =>
  renderMessage(props.message.content, workspaces.membersByUsername)
);

const isPinned = computed(() => !!chat?.pinnedIds.value?.has(props.message.id));
const isSaved = computed(() => !!chat?.savedIds.value?.has(props.message.id));

// --- reactions ---
const pickerOpen = ref(false);
const pickerWrapRef = ref(null);
useClickOutside(pickerWrapRef, () => (pickerOpen.value = false));

function onPickEmoji(emoji) {
  pickerOpen.value = false;
  messages.toggleReaction(props.message.id, emoji);
}

// --- editing ---
const editing = ref(false);
const editText = ref("");
const editRef = ref(null);

async function startEdit() {
  editText.value = props.message.content;
  editing.value = true;
  await nextTick();
  editRef.value?.focus();
}

function cancelEdit() {
  editing.value = false;
  editText.value = "";
}

async function saveEdit() {
  const content = editText.value.trim();
  if (!content || content === props.message.content) {
    cancelEdit();
    return;
  }
  await messages.edit(props.message.id, content);
  cancelEdit();
}

// --- actions ---
function openThread() {
  messages.openThread(props.message);
}

async function confirmDelete() {
  if (!window.confirm("Delete this message? This cannot be undone.")) return;
  await messages.remove(props.message.id);
}
</script>

<template>
  <div
    class="group relative px-5 hover:bg-gray-50"
    :class="compact ? 'py-0.5' : 'py-1'"
  >
    <!-- Hover toolbar -->
    <div
      v-if="!message.is_deleted && !editing"
      ref="pickerWrapRef"
      class="absolute -top-3.5 right-5 z-10 items-center rounded-lg border border-gray-200 bg-white p-0.5 shadow-sm"
      :class="pickerOpen ? 'flex' : 'hidden group-hover:flex'"
    >
      <button
        type="button"
        title="Add reaction"
        class="flex h-7 w-7 items-center justify-center rounded-md text-gray-500 hover:bg-gray-100 hover:text-gray-800"
        @click="pickerOpen = !pickerOpen"
      >
        <SmilePlus :size="16" />
      </button>
      <button
        v-if="!inThread && !message.parent_id"
        type="button"
        title="Reply in thread"
        class="flex h-7 w-7 items-center justify-center rounded-md text-gray-500 hover:bg-gray-100 hover:text-gray-800"
        @click="openThread"
      >
        <MessageSquareText :size="16" />
      </button>
      <button
        v-if="canEdit"
        type="button"
        title="Edit message"
        class="flex h-7 w-7 items-center justify-center rounded-md text-gray-500 hover:bg-gray-100 hover:text-gray-800"
        @click="startEdit"
      >
        <Pencil :size="16" />
      </button>
      <button
        v-if="chat"
        type="button"
        :title="isPinned ? 'Unpin from conversation' : 'Pin to conversation'"
        class="flex h-7 w-7 items-center justify-center rounded-md hover:bg-gray-100"
        :class="isPinned ? 'text-banter-accent' : 'text-gray-500 hover:text-gray-800'"
        @click="chat.togglePin(message)"
      >
        <PinOff v-if="isPinned" :size="16" />
        <Pin v-else :size="16" />
      </button>
      <button
        v-if="chat"
        type="button"
        :title="isSaved ? 'Remove from saved items' : 'Save for later'"
        class="flex h-7 w-7 items-center justify-center rounded-md hover:bg-gray-100"
        :class="isSaved ? 'text-banter-accent' : 'text-gray-500 hover:text-gray-800'"
        @click="chat.toggleSave(message)"
      >
        <BookmarkCheck v-if="isSaved" :size="16" />
        <Bookmark v-else :size="16" />
      </button>
      <button
        v-if="canDelete"
        type="button"
        title="Delete message"
        class="flex h-7 w-7 items-center justify-center rounded-md text-gray-500 hover:bg-red-50 hover:text-red-600"
        @click="confirmDelete"
      >
        <Trash2 :size="16" />
      </button>
      <div v-if="pickerOpen" class="absolute right-0 top-8 z-20">
        <ReactionPicker @select="onPickEmoji" />
      </div>
    </div>

    <div class="flex gap-2.5">
      <!-- Gutter: avatar or hover timestamp -->
      <div class="w-9 shrink-0">
        <UserAvatar v-if="!compact" :user="avatarUser" :size="36" />
        <span
          v-else
          class="hidden pt-0.5 text-right text-[11px] leading-5 text-gray-400 group-hover:block"
          :title="formatFullTime(message.created_at)"
        >
          {{ formatTime(message.created_at) }}
        </span>
      </div>

      <div class="min-w-0 flex-1">
        <div v-if="!compact" class="flex items-baseline gap-2">
          <span class="text-[15px] font-bold leading-5 text-gray-900">{{ senderName }}</span>
          <span
            class="text-xs text-gray-500"
            :title="formatFullTime(message.created_at)"
          >
            {{ formatTime(message.created_at) }}
          </span>
        </div>

        <!-- Edit mode -->
        <div v-if="editing" class="mt-1">
          <textarea
            ref="editRef"
            v-model="editText"
            rows="2"
            class="w-full resize-none rounded-lg border border-gray-300 px-2.5 py-1.5 text-[15px] outline-none focus:border-banter-accent"
            @keydown.enter.exact.prevent="saveEdit"
            @keydown.esc.prevent="cancelEdit"
          ></textarea>
          <p class="mt-0.5 text-xs text-gray-500">
            <span class="font-semibold">Enter</span> to save ·
            <span class="font-semibold">Esc</span> to cancel
          </p>
        </div>

        <!-- Content -->
        <template v-else>
          <p v-if="message.is_deleted" class="text-[15px] italic text-gray-400">
            This message was deleted
          </p>
          <template v-else>
            <div v-if="message.content" class="message-content break-words text-[15px]" v-html="html"></div>
            <span v-if="message.edited_at" class="text-xs text-gray-400">(edited)</span>
          </template>
        </template>

        <AttachmentList
          v-if="!message.is_deleted && message.attachments?.length"
          :attachments="message.attachments"
        />

        <ReactionChips
          v-if="message.reactions?.length"
          :reactions="message.reactions"
          @toggle="(emoji) => messages.toggleReaction(message.id, emoji)"
        />

        <!-- Thread summary -->
        <button
          v-if="!inThread && message.reply_count > 0"
          type="button"
          class="mt-1 flex items-center gap-1.5 rounded-md border border-transparent px-1 py-0.5 text-[13px] font-medium text-banter-accent hover:border-gray-200 hover:bg-white"
          @click="openThread"
        >
          <MessageSquareText :size="14" />
          {{ message.reply_count }} {{ message.reply_count === 1 ? "reply" : "replies" }}
          <span v-if="message.last_reply_at" class="font-normal text-gray-500">
            · last at {{ formatTime(message.last_reply_at) }}
          </span>
        </button>
      </div>
    </div>
  </div>
</template>
