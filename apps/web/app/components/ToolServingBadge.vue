<script setup lang="ts">
/** Why a tool is not served (stale, deactivated, server suspended); nothing when it is. */
import type { components } from "~~/types/api";

const props = defineProps<{ serving: components["schemas"]["ToolServing"]; testid: string }>();
const badge = computed(() => servingBadge(props.serving));
</script>

<template>
  <UBadge
    v-if="badge"
    :icon="badge.icon"
    :color="badge.color"
    variant="subtle"
    :title="badge.title"
    :data-testid="testid"
    >{{ badge.label }}</UBadge
  >
</template>
