<script setup>
import { X } from "lucide-vue-next";
import { onBeforeUnmount, onMounted } from "vue";

defineProps({
  title: { type: String, default: "" },
  maxWidth: { type: String, default: "max-w-md" },
});
const emit = defineEmits(["close"]);

function onKeydown(event) {
  if (event.key === "Escape") emit("close");
}
onMounted(() => document.addEventListener("keydown", onKeydown));
onBeforeUnmount(() => document.removeEventListener("keydown", onKeydown));
</script>

<template>
  <Teleport to="body">
    <div
      class="fixed inset-0 z-50 flex items-start justify-center bg-black/50 p-4 pt-[12vh]"
      @mousedown.self="emit('close')"
    >
      <div
        class="flex max-h-[76vh] w-full flex-col overflow-hidden rounded-xl bg-white shadow-2xl"
        :class="maxWidth"
      >
        <div
          class="flex shrink-0 items-center justify-between border-b border-gray-100 px-5 py-3.5"
        >
          <h2 class="truncate text-lg font-bold text-gray-900">{{ title }}</h2>
          <button
            type="button"
            class="rounded-md p-1 text-gray-400 hover:bg-gray-100 hover:text-gray-600"
            aria-label="Close"
            @click="emit('close')"
          >
            <X class="h-5 w-5" />
          </button>
        </div>
        <div class="overflow-y-auto px-5 py-4">
          <slot />
        </div>
      </div>
    </div>
  </Teleport>
</template>
