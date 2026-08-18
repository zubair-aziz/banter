<script setup>
defineProps({
  online: { type: Boolean, default: false },
});
</script>

<template>
  <span
    class="inline-block h-2 w-2 shrink-0 rounded-full"
    :class="online ? 'bg-banter-green' : 'border border-gray-400 bg-transparent'"
    :title="online ? 'Online' : 'Offline'"
  ></span>
</template>
