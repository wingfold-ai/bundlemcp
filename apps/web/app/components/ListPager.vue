<script setup lang="ts">
/**
 * First, previous, next and last page of a paged list, and which rows are shown.
 * A control that would leave the list is disabled.
 */
const props = withDefaults(defineProps<{ page: number; total: number; size?: number }>(), {
  size: PAGE_SIZE,
});
const emit = defineEmits<{ "update:page": [page: number] }>();

const shown = computed(() => clampPage(props.page, props.total, props.size));
const last = computed(() => lastPage(props.total, props.size));
const range = computed(() => shownRange(props.page, props.total, props.size));
</script>

<template>
  <nav class="flex items-center gap-2 text-sm" aria-label="Pages" data-testid="pager">
    <span class="tabular-nums text-muted" data-testid="pager-range">{{ range }}</span>
    <UButton
      size="xs"
      variant="outline"
      :disabled="shown <= 1"
      data-testid="pager-first"
      @click="emit('update:page', 1)"
    >
      First
    </UButton>
    <UButton
      size="xs"
      variant="outline"
      :disabled="shown <= 1"
      data-testid="pager-prev"
      @click="emit('update:page', shown - 1)"
    >
      Previous
    </UButton>
    <span class="tabular-nums" data-testid="pager-page">Page {{ shown }} of {{ last }}</span>
    <UButton
      size="xs"
      variant="outline"
      :disabled="shown >= last"
      data-testid="pager-next"
      @click="emit('update:page', shown + 1)"
    >
      Next
    </UButton>
    <UButton
      size="xs"
      variant="outline"
      :disabled="shown >= last"
      data-testid="pager-last"
      @click="emit('update:page', last)"
    >
      Last
    </UButton>
  </nav>
</template>
