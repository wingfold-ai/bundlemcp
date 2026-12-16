<script setup lang="ts">
import type { components } from "~~/types/api";

type UserRead = components["schemas"]["UserRead"];

const props = defineProps<{ user: UserRead }>();

const api = useApi();
const open = ref(false);
// deleting and deactivating change the list and the issuer counts alike
const { busy, error, run } = useCardAction({
  invalidates: [queryKeys.users, queryKeys.userIssuers],
});

const name = computed(() => props.user.email ?? props.user.display_name ?? props.user.subject);
const path = computed(() => ({ params: { path: { user_id: props.user.id } } }));

async function remove() {
  if (await run(() => api.DELETE("/api/v1/users/{user_id}", path.value))) open.value = false;
}

async function deactivateInstead() {
  if (await run(() => api.POST("/api/v1/users/{user_id}:deactivate", path.value))) {
    open.value = false;
  }
}
</script>

<template>
  <UModal v-model:open="open" :title="`Delete ${name}?`" @update:open="error = ''">
    <UButton
      size="xs"
      color="error"
      variant="ghost"
      :data-testid="`delete-user-${user.email}`"
    >
      Delete
    </UButton>
    <template #body>
      <div class="space-y-3 text-sm" data-testid="delete-user-dialog">
        <p>
          Deleting removes <span class="font-medium">{{ name }}</span> from the gateway: their
          consents, connected accounts and user record. Their audit history stays, without their
          name.
        </p>
        <p>
          Deleting does <span class="font-medium">not</span> keep them out. If they can still sign
          in at the identity provider, they come back as a new user, with nothing of this one.
          To keep someone out, deactivate them instead.
        </p>
        <p v-if="error" class="text-red-600" data-testid="delete-user-error">{{ error }}</p>
      </div>
    </template>
    <template #footer>
      <div class="flex w-full justify-end gap-2">
        <UButton variant="ghost" data-testid="cancel-delete-user" @click="open = false">
          Cancel
        </UButton>
        <UButton
          v-if="user.is_active"
          variant="outline"
          :loading="busy"
          data-testid="deactivate-instead"
          @click="deactivateInstead"
        >
          Deactivate instead
        </UButton>
        <UButton color="error" :loading="busy" data-testid="confirm-delete-user" @click="remove">
          Delete
        </UButton>
      </div>
    </template>
  </UModal>
</template>
