import { describe, expect, it } from "vitest";
import { APPROVAL_POLICY_LABEL, servingBadge } from "~/utils/toolServing";

describe("UI-16 servingBadge", () => {
  it("names why a tool is not served", () => {
    expect(servingBadge("stale")?.label).toBe("stale");
    expect(servingBadge("deactivated")?.label).toBe("deactivated");
    expect(servingBadge("server_suspended")?.label).toBe("server suspended");
  });

  it("shows nothing for a served tool or one awaiting approval", () => {
    expect(servingBadge("served")).toBeNull();
    // the change badge shows that one and opens the review
    expect(servingBadge("awaiting_approval")).toBeNull();
  });
});

describe("UI-16 APPROVAL_POLICY_LABEL", () => {
  it("labels both modes", () => {
    expect(APPROVAL_POLICY_LABEL).toEqual({ flag: "Flag", require_approval: "Require approval" });
  });
});
