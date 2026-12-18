<script setup>
defineProps({
  text: { type: String, default: "正在读取…" },
  rows: { type: Number, default: 3 },
});
</script>
<template>
  <div class="skeleton" role="status" :aria-label="text">
    <span class="sr-only">{{ text }}</span>
    <div
      v-for="n in rows"
      :key="n"
      class="skeleton-row"
      :style="{ width: `${100 - (n - 1) * 8}%` }"
    ></div>
  </div>
</template>
