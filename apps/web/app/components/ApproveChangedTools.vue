<script setup lang="ts">
/**
 * Approving every changed tool of one server at once. The confirmation lists the tools it
 * will approve and sends exactly those, each at the version shown, so a tool that changes
 * again meanwhile is refused instead of approved unseen. There is no approval across servers.
 */
import type { components } from "~~/types/api";

type ToolRead = components["schemas"]["ToolRead"];

const props = defineProps<{ serverName: string; tools: ToolRead[] }>();

const api = useApi();
const open = ref(false);
/** The list the dialog shows, frozen when it opens, so it is what gets approved. */
const listed = ref<ToolRead[]>([]);

const changed = computed(() => props.tools.filter((t) => t.changed));

const { run, busy, error } = useAction(
  () =>
    api.POST("/api/v1/upstreams/{name}/tools:acknowledge", {
      params: { path: { name: props.serverName } },
      body: { tools: listed.value.map((t) => ({ name: t.name, version: t.version })) },
    }),
  {
    // the same reads as approving one tool, plus the server list's changed count
    invalidates: () => [
      queryKeys.upstreamTools(props.serverName),
      queryKeys.changedTools,
      queryKeys.upstreams,
      queryKeys.bundles,
      queryKeys.catalogue,
    ],
  },
);

function show() {
  error.value = "";
  listed.value = changed.value;
  open.value = true;
}

async function approve() {
  if (await run()) {
    open.value = false;
    return;
  }
  // a tool changed again: show the tools as they are now, so a second confirmation
  // approves what is on screen
  await invalidate(queryKeys.upstreamTools(props.serverName));
  await nextTick();
  listed.value = changed.value;
}
</script>

<template>
  <UModal
    v-model:open="open"
    :title="`Approve ${listed.length} changed tools of ${serverName}`"
    description="Each tool is approved at the definition discovery found last. Open a tool's badge to see what changed."
  >
    <UButton
      v-if="changed.length > 0"
      size="xs"
      variant="soft"
      data-testid="approve-all-tools"
      @click="show"
      >Approve all ({{ changed.length }})</UButton
    >
    <template #body>
      <div class="space-y-3" data-testid="approve-all-dialog">
        <ul class="divide-y divide-default text-sm">
          <li
            v-for="t in listed"
            :key="t.id"
            class="flex items-center gap-2 py-1.5"
            :data-testid="`approve-all-tool-${t.name}`"
          >
            <span class="font-medium">{{ t.name }}</span>
            <span class="text-muted">{{ toolChangeSummary(t.pending_changes) }}</span>
            <UBadge
              v-if="t.pending_changes.includes('schema_breaking')"
              color="error"
              variant="subtle"
              size="sm"
              :data-testid="`approve-all-breaking-${t.name}`"
              >breaking</UBadge
            >
            <UBadge
              v-if="t.serving === 'awaiting_approval'"
              color="warning"
              variant="subtle"
              size="sm"
              >not served until approved</UBadge
            >
          </li>
        </ul>
        <p v-if="listed.length === 0" class="text-sm text-muted">No tool is marked changed now.</p>
        <p v-if="error" class="text-red-600 text-sm" data-testid="approve-all-error">
          {{ error }} The list now shows the tools as they are.
        </p>
      </div>
    </template>
    <template #footer>
      <div class="flex w-full justify-end gap-2">
        <UButton variant="ghost" data-testid="approve-all-cancel" @click="open = false"
          >Cancel</UButton
        >
        <UButton
          :loading="busy"
          :disabled="listed.length === 0"
          data-testid="approve-all-confirm"
          @click="approve"
          >Approve {{ listed.length }}</UButton
        >
      </div>
    </template>
  </UModal>
</template>
