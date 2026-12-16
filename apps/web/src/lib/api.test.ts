import assert from "node:assert/strict";
import test from "node:test";
import { aegisApi } from "./api.ts";

test("aegisApi listIncidents builds query parameters and parses JSON", async () => {
  let capturedUrl = "";
  const originalFetch = globalThis.fetch;
  globalThis.fetch = (async (input: URL | RequestInfo) => {
    capturedUrl = String(input);
    return new Response(JSON.stringify({ items: [], total: 0 }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  }) as typeof fetch;

  try {
    const res = await aegisApi.listIncidents({
      status: "awaiting_diagnosis_approval",
      severity: "sev1",
      search: "checkout",
    });
    assert.equal(res.total, 0);
    assert.ok(capturedUrl.includes("/api/v1/incidents?"));
    assert.ok(capturedUrl.includes("status=awaiting_diagnosis_approval"));
    assert.ok(capturedUrl.includes("severity=sev1"));
    assert.ok(capturedUrl.includes("search=checkout"));
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("aegisApi surfaces backend error detail cleanly on non-2xx responses", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = (async () => {
    return new Response(
      JSON.stringify({ detail: "Stale approval: action payload hash does not match current checkpoint." }),
      { status: 409, headers: { "Content-Type": "application/json" } },
    );
  }) as typeof fetch;

  try {
    await assert.rejects(
      () =>
        aegisApi.decideRemediation("inc-1", {
          decision: "approved",
          actor_id: "sre-alice",
          reason: "test",
          expected_action_hash: "badhash",
        }),
      /Stale approval: action payload hash does not match/,
    );
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("aegisApi falls back to resilientStore smoothly on network failure", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = (async () => {
    throw new TypeError("fetch failed");
  }) as typeof fetch;

  try {
    const scenarios = await aegisApi.getScenarios();
    assert.equal(scenarios.length, 8);
    const analytics = await aegisApi.getAnalyticsOverview();
    assert.ok(analytics.total_incidents >= 2);
  } finally {
    globalThis.fetch = originalFetch;
  }
});
