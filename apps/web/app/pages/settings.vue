<script setup lang="ts">
import type { components } from "~~/types/api";

type ToolApprovalPolicy = components["schemas"]["ToolApprovalPolicy"];

const api = useApi();

const errorMsg = ref("");

function asString(v: unknown): string {
  if (typeof v === "string") return v;
  return JSON.stringify(v);
}

function coerce(s: string): unknown {
  if (s === "true") return true;
  if (s === "false") return false;
  if (s.trim() !== "" && !Number.isNaN(Number(s))) return Number(s);
  return s;
}

const { data: config, error: loadError } = await useQuery<Record<string, unknown>>(
  queryKeys.config,
  async () => unwrap(await api.GET("/api/v1/config")) as Record<string, unknown>,
  { default: () => ({}) },
);
// the serving settings have their own controls above the table
const SERVING_KEYS = ["tool_approval_policy", "suspend_unhealthy_servers"];
const keys = computed(() =>
  Object.keys(config.value)
    .filter((key) => !SERVING_KEYS.includes(key))
    .sort(),
);
const approvalPolicy = computed(
  () => (config.value.tool_approval_policy as ToolApprovalPolicy | undefined) ?? "flag",
);
const suspendUnhealthy = computed(() => config.value.suspend_unhealthy_servers === true);

/** Store one serving setting at once; clients are told to list again by the gateway. */
async function saveServing(key: string, value: unknown) {
  errorMsg.value = "";
  const { error } = await api.PUT("/api/v1/config/{key}", {
    params: { path: { key } },
    body: { value },
  });
  if (error) {
    errorMsg.value = apiErrorMessage(error);
    return;
  }
  // every server's inherited policy and every tool's serving state may differ now
  await invalidate(queryKeys.config);
  await invalidate(queryKeys.upstreams);
  await invalidate(queryKeys.bundles);
}
// a refetch (after saving another key, say) keeps a value the admin is editing
const values = useEditableRows(
  computed(() => keys.value.map((key) => ({ key, value: config.value[key] }))),
  (entry) => entry.key,
  (entry) => ({ value: asString(entry.value) }),
);

async function saveKey(key: string) {
  errorMsg.value = "";
  const { error } = await api.PUT("/api/v1/config/{key}", {
    params: { path: { key } },
    body: { value: coerce(values.value[key]?.value ?? "") },
  });
  if (error) {
    errorMsg.value = apiErrorMessage(error);
    return;
  }
  await invalidate(queryKeys.config);
}

async function resetKey(key: string) {
  errorMsg.value = "";
  // a reset discards the draft too, so the field follows the gateway back to the default
  values.value[key] = { value: asString(config.value[key]) };
  const { error } = await api.DELETE("/api/v1/config/{key}", {
    params: { path: { key } },
  });
  if (error) {
    errorMsg.value = apiErrorMessage(error);
    return;
  }
  await invalidate(queryKeys.config);
}
</script>

<template>
  <div class="space-y-6">
    <h1 class="text-lg font-semibold">Settings</h1>

    <p v-if="errorMsg || loadError" class="text-red-600 text-sm" data-testid="error">
      {{ errorMsg || loadError?.message }}
    </p>

    <section class="wf-card space-y-4 max-w-2xl" data-testid="card-serving">
      <h2 class="text-sm font-semibold">Serving tools</h2>
      <div>
        <label class="wf-label" for="setting-approval-policy">Tool changes</label>
        <select
          id="setting-approval-policy"
          :value="approvalPolicy"
          class="wf-input"
          data-testid="setting-approval-policy"
          @change="
            saveServing('tool_approval_policy', ($event.target as HTMLSelectElement).value)
          "
        >
          <option v-for="(label, mode) in APPROVAL_POLICY_LABEL" :key="mode" :value="mode">
            {{ label }}
          </option>
        </select>
        <ul class="wf-help list-disc pl-5">
          <li v-for="(help, mode) in APPROVAL_POLICY_HELP" :key="mode">
            <span class="font-medium">{{ APPROVAL_POLICY_LABEL[mode] }}</span>: {{ help }}.
          </li>
        </ul>
        <p class="wf-help">
          The default for every upstream server; a server can choose its own on its page.
        </p>
      </div>
      <div>
        <label class="text-sm inline-flex items-center gap-2">
          <input
            type="checkbox"
            :checked="suspendUnhealthy"
            data-testid="setting-suspend-unhealthy"
            @change="
              saveServing(
                'suspend_unhealthy_servers',
                ($event.target as HTMLInputElement).checked,
              )
            "
          />
          Suspend failing servers
        </label>
        <p class="wf-help">
          A server whose health is error is not served (its tools, prompts and resources) until a
          probe reaches it again; the periodic refresh or a manual one brings it back.
        </p>
      </div>
    </section>

    <div class="overflow-x-auto">
      <table class="wf-table wf-table-controls" data-testid="config-table">
        <thead>
          <tr>
            <th>Key</th>
            <th>Value</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="key in keys" :key="key" :data-testid="`config-row-${key}`">
            <td><code>{{ key }}</code></td>
            <td>
              <input
                v-if="values[key]"
                v-model="values[key]!.value"
                class="wf-input"
                :data-testid="`config-${key}`"
              />
            </td>
            <td class="space-x-2 whitespace-nowrap">
              <UButton
                size="xs"
                variant="outline"
                :data-testid="`config-save-${key}`"
                @click="saveKey(key)"
              >
                Save
              </UButton>
              <UButton
                size="xs"
                color="neutral"
                variant="outline"
                :data-testid="`config-reset-${key}`"
                @click="resetKey(key)"
              >
                Reset
              </UButton>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <ConfigTransfer />
  </div>
</template>
