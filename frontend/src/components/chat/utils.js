import { format, isToday, isYesterday } from "date-fns";
import { onBeforeUnmount, onMounted } from "vue";

export function formatTime(iso) {
  if (!iso) return "";
  return format(new Date(iso), "HH:mm");
}

export function formatFullTime(iso) {
  if (!iso) return "";
  return format(new Date(iso), "MMMM d, yyyy 'at' HH:mm");
}

export function dayKey(iso) {
  return new Date(iso).toDateString();
}

export function dayLabel(iso) {
  const date = new Date(iso);
  if (isToday(date)) return "Today";
  if (isYesterday(date)) return "Yesterday";
  return format(date, "MMMM d, yyyy");
}

export function formatFileSize(bytes) {
  if (!bytes && bytes !== 0) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function userName(user) {
  if (!user) return "Former member";
  return user.display_name || user.username;
}

export function conversationTitle(conversation) {
  if (!conversation) return "";
  if (conversation.type === "public" || conversation.type === "private") {
    return conversation.name;
  }
  const others = conversation.other_users || [];
  if (!others.length) return "Just you";
  return others.map((u) => userName(u)).join(", ");
}

/**
 * Close-on-outside-click helper. `elRef` should wrap both the trigger button
 * and the popover so toggling the trigger doesn't immediately re-close it.
 */
export function useClickOutside(elRef, handler) {
  function onPointerDown(event) {
    if (elRef.value && !elRef.value.contains(event.target)) handler(event);
  }
  onMounted(() => document.addEventListener("mousedown", onPointerDown));
  onBeforeUnmount(() => document.removeEventListener("mousedown", onPointerDown));
}
