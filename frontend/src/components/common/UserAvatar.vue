<script setup>
import { computed } from "vue";

const props = defineProps({
  user: { type: Object, default: null },
  size: { type: Number, default: 36 },
});

const COLORS = [
  "#7C3AED",
  "#DB2777",
  "#EA580C",
  "#16A34A",
  "#0891B2",
  "#2563EB",
  "#C026D3",
  "#DC2626",
  "#65A30D",
  "#0D9488",
];

const label = computed(
  () => props.user?.display_name || props.user?.username || "?"
);
const initial = computed(() => label.value.trim().charAt(0).toUpperCase() || "?");
const background = computed(() => {
  if (!props.user) return "#9CA3AF";
  const key = props.user.username || String(props.user.id || "");
  let hash = 0;
  for (let i = 0; i < key.length; i += 1) {
    hash = (hash * 31 + key.charCodeAt(i)) >>> 0;
  }
  return COLORS[hash % COLORS.length];
});
const boxStyle = computed(() => ({
  width: `${props.size}px`,
  height: `${props.size}px`,
  fontSize: `${Math.round(props.size * 0.45)}px`,
  borderRadius: `${Math.max(4, Math.round(props.size * 0.17))}px`,
}));
</script>

<template>
  <img
    v-if="user?.avatar_url"
    :src="user.avatar_url"
    :alt="label"
    :style="boxStyle"
    class="shrink-0 object-cover"
  />
  <div
    v-else
    :style="{ ...boxStyle, backgroundColor: background }"
    class="flex shrink-0 select-none items-center justify-center font-semibold leading-none text-white"
  >
    {{ initial }}
  </div>
</template>
