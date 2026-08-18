<script setup>
import { computed, onMounted, ref } from "vue";

const emit = defineEmits(["select"]);

const EMOJIS = [
  { emoji: "👍", name: "thumbs up +1 approve yes" },
  { emoji: "👎", name: "thumbs down -1 no" },
  { emoji: "😀", name: "grinning happy smile" },
  { emoji: "😂", name: "joy laughing tears funny lol" },
  { emoji: "🤣", name: "rofl rolling laughing funny" },
  { emoji: "😊", name: "blush smile happy" },
  { emoji: "😍", name: "heart eyes love" },
  { emoji: "🤩", name: "star struck wow amazing" },
  { emoji: "🤔", name: "thinking hmm consider" },
  { emoji: "😅", name: "sweat smile relief phew" },
  { emoji: "😎", name: "cool sunglasses" },
  { emoji: "🙂", name: "slight smile ok" },
  { emoji: "😢", name: "cry sad tear" },
  { emoji: "😭", name: "sob crying loudly sad" },
  { emoji: "😡", name: "angry mad rage" },
  { emoji: "🤯", name: "mind blown exploding head wow" },
  { emoji: "🥳", name: "party face celebrate birthday" },
  { emoji: "😴", name: "sleeping tired zzz" },
  { emoji: "🙃", name: "upside down silly sarcasm" },
  { emoji: "😬", name: "grimace awkward yikes" },
  { emoji: "👀", name: "eyes looking watching" },
  { emoji: "👏", name: "clap applause bravo" },
  { emoji: "🙌", name: "raised hands hooray praise" },
  { emoji: "🤝", name: "handshake deal agree" },
  { emoji: "💪", name: "muscle flex strong" },
  { emoji: "🙏", name: "pray please thanks" },
  { emoji: "👋", name: "wave hello goodbye hi" },
  { emoji: "✌️", name: "victory peace" },
  { emoji: "🤞", name: "fingers crossed luck hope" },
  { emoji: "👌", name: "ok perfect" },
  { emoji: "❤️", name: "heart love red" },
  { emoji: "💜", name: "purple heart love banter" },
  { emoji: "💯", name: "hundred perfect score" },
  { emoji: "🔥", name: "fire hot lit" },
  { emoji: "✨", name: "sparkles magic shiny" },
  { emoji: "⭐", name: "star favorite" },
  { emoji: "🎉", name: "tada party celebrate confetti" },
  { emoji: "🚀", name: "rocket ship launch fast" },
  { emoji: "☕", name: "coffee break tea" },
  { emoji: "🍕", name: "pizza food lunch" },
  { emoji: "🍺", name: "beer drink cheers" },
  { emoji: "🏆", name: "trophy winner champion" },
  { emoji: "✅", name: "check mark done complete yes" },
  { emoji: "❌", name: "cross mark x no wrong" },
  { emoji: "⚠️", name: "warning caution alert" },
  { emoji: "❓", name: "question mark help" },
  { emoji: "💡", name: "light bulb idea" },
  { emoji: "🐛", name: "bug insect issue" },
];

const search = ref("");
const inputRef = ref(null);

const filtered = computed(() => {
  const query = search.value.trim().toLowerCase();
  if (!query) return EMOJIS;
  return EMOJIS.filter((item) => item.name.includes(query));
});

onMounted(() => inputRef.value?.focus());
</script>

<template>
  <div class="w-72 rounded-xl border border-gray-200 bg-white p-2 shadow-xl">
    <input
      ref="inputRef"
      v-model="search"
      type="text"
      placeholder="Search emoji"
      class="mb-2 w-full rounded-lg border border-gray-300 px-2.5 py-1.5 text-sm outline-none focus:border-banter-accent"
      @keydown.stop
    />
    <div class="grid max-h-44 grid-cols-8 gap-0.5 overflow-y-auto">
      <button
        v-for="item in filtered"
        :key="item.emoji"
        type="button"
        :title="item.name"
        class="flex h-8 w-8 items-center justify-center rounded text-xl leading-none hover:bg-gray-100"
        @click="emit('select', item.emoji)"
      >
        {{ item.emoji }}
      </button>
    </div>
    <p v-if="!filtered.length" class="px-1 py-2 text-sm text-gray-500">No emoji found</p>
  </div>
</template>
