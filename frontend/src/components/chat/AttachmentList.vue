<script setup>
import { Download, FileText } from "lucide-vue-next";
import { computed } from "vue";

import { formatFileSize } from "@/components/chat/utils";

const props = defineProps({
  attachments: { type: Array, required: true },
});

const images = computed(() =>
  props.attachments.filter((a) => a.content_type?.startsWith("image/"))
);
const files = computed(() =>
  props.attachments.filter((a) => !a.content_type?.startsWith("image/"))
);
</script>

<template>
  <div class="mt-1 space-y-2">
    <div v-if="images.length" class="flex flex-wrap gap-2">
      <a
        v-for="image in images"
        :key="image.id"
        :href="image.url"
        target="_blank"
        rel="noopener noreferrer"
        class="block"
        :title="image.original_name"
      >
        <img
          :src="image.url"
          :alt="image.original_name"
          class="max-h-64 max-w-full rounded-lg border border-gray-200 object-contain"
          loading="lazy"
        />
      </a>
    </div>
    <div v-if="files.length" class="flex flex-wrap gap-2">
      <a
        v-for="file in files"
        :key="file.id"
        :href="file.url"
        target="_blank"
        rel="noopener noreferrer"
        class="flex max-w-xs items-center gap-2.5 rounded-lg border border-gray-200 bg-gray-50 px-3 py-2 hover:border-gray-300 hover:bg-white"
      >
        <FileText :size="20" class="shrink-0 text-banter-accent" />
        <span class="min-w-0 flex-1">
          <span class="block truncate text-sm font-medium text-gray-800">
            {{ file.original_name }}
          </span>
          <span class="block text-xs text-gray-500">{{ formatFileSize(file.size) }}</span>
        </span>
        <Download :size="16" class="shrink-0 text-gray-400" />
      </a>
    </div>
  </div>
</template>
