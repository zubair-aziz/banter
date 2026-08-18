import { defineStore } from "pinia";

import { api } from "@/lib/api";

export const useWorkspacesStore = defineStore("workspaces", {
  state: () => ({ items: [], current: null, members: [] }),
  getters: {
    membersById(state) {
      const map = {};
      for (const member of state.members) map[member.id] = member;
      return map;
    },
    membersByUsername(state) {
      const map = {};
      for (const member of state.members) {
        map[member.username.toLowerCase()] = member;
      }
      return map;
    },
    myRole(state) {
      return state.current?.my_role ?? null;
    },
  },
  actions: {
    async fetchAll() {
      const { data } = await api.get("workspaces/");
      this.items = data;
      return data;
    },
    async fetchOne(id) {
      const { data } = await api.get(`workspaces/${id}/`);
      this.current = data;
      const index = this.items.findIndex((w) => w.id === data.id);
      if (index === -1) this.items.push(data);
      else this.items[index] = data;
      const { data: members } = await api.get(`workspaces/${id}/members/`);
      this.members = members;
      return data;
    },
    async create(name) {
      const { data } = await api.post("workspaces/", { name });
      this.items.push(data);
      return data;
    },
    async invite(email, role = "member") {
      const { data } = await api.post(
        `workspaces/${this.current.id}/invitations/`,
        { email, role }
      );
      return data;
    },
    async acceptInvite(token) {
      const { data } = await api.post("invitations/accept/", { token });
      const workspace = data.workspace;
      const index = this.items.findIndex((w) => w.id === workspace.id);
      if (index === -1) this.items.push(workspace);
      else this.items[index] = workspace;
      return workspace;
    },
    async setMemberRole(userId, role) {
      const { data } = await api.patch(
        `workspaces/${this.current.id}/members/${userId}/`,
        { role }
      );
      const index = this.members.findIndex((m) => m.id === userId);
      if (index !== -1) {
        this.members[index] = { ...this.members[index], ...data };
      }
      return data;
    },
    async removeMember(userId) {
      await api.delete(`workspaces/${this.current.id}/members/${userId}/`);
      this.members = this.members.filter((m) => m.id !== userId);
      if (this.current?.member_count) this.current.member_count -= 1;
    },
    handleRealtimeEvent(event) {
      if (event.type !== "workspace.member.joined") return;
      const member = event.member;
      if (!member) return;
      const index = this.members.findIndex((m) => m.id === member.id);
      if (index === -1) {
        this.members.push(member);
        if (this.current) this.current.member_count += 1;
      } else {
        this.members[index] = member;
      }
    },
  },
});
