import { expect, test } from "@playwright/test";
import { writeFile } from "node:fs/promises";
import { join } from "node:path";

test("one frozen Adaptive request through real web/API/SSE", async ({ page }) => {
  const output = process.env.V5_SMOKE_OUTPUT!;
  const question = process.env.V5_SMOKE_QUESTION!;
  const errors: string[] = [];
  let postCount = 0;
  page.on("pageerror", (error) => errors.push(error.name));
  page.on("request", (request) => {
    if (request.method() === "POST" && request.url().endsWith("/api/v1/answer-streams")) {
      postCount += 1;
    }
  });
  await page.goto("/");
  await page.getByLabel("CÂU HỎI CỦA BẠN").fill(question);
  const pending = page.waitForResponse((response) => response.url().endsWith("/api/v1/answer-streams"), {
    timeout: 7_800_000,
  });
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
  const response = await pending;
  const stream = await response.text();
  const events = stream.split(/\r?\n\r?\n/).filter(Boolean);
  const final = events.find((event) => /^event: done$/m.test(event.replaceAll("\r", "")));
  const data = final?.split(/\r?\n/).find((line) => line.startsWith("data:"));
  const result = data ? JSON.parse(data.slice(5)) : null;
  let canonicalSource = null;
  if (result?.type === "ANSWER") {
    await expect(page.locator(".citation-card").first()).toBeVisible();
    const sourceResponse = page.waitForResponse((item) => item.url().includes("/api/v1/sources/"));
    await page.locator(".citation-card").first().click();
    const source = await sourceResponse;
    canonicalSource = await source.json();
    await expect(page.locator(".source-detail blockquote")).toBeVisible();
    expect(source.status()).toBe(200);
    expect(canonicalSource.canonicalPageStart).toBeGreaterThan(0);
  }
  await page.screenshot({ path: join(output, "browser.png"), fullPage: true });
  await writeFile(join(output, "browser-receipt.json"), JSON.stringify({
    realBrowser: true, postCount, httpStatus: response.status(), done: Boolean(result),
    sse: stream, canonicalSource, pageErrors: errors,
  }, null, 2), { flag: "wx" });
  expect(postCount).toBe(1);
  expect(result).not.toBeNull();
  expect(errors).toEqual([]);
  // A parsed ABSTENTION is diagnostic, never forced to ANSWER by this test.
});
