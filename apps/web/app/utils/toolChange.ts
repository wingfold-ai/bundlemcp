/** The kinds of change discovery records on a tool, as the admin app names them. */
import type { components } from "~~/types/api";

type ToolChangeKind = components["schemas"]["ToolChangeKind"];

export const TOOL_CHANGE_LABEL: Record<ToolChangeKind, string> = {
  text: "text",
  schema_additive: "schema added to",
  schema_breaking: "schema breaking",
  removed: "removed",
  reappeared: "reappeared",
  added: "new tool",
};

/** The kinds of change as one line, in the order they were recorded. */
export function toolChangeSummary(kinds: ToolChangeKind[]): string {
  return kinds.map((k) => TOOL_CHANGE_LABEL[k]).join(", ");
}
