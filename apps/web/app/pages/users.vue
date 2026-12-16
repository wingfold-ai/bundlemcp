<script setup lang="ts">
import type { components } from "~~/types/api";
import {
  ALL_USERS,
  isFiltered,
  issuerLabel,
  readUserListState,
  userListApiQuery,
  userListUrlQuery,
} from "~/utils/userListQuery";

type UserRead = components["schemas"]["UserRead"];
type UserIssuerRead = components["schemas"]["UserIssuerRead"];
type ConsentRead = components["schemas"]["ConsentRead"];
type UserPage = { items: UserRead[]; total: number };

const api = useApi();
const { me } = useMe();

// search, filters, order and page live in the URL, so a reload or a link shows the same view
const { state, update } = useListQuery({ read: readUserListState, write: userListUrlQuery });

const { data: list, error: loadError } = await useQuery<UserPage>(
  () => queryKeys.userList(userListUrlQuery(state.value)),
  async () => {
    const page = unwrap(
      await api.GET("/api/v1/users", { params: { query: userListApiQuery(state.value) } }),
    );
    return { items: page.items, total: page.total };
  },
  { default: () => ({ items: [], total: 0 }) },
);
const users = computed(() => list.value.items);
const total = computed(() => list.value.total);

const { data: issuers } = await useQuery<UserIssuerRead[]>(
  queryKeys.userIssuers,
  async () => unwrap(await api.GET("/api/v1/users:issuers")),
  { default: () => [] },
);

// a page beyond the last, from an old link or after users went away, shows the last page
watch(
  [() => state.value.page, total],
  ([page, count]) => {
    const shown = clampPage(page, count);
    if (count > 0 && shown !== page) void update({ page: shown });
  },
  { immediate: true },
);

// the search waits for typing to pause; the box follows the URL when it changes otherwise
const SEARCH_DELAY_MS = 300;
const search = ref(state.value.q);
let searchTimer: ReturnType<typeof setTimeout> | undefined;
watch(search, (text) => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => void update({ q: text.trim() }), SEARCH_DELAY_MS);
});
watch(
  () => state.value.q,
  (q) => {
    if (q !== search.value.trim()) search.value = q;
  },
);
onBeforeUnmount(() => clearTimeout(searchTimer));

async function clearFilters() {
  clearTimeout(searchTimer);
  search.value = "";
  await update({ ...ALL_USERS, sort: state.value.sort });
}

const errorMsg = ref("");
const expanded = ref<Set<string>>(new Set());
// the consents of every expanded row, read together under one key
const expandedIds = computed(() => [...expanded.value]);
const { data: consentsByUser, error: consentsError } = await useQuery<Record<string, ConsentRead[]>>(
  () => queryKeys.expandedConsents(expandedIds.value),
  async () => {
    const entries = await Promise.all(
      expandedIds.value.map(async (userId) => {
        const consents = unwrap(
          await api.GET("/api/v1/users/{user_id}/consents", {
            params: { path: { user_id: userId } },
          }),
        );
        return [userId, consents] as const;
      }),
    );
    return Object.fromEntries(entries);
  },
  { default: () => ({}) },
);

function toggleConsents(userId: string) {
  errorMsg.value = "";
  const next = new Set(expanded.value);
  if (next.has(userId)) next.delete(userId);
  else next.add(userId);
  expanded.value = next;
}

async function deactivateUser(userId: string) {
  errorMsg.value = "";
  const { error } = await api.POST("/api/v1/users/{user_id}:deactivate", {
    params: { path: { user_id: userId } },
  });
  if (error) {
    errorMsg.value = apiErrorMessage(error);
    return;
  }
  // deactivation also revokes the user's consents
  await invalidate(queryKeys.users);
}

// Signing in again does not reactivate a user; this does. Nothing revoked at
// deactivation comes back: the user consents and connects upstream accounts afresh.
async function reactivateUser(userId: string) {
  errorMsg.value = "";
  const { error } = await api.POST("/api/v1/users/{user_id}:activate", {
    params: { path: { user_id: userId } },
  });
  if (error) {
    errorMsg.value = apiErrorMessage(error);
    return;
  }
  await invalidate(queryKeys.users);
}

async function revokeConsent(userId: string, consentId: string) {
  errorMsg.value = "";
  const { error } = await api.DELETE("/api/v1/users/{user_id}/consents/{consent_id}", {
    params: { path: { user_id: userId, consent_id: consentId } },
  });
  if (error) {
    errorMsg.value = apiErrorMessage(error);
    return;
  }
  await invalidate(queryKeys.users);
}
</script>

<template>
  <div class="space-y-6">
    <h1 class="text-lg font-semibold">Users</h1>

    <UsersFilterBar
      v-model:search="search"
      :state="state"
      :issuers="issuers"
      :filtered="isFiltered(state)"
      @change="update"
      @clear="clearFilters"
    />

    <p
      v-if="errorMsg || loadError || consentsError"
      class="text-red-600 text-sm"
      data-testid="error"
    >
      {{ errorMsg || loadError?.message || consentsError?.message }}
    </p>

    <ListPager :page="state.page" :total="total" @update:page="update({ page: $event })" />

    <div class="overflow-x-auto">
      <table class="wf-table" data-testid="users-table">
        <thead>
          <tr>
            <th>Email</th>
            <th>Display name</th>
            <th>Login source</th>
            <th>Signed up</th>
            <th>Admin</th>
            <th>Active</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          <template v-for="u in users" :key="u.id">
            <tr :data-testid="`user-${u.email}`" :data-user-id="u.id">
              <td>{{ u.email }}</td>
              <td>{{ u.display_name }}</td>
              <td :title="`${u.issuer} · ${u.subject}`" data-testid="user-issuer">
                {{ issuerLabel(u.issuer) }}
              </td>
              <td><TimestampText :value="u.created_at" /></td>
              <td>
                <UBadge :color="u.is_admin ? 'primary' : 'neutral'" variant="subtle">
                  {{ u.is_admin ? "admin" : "user" }}
                </UBadge>
              </td>
              <td>
                <UBadge :color="u.is_active ? 'success' : 'neutral'" variant="subtle">
                  {{ u.is_active ? "active" : "inactive" }}
                </UBadge>
              </td>
              <td class="space-x-2">
                <UButton
                  size="xs"
                  variant="outline"
                  :data-testid="`consents-${u.email}`"
                  @click="toggleConsents(u.id)"
                >
                  {{ expanded.has(u.id) ? "Hide consents" : "Consents" }}
                </UButton>
                <UButton
                  v-if="u.is_active"
                  size="xs"
                  color="error"
                  variant="outline"
                  :data-testid="`deactivate-user-${u.email}`"
                  @click="deactivateUser(u.id)"
                >
                  Deactivate
                </UButton>
                <UButton
                  v-else
                  size="xs"
                  variant="outline"
                  :data-testid="`reactivate-user-${u.email}`"
                  @click="reactivateUser(u.id)"
                >
                  Reactivate
                </UButton>
                <!-- an admin cannot delete the user of their own session -->
                <UserDeleteDialog v-if="u.id !== me?.user_id" :user="u" />
              </td>
            </tr>
            <tr v-if="expanded.has(u.id)">
              <td colspan="7">
                <p
                  v-if="(consentsByUser[u.id] ?? []).length === 0"
                  class="text-sm text-muted"
                >
                  No consents.
                </p>
                <table v-else class="wf-table">
                  <thead>
                    <tr>
                      <th>Client</th>
                      <th>Endpoint</th>
                      <th>Granted at</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="c in consentsByUser[u.id]" :key="c.id">
                      <td>{{ c.client_id }}</td>
                      <td>{{ c.endpoint_id }}</td>
                      <td><TimestampText :value="c.granted_at" /></td>
                      <td>
                        <UButton
                          size="xs"
                          color="error"
                          variant="outline"
                          :data-testid="`revoke-consent-${c.id}`"
                          @click="revokeConsent(u.id, c.id)"
                        >
                          Revoke
                        </UButton>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </td>
            </tr>
          </template>
          <tr v-if="users.length === 0">
            <td colspan="7" class="text-sm text-muted" data-testid="users-empty">
              {{ isFiltered(state) ? "No user matches." : "No users yet." }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
