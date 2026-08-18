import { defineStore } from "pinia";

import { api } from "@/lib/api";
import router from "@/router";

/**
 * Flatten a DRF error response ({detail: ...} or a field map) into a single
 * human-readable string. Shared by fe-core views/modals.
 */
export function extractApiError(error) {
  const data = error?.response?.data;
  if (!data) return "Something went wrong. Please try again.";
  if (typeof data === "string") return data;
  if (data.detail) return String(data.detail);
  const parts = [];
  for (const [field, value] of Object.entries(data)) {
    const messages = Array.isArray(value) ? value.join(" ") : String(value);
    parts.push(field === "non_field_errors" ? messages : `${field}: ${messages}`);
  }
  return parts.join(" ") || "Something went wrong. Please try again.";
}

export const useAuthStore = defineStore("auth", {
  state: () => ({ user: null }),
  actions: {
    async login(identifier, password) {
      const { data } = await api.post("auth/token/", {
        username: identifier,
        password,
      });
      localStorage.setItem("banter.access", data.access);
      localStorage.setItem("banter.refresh", data.refresh);
      return data;
    },
    async register(payload) {
      const { data } = await api.post("auth/register/", payload);
      localStorage.setItem("banter.access", data.access);
      localStorage.setItem("banter.refresh", data.refresh);
      this.user = data.user;
      return data.user;
    },
    async fetchMe() {
      const { data } = await api.get("users/me/");
      this.user = data;
      return data;
    },
    async updateMe(payloadOrFormData) {
      const { data } = await api.patch("users/me/", payloadOrFormData);
      this.user = data;
      return data;
    },
    logout() {
      localStorage.removeItem("banter.access");
      localStorage.removeItem("banter.refresh");
      this.user = null;
      router.push({ name: "login" });
    },
  },
});
