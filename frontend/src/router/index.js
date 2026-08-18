import { createRouter, createWebHistory } from "vue-router";

const routes = [
  {
    path: "/login",
    name: "login",
    component: () => import("@/views/LoginView.vue"),
    meta: { public: true },
  },
  {
    path: "/register",
    name: "register",
    component: () => import("@/views/RegisterView.vue"),
    meta: { public: true },
  },
  {
    path: "/invite/:token",
    name: "invite",
    component: () => import("@/views/InviteAcceptView.vue"),
    meta: { public: true },
  },
  {
    path: "/",
    name: "home",
    component: () => import("@/views/WorkspacePickerView.vue"),
  },
  {
    path: "/w/:workspaceId",
    component: () => import("@/layouts/WorkspaceLayout.vue"),
    children: [
      {
        path: "",
        name: "workspace-home",
        component: () => import("@/views/WorkspaceHomeView.vue"),
      },
      {
        path: "c/:conversationId",
        name: "conversation",
        component: () => import("@/views/ConversationView.vue"),
      },
    ],
  },
  { path: "/:pathMatch(.*)*", redirect: "/" },
];

const router = createRouter({
  history: createWebHistory(),
  routes,
});

router.beforeEach((to) => {
  const authed = !!localStorage.getItem("banter.access");
  if (!to.meta.public && !authed) {
    return { name: "login", query: { next: to.fullPath } };
  }
  if (authed && (to.name === "login" || to.name === "register")) {
    return { name: "home" };
  }
});

export default router;
