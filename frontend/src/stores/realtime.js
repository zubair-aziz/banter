import { defineStore } from "pinia";

import { ensureNotifyPermission, maybeNotify } from "@/lib/notify";
import { WorkspaceSocket } from "@/lib/ws";
import { useAuthStore } from "@/stores/auth";
import { useConversationsStore } from "@/stores/conversations";
import { useMessagesStore } from "@/stores/messages";
import { useNotificationsStore } from "@/stores/notifications";
import { useWorkspacesStore } from "@/stores/workspaces";

const TYPING_TTL_MS = 4000;
const TYPING_THROTTLE_MS = 3000;

// The raw socket is kept outside reactive state on purpose.
let socket = null;
const lastTypingSentAt = {};

export const useRealtimeStore = defineStore("realtime", {
  state: () => ({
    workspaceId: null,
    connected: false,
    onlineUserIds: new Set(),
    typing: {},
  }),
  actions: {
    connect(workspaceId) {
      this.disconnect();
      this.workspaceId = workspaceId;

      const workspaces = useWorkspacesStore();
      const conversations = useConversationsStore();
      const messages = useMessagesStore();
      const notifications = useNotificationsStore();
      const auth = useAuthStore();

      ensureNotifyPermission();

      socket = new WorkspaceSocket(workspaceId);
      socket.on("*", (event) => {
        switch (event.type) {
          case "ready":
            this.connected = true;
            this.onlineUserIds = new Set(event.online_user_ids || []);
            break;
          case "presence": {
            const next = new Set(this.onlineUserIds);
            if (event.status === "online") next.add(event.user_id);
            else next.delete(event.user_id);
            this.onlineUserIds = next;
            break;
          }
          case "typing":
            this.trackTyping(event);
            break;
          default:
            break;
        }
        workspaces.handleRealtimeEvent(event);
        conversations.handleRealtimeEvent(event);
        messages.handleRealtimeEvent(event);
        notifications.handleRealtimeEvent(event);
        maybeNotify(event, { conversations, auth, workspaceId });
      });
      socket.connect();
    },
    disconnect() {
      if (socket) {
        socket.close();
        socket = null;
      }
      this.workspaceId = null;
      this.connected = false;
      this.onlineUserIds = new Set();
      this.typing = {};
    },
    trackTyping(event) {
      const auth = useAuthStore();
      if (!event.user || event.user.id === auth.user?.id) return;
      const convId = event.conversation_id;
      const entries = (this.typing[convId] || []).filter(
        (entry) => entry.user.id !== event.user.id
      );
      entries.push({ user: event.user, at: Date.now() });
      this.typing = { ...this.typing, [convId]: entries };
      setTimeout(() => this.pruneTyping(convId), TYPING_TTL_MS + 100);
    },
    pruneTyping(convId) {
      const now = Date.now();
      const entries = (this.typing[convId] || []).filter(
        (entry) => now - entry.at < TYPING_TTL_MS
      );
      this.typing = { ...this.typing, [convId]: entries };
    },
    sendTyping(convId) {
      const now = Date.now();
      if (now - (lastTypingSentAt[convId] || 0) < TYPING_THROTTLE_MS) return;
      lastTypingSentAt[convId] = now;
      socket?.typing(convId);
    },
    subscribe(convId) {
      socket?.subscribe(convId);
    },
    unsubscribe(convId) {
      socket?.unsubscribe(convId);
    },
    isOnline(userId) {
      return this.onlineUserIds.has(userId);
    },
    typingUsers(convId) {
      const now = Date.now();
      return (this.typing[convId] || [])
        .filter((entry) => now - entry.at < TYPING_TTL_MS)
        .map((entry) => entry.user);
    },
  },
});
