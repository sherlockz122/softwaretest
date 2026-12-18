<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref } from "vue";
const props = defineProps({ text: { type: String, required: true } });
const open = ref(false);
const trigger = ref(null);
const bubble = ref(null);
const bubbleStyle = ref({});
const WIDTH = 320;
function show() {
  const el = trigger.value;
  if (!el) return;
  const rect = el.getBoundingClientRect();
  const width = Math.min(WIDTH, window.innerWidth - 16);
  const left = Math.min(
    Math.max(8, rect.left + rect.width / 2 - width / 2),
    window.innerWidth - width - 8,
  );
  bubbleStyle.value = {
    left: `${left}px`,
    top: "0px",
    width: `${width}px`,
    visibility: "hidden",
  };
  open.value = true;
  nextTick(() => {
    const el2 = bubble.value;
    if (!el2) return;
    const height = el2.offsetHeight;
    let top = rect.top - height - 8;
    if (top < 8) top = rect.bottom + 8;
    bubbleStyle.value = { ...bubbleStyle.value, top: `${top}px`, visibility: "visible" };
  });
}
function hide() {
  open.value = false;
}
function toggle() {
  if (open.value) hide();
  else show();
}
onMounted(() => window.addEventListener("scroll", hide, true));
onBeforeUnmount(() => window.removeEventListener("scroll", hide, true));
</script>
<template>
  <span
    ref="trigger"
    class="tip-hint"
    tabindex="0"
    role="note"
    :aria-label="props.text"
    @mouseenter="show"
    @mouseleave="hide"
    @focus="show"
    @blur="hide"
    @click.prevent="toggle"
    >?</span
  >
  <Teleport to="body">
    <div
      v-if="open"
      ref="bubble"
      class="tip-hint-bubble"
      :style="bubbleStyle"
      role="tooltip"
    >
      {{ props.text }}
    </div>
  </Teleport>
</template>
