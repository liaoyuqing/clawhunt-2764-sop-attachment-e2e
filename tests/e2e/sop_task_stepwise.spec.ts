/**
 * Playwright (TypeScript) mirror of the pytest acceptance suite for order #2764.
 *
 * It drives the same running stub over HTTP+DOM and proves the four criteria in the
 * browser layer, including the two UI-level facts the brief asks for by name: the
 * step-3 complete button is disabled (and aria-disabled=true) until a photo is
 * attached, and the timeline shows the executed steps. Every case seeds its own
 * fictional tenant, so nothing is shared between tests.
 */
import { test, expect, request } from "@playwright/test";
import * as fs from "fs";
import * as os from "os";
import * as path from "path";
import {
  GIFT_JPEG_PATH,
  GIFT_JPEG_SHA256,
  GIFT_JPEG_SIZE,
  attachGiftPhoto,
  sha256Bytes,
} from "./helpers/upload";

const STEP_COUNT = 7;

async function seedTenant() {
  const ctx = await request.newContext();
  const resp = await ctx.post("/api/dev/seed");
  const body = await resp.json();
  await ctx.dispose();
  return body as {
    org_id: string;
    site_id: string;
    instance_id: string;
    mem_a: { id: string; name: string; token: string };
    mem_b: { id: string; name: string; token: string };
  };
}

test.describe("SOP stepwise execution + attachment gate", () => {
  test("ac1_ui_disabled_without_attachment", async ({ page }) => {
    const seed = await seedTenant();
    await page.goto(`/sop/tasks/${seed.instance_id}?token=${seed.mem_a.token}`);
    await expect(page.getByTestId("instance-id")).toHaveText(seed.instance_id);

    const btn = page.getByTestId("complete-btn-3");
    await expect(btn).toBeDisabled();
    expect(await btn.getAttribute("aria-disabled")).toBe("true");
    await expect(page.getByTestId("upload-list-3").locator("li")).toHaveCount(0);
    await page.screenshot({ path: "evidence/step3-blocked.png", fullPage: true });

    await attachGiftPhoto(page, 3);
    await expect(page.getByTestId("upload-list-3").locator("li")).toHaveCount(1);
    await expect(btn).toBeEnabled();
  });

  test("ac1_api_422_without_attachment", async ({ request }) => {
    const seed = await seedTenant();
    const resp = await request.post(
      `/api/sop/instances/${seed.instance_id}/steps/3/complete`,
      { headers: { Authorization: `Bearer ${seed.mem_a.token}` }, data: {} },
    );
    expect(resp.status()).toBe(422);
    const body = await resp.json();
    expect(body.code).toBe("STEP_ATTACHMENT_REQUIRED");
    expect(JSON.stringify(body)).toContain("必填附件");
  });

  test("ac2_attachment_sha256_roundtrip", async ({ request }) => {
    const seed = await seedTenant();
    const auth = { Authorization: `Bearer ${seed.mem_a.token}` };
    const up = await request.post(
      `/api/sop/instances/${seed.instance_id}/steps/3/attachments`,
      { headers: auth, multipart: { file: { name: "gift-package-200k.jpg", mimeType: "image/jpeg", buffer: fs.readFileSync(GIFT_JPEG_PATH) } } },
    );
    expect(up.status()).toBe(201);

    const list = await request.get(
      `/api/sop/instances/${seed.instance_id}/steps/3/attachments`,
      { headers: auth },
    );
    const attachments = (await list.json()).attachments;
    expect(attachments).toHaveLength(1);
    const download = await request.get(`/api/files/${attachments[0].id}/download`, { headers: auth });
    const buffer = await download.body();
    const downloadHash = sha256Bytes(buffer);
    expect(downloadHash).toBe(GIFT_JPEG_SHA256);
    expect(buffer.length - GIFT_JPEG_SIZE).toBe(0);
  });

  test("ac3_non_assignee_forbidden", async ({ request }) => {
    const seed = await seedTenant();
    const forbidden = await request.post(
      `/api/sop/instances/${seed.instance_id}/steps/1/complete`,
      { headers: { Authorization: `Bearer ${seed.mem_b.token}` }, data: {} },
    );
    expect(forbidden.status()).toBe(403);
    expect((await forbidden.json()).code).toBe("FORBIDDEN_NOT_ASSIGNEE");

    const ok = await request.post(
      `/api/sop/instances/${seed.instance_id}/steps/1/complete`,
      { headers: { Authorization: `Bearer ${seed.mem_a.token}` }, data: {} },
    );
    expect(ok.status()).toBe(200);
  });

  test("ac4_instance_completed_with_audit", async ({ request, page }) => {
    const seed = await seedTenant();
    const auth = { Authorization: `Bearer ${seed.mem_a.token}` };
    await request.post(`/api/sop/instances/${seed.instance_id}/steps/3/attachments`, {
      headers: auth,
      multipart: { file: { name: "gift-package-200k.jpg", mimeType: "image/jpeg", buffer: fs.readFileSync(GIFT_JPEG_PATH) } },
    });
    for (let seq = 1; seq <= STEP_COUNT; seq++) {
      const data = seq === 5 ? { text_record: "首次回访：客户满意，约定两周后再次回访。" } : {};
      const r = await request.post(`/api/sop/instances/${seed.instance_id}/steps/${seq}/complete`, { headers: auth, data });
      expect(r.status()).toBe(200);
    }
    const final = await (await request.get(`/api/sop/instances/${seed.instance_id}`, { headers: auth })).json();
    expect(final.status).toBe("completed");
    expect(final.steps).toHaveLength(STEP_COUNT);
    for (const step of final.steps) {
      expect(step.completed_by).toBeTruthy();
      expect(step.completed_at).toBeTruthy();
      expect(Number.isNaN(Date.parse(step.completed_at))).toBe(false);
    }

    const timeline = await (await request.get(`/api/timeline?instance_id=${seed.instance_id}`, { headers: auth })).json();
    const events = timeline.events.filter((e: { event_type: string }) => e.event_type === "sop_step_completed");
    expect(events).toHaveLength(STEP_COUNT);

    await page.goto(`/sop/tasks/${seed.instance_id}?token=${seed.mem_a.token}`);
    await expect(page.getByTestId("instance-status")).toHaveText("completed");
    await page.screenshot({ path: "evidence/timeline-completed.png", fullPage: true });
  });
});
