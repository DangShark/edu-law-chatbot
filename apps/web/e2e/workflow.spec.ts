import { expect, Page, test } from "@playwright/test";

const citation = {
  evidenceId: "E1", nodeId: "node-1", documentId: "vnu_qd_3626_2022",
  documentNumber: "3626/2022", hierarchyPath: ["Điều 5"], canonicalPage: 5,
};
const trace = {
  routeDecision: {
    route: "HYBRID_RAG", confidence: 0.94, reason: "DIRECT_PROVISION", retrievalStrategy: "HYBRID_ONLY",
  },
  evidenceCount: 1, firstVerification: "PASS", finalVerification: "PASS", repairAttempted: false,
};
const grounded = {
  type: "ANSWER", requestId: "fake-1", answerMode: "GROUNDED", route: "HYBRID_RAG",
  answer: "Điều kiện X theo quy chế.", citations: [citation], trace,
};

function sse(response: unknown): string {
  return `event: status\ndata: {"status":"PROCESSING"}\n\nevent: done\ndata: ${JSON.stringify(response)}\n\n`;
}

async function fakeAnswer(page: Page, response: unknown) {
  await page.route("**/api/v1/answer-streams", async (route) => {
    await route.fulfill({ status: 200, contentType: "text/event-stream", body: sse(response) });
  });
}

async function submit(page: Page, documentId?: string) {
  await page.goto("/");
  if (documentId) {
    await page.getByLabel("Quy chế (nếu biết)").selectOption(documentId);
  }
  await page.getByLabel("CÂU HỎI CỦA BẠN").fill("Điều kiện X là gì?");
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
}

test("token total is distinct from the largest per-call context", async ({ page }) => {
  await fakeAnswer(page, { ...grounded, trace: {
    ...trace, providerTotalTokens: 110000, providerMaxPromptTokens: 22000,
    providerMaxTotalTokens: 22500, providerCalls: [
      { stage: "generation", elapsedMs: 100, promptTokens: 22000, completionTokens: 500, totalTokens: 22500 },
    ],
  } });
  await submit(page);
  await expect(page.getByText("Tổng token (mọi lượt)", { exact: true })).toBeVisible();
  await expect(page.getByText("110000", { exact: true })).toBeVisible();
  await expect(page.getByText("Prompt lớn nhất/lượt", { exact: true })).toBeVisible();
  await expect(page.getByText("22000", { exact: true })).toBeVisible();
});

test("01 Standard answer and citation source", async ({ page }) => {
  await fakeAnswer(page, grounded);
  await page.route("**/api/v1/sources/vnu_qd_3626_2022/nodes/node-1", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({
      ...citation, documentTitle: "Quy chế 2022", excerpt: "Nội dung Điều 5 trong nguồn.",
      canonicalPageStart: 5, canonicalPageEnd: 5, coveredNodeIds: [],
    }) });
  });
  await submit(page);
  await expect(page.getByText("Điều kiện X theo quy chế.")).toBeVisible();
  await page.getByRole("button", { name: /\[E1\].*3626\/2022/ }).click();
  await expect(page.getByText("Nội dung Điều 5 trong nguồn.")).toBeVisible();
  await expect(page.getByText("PDF canonical · trang 5")).toBeVisible();
  await page.screenshot({ path: "test-results/standard-demo.png", fullPage: true });
});

test("02 Hierarchical answer shows route", async ({ page }) => {
  await fakeAnswer(page, { ...grounded, route: "HIERARCHICAL_RAG", trace: { ...trace, routeDecision: { route: "HIERARCHICAL_RAG", confidence: 0.8, reason: "MULTI_PROVISION", retrievalStrategy: "BOTH" } } });
  await submit(page);
  await expect(page.getByText("ĐÃ KIỂM TRA NGUỒN · HIERARCHICAL")).toBeVisible();
  await expect(page.getByText("MULTI_PROVISION")).toBeVisible();
  await expect(page.getByText("BOTH", { exact: true })).toBeVisible();
});

test("03 Outside-domain question is declined and has no citation", async ({ page }) => {
  await fakeAnswer(page, { type: "GENERAL_ANSWER", requestId: "fake-3", answerMode: "GENERAL_KNOWLEDGE", route: "GENERAL_LLM", answer: "Xin lỗi, câu hỏi này nằm ngoài phạm vi hỗ trợ của chatbot.", notice: "Không sử dụng cơ sở tri thức quy chế ĐHQGHN.", citations: [], trace: {} });
  await submit(page);
  await expect(page.getByText("NGOÀI PHẠM VI HỖ TRỢ", { exact: true })).toBeVisible();
  await expect(page.getByText("Xin lỗi, câu hỏi này nằm ngoài phạm vi hỗ trợ của chatbot.")).toBeVisible();
  await expect(page.getByText("Không sử dụng cơ sở tri thức quy chế ĐHQGHN.")).toBeVisible();
  await expect(page.locator(".citation-card")).toHaveCount(0);
});

test("04 Clarification asks for missing context", async ({ page }) => {
  await fakeAnswer(page, { type: "CLARIFICATION", requestId: "fake-4", question: "Bạn thuộc khóa tuyển sinh nào?", missingSlots: ["COHORT"], trace: { clarificationRequired: true } });
  await submit(page);
  await expect(page.getByText("Bạn thuộc khóa tuyển sinh nào?")).toBeVisible();
});

test("04b Missing GPA is displayed without inventing a legacy context slot", async ({ page }) => {
  await fakeAnswer(page, { type: "CLARIFICATION", requestId: "facts", question: "Cần bổ sung: GPA của bạn là bao nhiêu?", missingSlots: [], missingFacts: [{ name: "GPA", question: "GPA của bạn là bao nhiêu?" }], trace: { clarificationRequired: true } });
  await submit(page);
  await expect(page.getByRole("heading", { name: "Cần bổ sung: GPA của bạn là bao nhiêu?" })).toBeVisible();
  await expect(page.getByText("Dữ kiện cần bổ sung: GPA", { exact: true })).toBeVisible();
  await expect(page.locator(".citation-card")).toHaveCount(0);
});

test("05 Abstention does not invent sources", async ({ page }) => {
  await fakeAnswer(page, { type: "ABSTENTION", requestId: "fake-5", answerMode: "INSUFFICIENT_EVIDENCE", route: "HIERARCHICAL_RAG", reason: "Chưa tìm được điều khoản phù hợp.", citations: [], trace: {} });
  await submit(page);
  await expect(page.getByText("Chưa tìm được điều khoản phù hợp.")).toBeVisible();
  await expect(page.locator(".citation-card")).toHaveCount(0);
});

test("06 Provider error is a distinct state", async ({ page }) => {
  await fakeAnswer(page, { type: "ERROR", requestId: "fake-6", code: "PROVIDER_TIMEOUT", message: "Dịch vụ tạm lỗi.", trace: {} });
  await submit(page);
  await expect(page.locator("main p[role='alert']")).toHaveText("Dịch vụ tạm lỗi.");
});

test("07 Network error is visible", async ({ page }) => {
  await page.route("**/api/v1/answer-streams", async (route) => route.fulfill({ status: 503, body: "unavailable" }));
  await submit(page);
  await expect(page.locator("main p[role='alert']")).toContainText("503");
});

test("08 Invalid answer with no source is rejected", async ({ page }) => {
  await fakeAnswer(page, { ...grounded, citations: [] });
  await submit(page);
  await expect(page.locator("main p[role='alert']")).toContainText("thiếu nguồn");
});

test("09 Keyboard focus and context fields", async ({ page }) => {
  await fakeAnswer(page, grounded);
  await page.goto("/");
  await page.getByLabel("Quy chế (nếu biết)").selectOption("vnu_qd_3626_2022");
  await page.getByLabel("Năm tuyển sinh (nếu biết)").fill("2022");
  await page.getByLabel("CÂU HỎI CỦA BẠN").fill("Điều kiện X là gì?");
  const submitButton = page.getByRole("button", { name: "Gửi câu hỏi" });
  await submitButton.focus();
  await expect(submitButton).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByText("Điều kiện X theo quy chế.")).toBeVisible();
  await expect.poll(() => page.evaluate(() => {
    const input = document.querySelector("textarea");
    return input?.value;
  })).toBe("Điều kiện X là gì?");
});

test("10 Full-stack API and workflow use only a scripted fake provider", async ({ page }) => {
  // The fixture only has 2022 evidence; give the real workflow the same scope.
  await submit(page, "vnu_qd_3626_2022");
  await expect(page.getByText("Điều kiện X trong quy chế.")).toBeVisible();
  await page.getByRole("button", { name: /\[E1\].*3626\/2022/ }).click();
  await expect(page.getByText("PDF canonical · trang 5")).toBeVisible();
  await expect(page.getByText("PASS", { exact: true })).toBeVisible();
});

test("11 Source panel keeps the latest selected citation", async ({ page }) => {
  const second = { ...citation, evidenceId: "E2", nodeId: "node-2", documentNumber: "5115/2014" };
  await fakeAnswer(page, { ...grounded, citations: [citation, second] });
  await page.route("**/api/v1/sources/**", async (route) => {
    const nodeId = route.request().url().endsWith("node-2") ? "node-2" : "node-1";
    if (nodeId === "node-1") await new Promise((resolve) => setTimeout(resolve, 600));
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({
      nodeId, documentId: citation.documentId, documentNumber: nodeId === "node-2" ? "5115/2014" : "3626/2022",
      documentTitle: "Quy chế", hierarchyPath: ["Điều 5"], excerpt: nodeId === "node-2" ? "Nguồn thứ hai." : "Nguồn thứ nhất.",
      canonicalPageStart: 5, canonicalPageEnd: 5, coveredNodeIds: [],
    }) });
  });
  await submit(page);
  await page.getByRole("button", { name: /\[E1\].*3626\/2022/ }).click();
  await page.getByRole("button", { name: /\[E2\].*5115\/2014/ }).click();
  await expect(page.getByText("Nguồn thứ hai.")).toBeVisible();
  await page.waitForTimeout(700);
  await expect(page.getByText("Nguồn thứ hai.")).toBeVisible();
});

test("12 Mobile layout stays readable without horizontal overflow", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await fakeAnswer(page, grounded);
  await submit(page);
  await expect(page.getByText("Điều kiện X theo quy chế.")).toBeVisible();
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
  );
  expect(overflow).toBe(false);
  await page.screenshot({ path: "test-results/mobile-demo.png", fullPage: true });
});
