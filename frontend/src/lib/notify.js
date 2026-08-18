import router from "@/router";

/**
 * Desktop/browser notifications for mentions, thread replies, and DMs.
 * Works in any browser tab and in the Banter desktop app (Electron).
 */
export function ensureNotifyPermission() {
  if (!("Notification" in window)) return;
  if (Notification.permission === "default") {
    Notification.requestPermission();
  }
}

const VERBS = {
  mention: "mentioned you",
  thread_reply: "replied in a thread",
  channel_added: "added you to a channel",
};

let lastShownAt = 0;

export function maybeNotify(event, { conversations, auth, workspaceId }) {
  if (!("Notification" in window) || Notification.permission !== "granted") return;
  if (document.hasFocus()) return;

  let title = null;
  let body = null;
  let conversationId = null;

  if (event.type === "notification.created") {
    const n = event.notification;
    const actor = n.actor?.display_name || n.actor?.username || "Someone";
    title = `${actor} ${VERBS[n.type] || "sent you a notification"}`;
    body = n.message_preview || "";
    conversationId = n.conversation_id;
  } else if (event.type === "message.created") {
    const msg = event.message;
    const conv = (conversations.items || []).find((c) => c.id === msg.conversation_id);
    if (!conv || (conv.type !== "dm" && conv.type !== "group_dm")) return;
    if (!msg.sender || msg.sender.id === auth.user?.id) return;
    title = msg.sender.display_name || msg.sender.username;
    body = (msg.content || "").slice(0, 140) || "Sent an attachment";
    conversationId = msg.conversation_id;
  } else {
    return;
  }

  const now = Date.now();
  if (now - lastShownAt < 1000) return;
  lastShownAt = now;

  const notification = new Notification(title, { body });
  notification.onclick = () => {
    window.focus();
    if (conversationId && workspaceId) {
      router.push({
        name: "conversation",
        params: { workspaceId, conversationId },
      });
    }
  };
}
