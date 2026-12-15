/** Why a tool is not served, and the approval policy, as the admin app shows them. */
import type { components } from "~~/types/api";

type ToolServing = components["schemas"]["ToolServing"];
export type ToolApprovalPolicy = components["schemas"]["ToolApprovalPolicy"];

export type ServingBadge = {
  label: string;
  icon: string;
  color: "warning" | "error" | "neutral";
  title: string;
};

// awaiting approval is shown by the change badge itself, which opens the review
const SERVING_BADGE: Partial<Record<ToolServing, ServingBadge>> = {
  stale: {
    label: "stale",
    icon: "i-lucide-ghost",
    color: "warning",
    title:
      "The upstream no longer lists this tool, so no endpoint serves it; its curation is kept in case it returns",
  },
  deactivated: {
    label: "deactivated",
    icon: "i-lucide-power-off",
    color: "neutral",
    title: "An admin deactivated this tool, so no endpoint serves it until it is activated again",
  },
  server_suspended: {
    label: "server suspended",
    icon: "i-lucide-circle-pause",
    color: "error",
    title:
      "Its server is in error and failing servers are suspended; it is served again after the next successful probe",
  },
};

/** The badge for a tool that is not served, or null when it is served or awaits approval. */
export function servingBadge(serving: ToolServing): ServingBadge | null {
  return SERVING_BADGE[serving] ?? null;
}

export const APPROVAL_POLICY_LABEL: Record<ToolApprovalPolicy, string> = {
  flag: "Flag",
  require_approval: "Require approval",
};

export const APPROVAL_POLICY_HELP: Record<ToolApprovalPolicy, string> = {
  flag: "A changed or new tool is served at once and marked changed for review",
  require_approval: "A changed or new tool is not served until an admin approves it",
};
