<script setup>
import { FileText, Loader2, Paperclip, Send, Smile, X } from "lucide-vue-next";
import { computed, nextTick, ref } from "vue";

import ReactionPicker from "@/components/chat/ReactionPicker.vue";
import { formatFileSize, useClickOutside } from "@/components/chat/utils";
import UserAvatar from "@/components/common/UserAvatar.vue";
import { useMessagesStore } from "@/stores/messages";
import { useRealtimeStore } from "@/stores/realtime";
import { useWorkspacesStore } from "@/stores/workspaces";

const props = defineProps({
  conversationId: { type: Number, required: true },
  parentId: { type: Number, default: null },
  placeholder: { type: String, default: "Message" },
});
const emit = defineEmits(["sent"]);

const messages = useMessagesStore();
const realtime = useRealtimeStore();
const workspaces = useWorkspacesStore();

const text = ref("");
const sending = ref(false);
const error = ref("");
const textareaRef = ref(null);
const fileInputRef = ref(null);

// --- pending attachments ---
const pending = ref([]); // { key, name, size, contentType, attachment | null }
const uploading = computed(() => pending.value.some((p) => !p.attachment));

function pickFiles() {
  fileInputRef.value?.click();
}

function onFiles(event) {
  const files = [...event.target.files];
  event.target.value = "";
  for (const file of files) {
    const item = {
      key: `${Date.now()}-${file.name}-${Math.random().toString(36).slice(2)}`,
      name: file.name,
      size: file.size,
      contentType: file.type,
      attachment: null,
    };
    pending.value.push(item);
    messages
      .upload(file)
      .then((attachment) => {
        pending.value = pending.value.map((p) =>
          p.key === item.key ? { ...p, attachment } : p
        );
      })
      .catch(() => {
        pending.value = pending.value.filter((p) => p.key !== item.key);
        error.value = `Failed to upload ${file.name}`;
      });
  }
}

function removePending(key) {
  pending.value = pending.value.filter((p) => p.key !== key);
}

// --- emoji picker ---
const emojiOpen = ref(false);
const emojiWrapRef = ref(null);
useClickOutside(emojiWrapRef, () => (emojiOpen.value = false));

function insertAtCursor(str) {
  const el = textareaRef.value;
  const start = el?.selectionStart ?? text.value.length;
  const end = el?.selectionEnd ?? start;
  text.value = text.value.slice(0, start) + str + text.value.slice(end);
  nextTick(() => {
    el?.focus();
    if (el) el.selectionStart = el.selectionEnd = start + str.length;
    autoGrow();
  });
}

function onEmojiPick(emoji) {
  emojiOpen.value = false;
  insertAtCursor(emoji);
}

// --- @mention autocomplete ---
const mentionQuery = ref(null); // null = closed, "" = "@" just typed
const mentionIndex = ref(0);

const mentionCandidates = computed(() => {
  if (mentionQuery.value === null) return [];
  const query = mentionQuery.value;
  return (workspaces.members || [])
    .filter(
      (member) =>
        member.username.toLowerCase().includes(query) ||
        (member.display_name || "").toLowerCase().includes(query)
    )
    .slice(0, 8);
});

const mentionOpen = computed(() => mentionQuery.value !== null && mentionCandidates.value.length > 0);

function updateMention() {
  const el = textareaRef.value;
  if (!el) {
    mentionQuery.value = null;
    return;
  }
  const upToCursor = text.value.slice(0, el.selectionStart);
  const match = /(^|\s)@([a-zA-Z0-9_.-]*)$/.exec(upToCursor);
  mentionQuery.value = match ? match[2].toLowerCase() : null;
  mentionIndex.value = 0;
}

function pickMention(member) {
  const el = textareaRef.value;
  if (!el) return;
  const cursor = el.selectionStart;
  const upToCursor = text.value.slice(0, cursor);
  const replaced = upToCursor.replace(/@([a-zA-Z0-9_.-]*)$/, `@${member.username} `);
  text.value = replaced + text.value.slice(cursor);
  mentionQuery.value = null;
  nextTick(() => {
    el.focus();
    el.selectionStart = el.selectionEnd = replaced.length;
    autoGrow();
  });
}

// --- textarea behavior ---
function autoGrow() {
  const el = textareaRef.value;
  if (!el) return;
  el.style.height = "auto";
  el.style.height = `${Math.min(el.scrollHeight, 192)}px`;
}

function onInput() {
  autoGrow();
  updateMention();
  error.value = "";
  realtime.sendTyping(props.conversationId);
}

function onKeydown(event) {
  if (event.isComposing) return;
  if (mentionOpen.value) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      mentionIndex.value = (mentionIndex.value + 1) % mentionCandidates.value.length;
      return;
    }
    if (event.key === "ArrowUp") {
      event.preventDefault();
      mentionIndex.value =
        (mentionIndex.value - 1 + mentionCandidates.value.length) %
        mentionCandidates.value.length;
      return;
    }
    if (event.key === "Enter" || event.key === "Tab") {
      event.preventDefault();
      pickMention(mentionCandidates.value[mentionIndex.value]);
      return;
    }
    if (event.key === "Escape") {
      event.preventDefault();
      mentionQuery.value = null;
      return;
    }
  }
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    submit();
  }
}

const canSend = computed(() => {
  if (sending.value || uploading.value) return false;
  return !!text.value.trim() || pending.value.some((p) => p.attachment);
});

async function submit() {
  if (!canSend.value) return;
  const content = text.value.trim();
  const attachmentIds = pending.value.filter((p) => p.attachment).map((p) => p.attachment.id);
  sending.value = true;
  error.value = "";
  try {
    await messages.send(props.conversationId, {
      content,
      parentId: props.parentId,
      attachmentIds,
    });
    text.value = "";
    pending.value = [];
    mentionQuery.value = null;
    await nextTick();
    autoGrow();
    emit("sent");
  } catch (err) {
    error.value = err.response?.data?.detail || "Could not send the message. Try again.";
  } finally {
    sending.value = false;
    textareaRef.value?.focus();
  }
}
</script>

<template>
  <div
    class="relative rounded-xl border border-gray-300 bg-white transition-colors focus-within:border-banter-accent"
  >
    <!-- @mention autocomplete -->
    <div
      v-if="mentionOpen"
      class="absolute bottom-full left-2 z-30 mb-1 w-72 overflow-hidden rounded-lg border border-gray-200 bg-white shadow-xl"
    >
      <button
        v-for="(member, index) in mentionCandidates"
        :key="member.id"
        type="button"
        class="flex w-full items-center gap-2 px-3 py-1.5 text-left text-sm"
        :class="index === mentionIndex ? 'bg-banter-accent text-white' : 'hover:bg-gray-50'"
        @mousedown.prevent="pickMention(member)"
        @mouseenter="mentionIndex = index"
      >
        <UserAvatar :user="member" :size="20" />
        <span class="truncate font-medium">{{ member.display_name || member.username }}</span>
        <span
          class="truncate text-xs"
          :class="index === mentionIndex ? 'text-white/70' : 'text-gray-500'"
        >
          @{{ member.username }}
        </span>
      </button>
    </div>

    <!-- Pending attachment chips -->
    <div v-if="pending.length" class="flex flex-wrap gap-2 px-3 pt-2">
      <span
        v-for="item in pending"
        :key="item.key"
        class="flex items-center gap-1.5 rounded-lg border border-gray-200 bg-gray-50 px-2 py-1 text-xs text-gray-700"
      >
        <Loader2 v-if="!item.attachment" :size="12" class="animate-spin text-banter-accent" />
        <FileText v-else :size="12" class="text-banter-accent" />
        <span class="max-w-[10rem] truncate font-medium">{{ item.name }}</span>
        <span class="text-gray-400">{{ formatFileSize(item.size) }}</span>
        <button
          type="button"
          class="text-gray-400 hover:text-gray-700"
          title="Remove attachment"
          @click="removePending(item.key)"
        >
          <X :size="12" />
        </button>
      </span>
    </div>

    <textarea
      ref="textareaRef"
      v-model="text"
      rows="1"
      :placeholder="placeholder"
      class="max-h-48 w-full resize-none bg-transparent px-3 pb-1 pt-2.5 text-[15px] outline-none placeholder:text-gray-400"
      @input="onInput"
      @keydown="onKeydown"
      @click="updateMention"
    ></textarea>

    <div class="flex items-center justify-between px-2 pb-1.5">
      <div class="flex items-center gap-0.5">
        <button
          type="button"
          title="Attach files"
          class="flex h-7 w-7 items-center justify-center rounded-md text-gray-500 hover:bg-gray-100 hover:text-gray-800"
          @click="pickFiles"
        >
          <Paperclip :size="16" />
        </button>
        <div ref="emojiWrapRef" class="relative">
          <button
            type="button"
            title="Add emoji"
            class="flex h-7 w-7 items-center justify-center rounded-md text-gray-500 hover:bg-gray-100 hover:text-gray-800"
            @click="emojiOpen = !emojiOpen"
          >
            <Smile :size="16" />
          </button>
          <div v-if="emojiOpen" class="absolute bottom-9 left-0 z-30">
            <ReactionPicker @select="onEmojiPick" />
          </div>
        </div>
        <input
          ref="fileInputRef"
          type="file"
          multiple
          class="hidden"
          @change="onFiles"
        />
      </div>
      <div class="flex items-center gap-2">
        <span v-if="error" class="text-xs text-red-600">{{ error }}</span>
        <button
          type="button"
          title="Send message"
          class="flex h-7 w-8 items-center justify-center rounded-lg bg-banter-accent text-white transition-opacity hover:bg-banter-sidebaractive disabled:cursor-not-allowed disabled:opacity-40"
          :disabled="!canSend"
          @click="submit"
        >
          <Loader2 v-if="sending" :size="14" class="animate-spin" />
          <Send v-else :size="14" />
        </button>
      </div>
    </div>
  </div>
</template>
