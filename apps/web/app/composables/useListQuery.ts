import type { LocationQuery } from "vue-router";
import type { ListState } from "~/utils/listQuery";
import { withChange } from "~/utils/listQuery";

/**
 * A list view's search, filters, order and page, kept in the page's URL.
 *
 * A reload or a shared link opens the same view. Changes replace the URL rather
 * than push it, so typing a search does not stack history entries, and any change
 * other than the page returns to the first page.
 */
export function useListQuery<S extends ListState>(codec: {
  read: (query: LocationQuery) => S;
  write: (state: S) => Record<string, string>;
}) {
  const route = useRoute();
  const router = useRouter();
  const state = computed(() => codec.read(route.query));

  async function update(change: Partial<S>): Promise<void> {
    const next = codec.write(withChange(state.value, change));
    const current = codec.write(state.value);
    if (JSON.stringify(next) === JSON.stringify(current)) return;
    await router.replace({ query: next });
  }

  return { state, update };
}
