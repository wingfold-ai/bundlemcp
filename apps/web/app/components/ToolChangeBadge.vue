<script setup lang="ts">
/**
 * A tool's "changed" marker: what kinds of change discovery found since an admin last
 * acknowledged the tool, opening the differences and the acknowledge action.
 */
import type { components } from "~~/types/api";
import { diffTokens, jsonLines, words, type DiffPart } from "~/utils/tokenDiff";

type ToolVersionRead = components["schemas"]["ToolVersionRead"];
type ToolChangeKind = components["schemas"]["ToolChangeKind"];

const props = defineProps<{
  serverName: string;
  toolName: string;
  pendingChanges: ToolChangeKind[];
  changedSince: string | null;
  acknowledgedVersion: number;
  /** The server requires approval, so clients do not see the tool until it is approved. */
  awaitingApproval?: boolean;
}>();

const CHANGE_LABEL: Record<ToolChangeKind, string> = {
  text: "text",
  schema_additive: "schema added to",
  schema_breaking: "schema breaking",
  removed: "removed",
  reappeared: "reappeared",
  added: "new tool",
};

const api = useApi();
const open = ref(false);
const versions = ref<ToolVersionRead[]>([]);
const loadError = ref("");

const summary = computed(() => props.pendingChanges.map((k) => CHANGE_LABEL[k]).join(", "));
const breaking = computed(() => props.pendingChanges.includes("schema_breaking"));

watch(open, async (isOpen) => {
  if (!isOpen) return;
  loadError.value = "";
  const result = await api.GET("/api/v1/upstreams/{name}/tools/{tool}/versions", {
    params: { path: { name: props.serverName, tool: props.toolName } },
  });
  if (result.error) loadError.value = apiErrorMessage(result.error);
  versions.value = result.data ?? [];
});

const added = computed(() => props.pendingChanges.includes("added"));

/** The reviewed version, or the oldest one still kept when it has been dropped since.
 * A new tool has none: its whole definition is shown against nothing. */
const EMPTY: ToolVersionRead = {
  version: 0,
  title: null,
  description: null,
  input_schema: {},
  output_schema: null,
  annotations: null,
  id: "",
  changes: [],
  first_seen_at: "",
};
const before = computed(() =>
  added.value
    ? EMPTY
    : (versions.value.find((v) => v.version === props.acknowledgedVersion) ??
      versions.value.at(-1)),
);
const dialogDescription = computed(() =>
  props.awaitingApproval
    ? "What discovery found since the tool was last approved. Clients do not see this tool until it is approved."
    : "What discovery found since the tool was last approved. Clients are already served the new definition.",
);
const after = computed(() => versions.value[0]);

type Section = { label: string; parts: DiffPart[]; mono: boolean };
const sections = computed<Section[]>(() => {
  const a = before.value;
  const b = after.value;
  if (!a || !b || a.version === b.version) return [];
  const all: Section[] = [
    { label: "Title", parts: diffTokens(words(a.title), words(b.title)), mono: false },
    {
      label: "Description",
      parts: diffTokens(words(a.description), words(b.description)),
      mono: false,
    },
    {
      label: "Input schema",
      parts: diffTokens(jsonLines(a.input_schema), jsonLines(b.input_schema)),
      mono: true,
    },
    {
      label: "Output schema",
      parts: diffTokens(jsonLines(a.output_schema), jsonLines(b.output_schema)),
      mono: true,
    },
    {
      label: "Annotations",
      parts: diffTokens(jsonLines(a.annotations), jsonLines(b.annotations)),
      mono: true,
    },
  ];
  return all.filter((s) => s.parts.some((p) => p.kind !== "same"));
});

const { run, busy, error } = useAction(
  () =>
    api.POST("/api/v1/upstreams/{name}/tools/{tool}:acknowledge", {
      params: { path: { name: props.serverName, tool: props.toolName } },
    }),
  {
    invalidates: () => [
      queryKeys.upstreamTools(props.serverName),
      queryKeys.changedTools,
      queryKeys.bundles,
      queryKeys.catalogue,
    ],
  },
);

async function acknowledge() {
  if (await run()) open.value = false;
}
</script>

<template>
  <UModal
    v-model:open="open"
    :title="`${serverName} / ${toolName} ${added ? 'is new' : 'changed'}`"
    :description="dialogDescription"
  >
    <UBadge
      as="button"
      type="button"
      icon="i-lucide-file-diff"
      :color="breaking || awaitingApproval ? 'error' : 'warning'"
      variant="subtle"
      class="cursor-pointer"
      :title="awaitingApproval ? `Not served until approved: ${summary}` : `Changed: ${summary}`"
      :data-testid="`tool-changed-${toolName}`"
      >{{ awaitingApproval ? "awaiting approval" : "changed" }}</UBadge
    >
    <template #body>
      <div class="space-y-4" :data-testid="`tool-change-dialog-${toolName}`">
        <p class="text-sm">
          <span class="font-medium">{{ summary }}</span>
          <span v-if="changedSince" class="text-muted">
            · first found <TimestampText :value="changedSince" />
          </span>
        </p>
        <p v-if="loadError" class="text-red-600 text-sm">{{ loadError }}</p>
        <p v-else-if="versions.length > 0 && sections.length === 0" class="text-sm text-muted">
          The definition is the same as the approved one; the tool was removed or came back.
        </p>
        <section v-for="s in sections" :key="s.label" class="space-y-1">
          <h3 class="text-xs font-semibold uppercase text-muted">{{ s.label }}</h3>
          <pre
            class="whitespace-pre-wrap break-words rounded bg-elevated p-2 text-sm"
            :class="s.mono ? 'font-mono text-xs' : 'font-sans'"
            :data-testid="`diff-${s.label.toLowerCase().replace(' ', '-')}`"
          ><span
            v-for="(p, i) in s.parts"
            :key="i"
            :class="{
              'bg-red-500/15 text-red-700 line-through dark:text-red-300': p.kind === 'removed',
              'bg-green-500/15 text-green-700 dark:text-green-300': p.kind === 'added',
            }"
            :data-diff="p.kind"
          >{{ p.text }}</span></pre>
        </section>
        <p v-if="error" class="text-red-600 text-sm" data-testid="error">{{ error }}</p>
      </div>
    </template>
    <template #footer>
      <div class="flex w-full justify-end gap-2">
        <UButton variant="ghost" @click="open = false">Close</UButton>
        <UButton :loading="busy" data-testid="acknowledge-tool" @click="acknowledge"
          >Approve</UButton
        >
      </div>
    </template>
  </UModal>
</template>
