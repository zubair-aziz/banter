import { defineStore } from "pinia";

import { api } from "@/lib/api";

export const useNotificationsStore = defineStore("notifications", {
  state: () => ({ items: [], workspaceId: null }),
  getters: {
    unreadCount(state) {
      return state.items.filter((n) => !n.is_read).length;
    },
  },
  actions: {
    async fetch(workspaceId) {
      this.workspaceId = workspaceId;
      const { data } = await api.get("notifications/", {
        params: { workspace: workspaceId },
      });
      this.items = data;
      return data;
    },
    async markRead(id) {
      const item = this.items.find((n) => n.id === id);
      if (item) item.is_read = true;
      await api.post(`notifications/${id}/read/`);
    },
    async markAllRead() {
      for (const item of this.items) item.is_read = true;
      await api.post("notifications/read_all/", {
        workspace: this.workspaceId,
      });
    },
    handleRealtimeEvent(event) {
      if (event.type !== "notification.created") return;
      const notification = event.notification;
      if (!notification) return;
      if (this.workspaceId && notification.workspace_id !== this.workspaceId) {
        return;
      }
      if (!this.items.some((n) => n.id === notification.id)) {
        this.items.unshift(notification);
      }
    },
  },
});
