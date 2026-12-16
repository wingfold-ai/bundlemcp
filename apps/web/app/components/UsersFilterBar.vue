<script setup lang="ts">
import type { components } from "~~/types/api";
import type { UserListState } from "~/utils/userListQuery";

type UserIssuerRead = components["schemas"]["UserIssuerRead"];

/**
 * The *Users* page's search box, filters and order. It only reports changes; the
 * page keeps them in the URL and asks the API. The search text is the page's, so it
 * can wait for typing to pause before searching.
 */
defineProps<{ state: UserListState; issuers: UserIssuerRead[]; filtered: boolean }>();
const search = defineModel<string>("search", { required: true });
const emit = defineEmits<{ change: [change: Partial<UserListState>]; clear: [] }>();

function picked(event: Event): string {
  return (event.target as HTMLInputElement | HTMLSelectElement).value;
}
</script>

<template>
  <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 items-end" data-testid="users-filters">
    <div class="sm:col-span-2">
      <label class="wf-label" for="users-search">Search</label>
      <input
        id="users-search"
        v-model="search"
        type="search"
        class="wf-input"
        placeholder="Email, name, user id or subject"
        data-testid="users-search"
      />
    </div>
    <div>
      <label class="wf-label" for="users-issuer">Login source</label>
      <select
        id="users-issuer"
        class="wf-input"
        :value="state.issuer"
        data-testid="users-filter-issuer"
        @change="emit('change', { issuer: picked($event) })"
      >
        <option value="">All</option>
        <option v-for="i in issuers" :key="i.issuer" :value="i.issuer" :title="i.issuer">
          {{ issuerLabel(i.issuer) }} ({{ i.users }})
        </option>
      </select>
    </div>
    <div>
      <label class="wf-label" for="users-sort">Order</label>
      <select
        id="users-sort"
        class="wf-input"
        :value="state.sort"
        data-testid="users-sort"
        @change="emit('change', { sort: picked($event) as UserListState['sort'] })"
      >
        <option value="created">Oldest first</option>
        <option value="-created">Newest first</option>
      </select>
    </div>
    <div>
      <label class="wf-label" for="users-role">Role</label>
      <select
        id="users-role"
        class="wf-input"
        :value="state.role"
        data-testid="users-filter-role"
        @change="emit('change', { role: picked($event) as UserListState['role'] })"
      >
        <option value="">All</option>
        <option value="admin">Admins</option>
        <option value="user">Users</option>
      </select>
    </div>
    <div>
      <label class="wf-label" for="users-status">Status</label>
      <select
        id="users-status"
        class="wf-input"
        :value="state.status"
        data-testid="users-filter-status"
        @change="emit('change', { status: picked($event) as UserListState['status'] })"
      >
        <option value="">All</option>
        <option value="active">Active</option>
        <option value="inactive">Inactive</option>
      </select>
    </div>
    <div>
      <label class="wf-label" for="users-connected">Connected a client</label>
      <select
        id="users-connected"
        class="wf-input"
        :value="state.connected"
        data-testid="users-filter-connected"
        @change="emit('change', { connected: picked($event) as UserListState['connected'] })"
      >
        <option value="">All</option>
        <option value="yes">Yes, holds a consent</option>
        <option value="no">No consent</option>
      </select>
    </div>
    <div>
      <label class="wf-label" for="users-from">Signed up from</label>
      <input
        id="users-from"
        type="date"
        class="wf-input"
        :value="state.from"
        data-testid="users-filter-from"
        @change="emit('change', { from: picked($event) })"
      />
    </div>
    <div>
      <label class="wf-label" for="users-to">Signed up until</label>
      <input
        id="users-to"
        type="date"
        class="wf-input"
        :value="state.to"
        data-testid="users-filter-to"
        @change="emit('change', { to: picked($event) })"
      />
    </div>
    <div class="sm:col-span-1 lg:col-span-3 flex justify-end">
      <UButton
        variant="outline"
        :disabled="!filtered"
        data-testid="users-clear-filters"
        @click="emit('clear')"
      >
        Clear filters
      </UButton>
    </div>
  </div>
</template>
