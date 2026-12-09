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

async function openDetails(page: Page) {
  await page.getByText("Chi tiết xử lý").click();
}

test("token total is distinct from the largest per-call context", async ({ page }) => {
  await fakeAnswer(page, { ...grounded, trace: {
    ...trace, providerTotalTokens: 110000, providerMaxPromptTokens: 22000,
    providerMaxTotalTokens: 22500, providerCalls: [
      { stage: "generation", elapsedMs: 100, promptTokens: 22000, completionTokens: 500, totalTokens: 22500 },
    ],
  } });
  await submit(page);
  await openDetails(page);
  await expect(page.getByText("Tổng token (mọi lượt)", { exact: true })).toBeVisible();
  await expect(page.getByText("110000", { exact: true })).toBeVisible();
  await expect(page.getByText("Prompt lớn nhất/lượt", { exact: true })).toBeVisible();
  await expect(page.getByText("22000", { exact: true })).toBeVisible();
  await expect(page.getByText("Token lớn nhất/lượt", { exact: true })).toBeVisible();
  await expect(page.getByText(/^Lượt 1 ·/)).toHaveCount(0);
  await expect(page.getByText("Mã yêu cầu")).toHaveCount(0);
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
  await page.getByRole("button", { name: /Điều 5.*3626\/2022/ }).click();
  await expect(page.getByText("Nội dung Điều 5 trong nguồn.")).toBeVisible();
  await expect(page.getByText("Bản PDF gốc · trang 5")).toBeVisible();
  await page.screenshot({ path: "test-results/standard-demo.png", fullPage: true });
});

test("02 Hierarchical answer shows route", async ({ page }) => {
  await fakeAnswer(page, { ...grounded, route: "HIERARCHICAL_RAG", trace: { ...trace, routeDecision: { route: "HIERARCHICAL_RAG", confidence: 0.8, reason: "MULTI_PROVISION", retrievalStrategy: "BOTH" } } });
  await submit(page);
  await expect(page.getByText("Đã kiểm tra nguồn · Hierarchical")).toBeVisible();
  await openDetails(page);
  await expect(page.getByText("MULTI_PROVISION")).toBeVisible();
  await expect(page.getByText("BOTH", { exact: true })).toBeVisible();
});

test("03 Outside-domain question is declined and has no citation", async ({ page }) => {
  await fakeAnswer(page, { type: "GENERAL_ANSWER", requestId: "fake-3", answerMode: "GENERAL_KNOWLEDGE", route: "GENERAL_LLM", answer: "Xin lỗi, câu hỏi này nằm ngoài phạm vi hỗ trợ của chatbot.", notice: "Không sử dụng cơ sở tri thức quy chế ĐHQGHN.", citations: [], trace: {} });
  await submit(page);
  await expect(page.getByText("Ngoài phạm vi hỗ trợ", { exact: true })).toBeVisible();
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

test("06 Provider error is a distinct, friendly state with the code under technical details", async ({ page }) => {
  await fakeAnswer(page, { type: "ERROR", requestId: "fake-6", code: "PROVIDER_TIMEOUT", message: "Dịch vụ tạm lỗi.", trace: {} });
  await submit(page);
  await expect(page.getByText("Hệ thống đang bận")).toBeVisible();
  await expect(page.locator("main p[role='alert']")).toContainText("thử lại sau ít phút");
  await expect(page.getByText("Mã lỗi: PROVIDER_TIMEOUT")).toBeHidden();
  await page.getByText("Chi tiết kỹ thuật").click();
  await expect(page.getByText("Mã lỗi: PROVIDER_TIMEOUT")).toBeVisible();
  await expect(page.getByRole("button", { name: "Thử lại" })).toBeVisible();
});

test("06b An output error suggests naming the regulation or admission year", async ({ page }) => {
  await fakeAnswer(page, { type: "ERROR", requestId: "fake-6b", code: "PROVIDER_OUTPUT_ERROR", message: "Dịch vụ trả lời tạm thời không khả dụng.", trace: {} });
  await submit(page);
  await expect(page.getByText("Chưa trả lời được câu hỏi này")).toBeVisible();
  await expect(page.locator("main p[role='alert']")).toContainText("năm nhập học");
  await expect(page.locator("main p[role='alert']")).not.toContainText("PROVIDER");
});

test("07 Network error is visible and explained", async ({ page }) => {
  await page.route("**/api/v1/answer-streams", async (route) => route.fulfill({ status: 503, body: "unavailable" }));
  await submit(page);
  await expect(page.getByText("Hệ thống đang khởi động")).toBeVisible();
  await expect(page.locator("main p[role='alert']")).toContainText("thử lại sau vài phút");
  await page.getByText("Chi tiết kỹ thuật").click();
  await expect(page.getByText("HTTP 503")).toBeVisible();
});

test("08 Invalid answer with no source is rejected", async ({ page }) => {
  await fakeAnswer(page, { ...grounded, citations: [] });
  await submit(page);
  await expect(page.locator("main p[role='alert']")).toContainText("thiếu nguồn");
});

test("09 Keyboard focus and context fields", async ({ page }) => {
  await fakeAnswer(page, grounded);
  const posted = page.waitForRequest("**/api/v1/answer-streams");
  await page.goto("/");
  await page.getByLabel("Quy chế (nếu biết)").selectOption("vnu_qd_3626_2022");
  await page.getByLabel("Năm tuyển sinh (nếu biết)").fill("2022");
  await page.getByLabel("CÂU HỎI CỦA BẠN").fill("Điều kiện X là gì?");
  const submitButton = page.getByRole("button", { name: "Gửi câu hỏi" });
  await submitButton.focus();
  await expect(submitButton).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByText("Điều kiện X theo quy chế.")).toBeVisible();
  expect((await posted).postDataJSON()).toEqual({
    question: "Điều kiện X là gì?",
    context: { documentId: "vnu_qd_3626_2022", admissionYear: 2022 },
  });
  await expect(page.locator(".question")).toContainText("Điều kiện X là gì?");
  await expect(page.locator(".question")).toContainText("Quy chế 2022 · Năm tuyển sinh 2022");
  await expect(page.getByLabel("CÂU HỎI CỦA BẠN")).toHaveValue("");
});

test("10 Full-stack API and workflow use only a scripted fake provider", async ({ page }) => {
  // The fixture only has 2022 evidence; give the real workflow the same scope.
  await submit(page, "vnu_qd_3626_2022");
  await expect(page.getByText("Điều kiện X trong quy chế.")).toBeVisible();
  await page.getByRole("button", { name: /3626\/2022/ }).click();
  await expect(page.getByText("Bản PDF gốc · trang 5")).toBeVisible();
  await openDetails(page);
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
  await page.getByRole("button", { name: /3626\/2022/ }).click();
  await page.getByRole("button", { name: /5115\/2014/ }).click();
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

test("13 Inline marker opens its own source and is numbered by first appearance", async ({ page }) => {
  const second = { ...citation, evidenceId: "E7", nodeId: "node-7", hierarchyPath: ["Điều 9"], canonicalPage: 9 };
  await fakeAnswer(page, { ...grounded, answer: "Ý đầu. [E7]\n\nÝ sau. [E1]", citations: [citation, second] });
  await page.route("**/api/v1/sources/**", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({
      ...second, documentTitle: "Quy chế", excerpt: "Nội dung Điều 9.",
      canonicalPageStart: 9, canonicalPageEnd: 9, coveredNodeIds: [],
    }) });
  });
  await submit(page);
  await expect(page.locator(".answer-text")).not.toContainText("[E");
  await expect(page.locator(".citation-card").first()).toContainText("Điều 9");
  await page.getByRole("button", { name: "Mở căn cứ số 1" }).click();
  await expect(page.getByText("Nội dung Điều 9.")).toBeVisible();
});

test("14 Failed verification is never labelled as checked", async ({ page }) => {
  await fakeAnswer(page, { ...grounded, trace: { ...trace, firstVerification: "FAIL", finalVerification: "FAIL", finalIssues: ["UNSUPPORTED_CLAIM_1"], repairAttempted: true } });
  await submit(page);
  await expect(page.getByText("Chưa kiểm chứng được · Hybrid")).toBeVisible();
  await expect(page.getByText("Bộ kiểm chứng chưa xác nhận được câu trả lời này")).toBeVisible();
  await expect(page.getByText("Đã kiểm tra nguồn")).toHaveCount(0);
  await openDetails(page);
  await expect(page.getByText("UNSUPPORTED_CLAIM_1")).toBeVisible();
});

test("15 Earlier turns stay on screen and a failed question can be retried with its context", async ({ page }) => {
  const bodies: unknown[] = [];
  let attempt = 0;
  await page.route("**/api/v1/answer-streams", async (route) => {
    bodies.push(route.request().postDataJSON());
    attempt += 1;
    if (attempt === 2) await route.fulfill({ status: 503, body: "unavailable" });
    else await route.fulfill({ status: 200, contentType: "text/event-stream", body: sse(grounded) });
  });
  await submit(page);
  await expect(page.getByText("Điều kiện X theo quy chế.")).toHaveCount(1);
  await page.getByLabel("Năm tuyển sinh (nếu biết)").fill("2022");
  await page.getByLabel("CÂU HỎI CỦA BẠN").fill("Câu thứ hai?");
  await page.getByLabel("CÂU HỎI CỦA BẠN").press("Enter");
  await expect(page.getByText("Hệ thống đang khởi động")).toBeVisible();
  await expect(page.getByText("Điều kiện X theo quy chế.")).toHaveCount(1);
  await page.getByRole("button", { name: "Thử lại" }).click();
  await expect(page.getByText("Điều kiện X theo quy chế.")).toHaveCount(2);
  expect(bodies[2]).toEqual({ question: "Câu thứ hai?", context: { admissionYear: 2022 } });
  await page.getByRole("button", { name: "Cuộc trò chuyện mới" }).click();
  await expect(page.locator(".turn")).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Bạn muốn hỏi gì về quy chế đào tạo?" })).toBeVisible();
});

test("16 Waiting shows progress without a clock and can be stopped", async ({ page }) => {
  await page.route("**/api/v1/answer-streams", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 5_000));
    await route.fulfill({ status: 200, contentType: "text/event-stream", body: sse(grounded) }).catch(() => undefined);
  });
  await submit(page);
  await expect(page.getByText("Đang tra cứu trong ba quy chế…")).toBeVisible();
  await expect(page.getByRole("timer")).toHaveCount(0);
  await page.getByRole("button", { name: "Dừng" }).click();
  await expect(page.getByText("Đã dừng câu hỏi này.")).toBeVisible();
  await page.getByRole("button", { name: "Sửa câu hỏi", exact: true }).click();
  // Edited in place (F67), not copied into the composer below.
  await expect(page.getByLabel("Câu hỏi đang sửa")).toHaveValue("Điều kiện X là gì?");
  await expect(page.getByLabel("Câu hỏi đang sửa")).toBeFocused();
  await expect(page.getByLabel("CÂU HỎI CỦA BẠN")).toHaveValue("");
});

test("17 Source panel closes with Escape and returns focus; on mobile it is a sheet", async ({ page }) => {
  await fakeAnswer(page, grounded);
  await page.route("**/api/v1/sources/**", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({
      ...citation, documentTitle: "Quy chế", excerpt: "Nội dung nguồn.",
      canonicalPageStart: 5, canonicalPageEnd: 6, coveredNodeIds: [],
    }) });
  });
  await submit(page);
  const card = page.locator(".citation-card");
  await card.click();
  await expect(page.getByText("Bản PDF gốc · trang 5–6")).toBeVisible();
  await expect(card).toHaveAttribute("aria-current", "true");
  await page.keyboard.press("Escape");
  await expect(page.getByText("Nội dung nguồn.")).toHaveCount(0);
  await expect(card).toBeFocused();

  await page.setViewportSize({ width: 390, height: 844 });
  await card.click();
  await expect(page.getByText("Nội dung nguồn.")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)).toBe(false);
  await page.getByRole("button", { name: "Đóng", exact: true }).click();
  await expect(page.getByText("Nội dung nguồn.")).toHaveCount(0);
});

test("18 Conversations are kept in this browser, can be reopened, searched and deleted", async ({ page }) => {
  await fakeAnswer(page, grounded);
  await submit(page);
  await expect(page.getByText("Điều kiện X theo quy chế.")).toBeVisible();
  const history = page.getByRole("navigation", { name: "Cuộc trò chuyện đã lưu" });
  await expect(history.getByRole("button", { name: /^Điều kiện X là gì\?/ })).toBeVisible();

  await page.reload();
  await expect(page.getByRole("heading", { name: "Bạn muốn hỏi gì về quy chế đào tạo?" })).toBeVisible();
  await history.getByRole("button", { name: /^Điều kiện X là gì\?/ }).click();
  await expect(page.getByText("Điều kiện X theo quy chế.")).toBeVisible();
  await expect(page.getByText("Đã kiểm tra nguồn · Hybrid")).toBeVisible();

  await page.getByLabel("Tìm cuộc trò chuyện").fill("dieu kien");
  await expect(history.getByRole("button", { name: /^Điều kiện X là gì\?/ })).toBeVisible();
  await page.getByLabel("Tìm cuộc trò chuyện").fill("học phí");
  await expect(page.getByText("Không tìm thấy cuộc trò chuyện nào.")).toBeVisible();
  await page.getByLabel("Tìm cuộc trò chuyện").fill("");

  page.once("dialog", (dialog) => void dialog.accept());
  await page.getByRole("button", { name: "Xóa cuộc trò chuyện: Điều kiện X là gì?" }).click();
  await expect(page.getByText("Chưa có cuộc trò chuyện nào.")).toBeVisible();
  await expect(page.locator(".turn")).toHaveCount(0);
  await page.reload();
  await expect(page.getByText("Chưa có cuộc trò chuyện nào.")).toBeVisible();
});

test("19 A stored answer is re-checked: a tampered one is not shown", async ({ page }) => {
  await page.addInitScript(() => {
    window.localStorage.setItem("edu-law-chat.conversations.v1", JSON.stringify([{
      id: "c-1", title: "Bị sửa", createdAt: 1, updatedAt: 1,
      turns: [{ id: 1, question: "Bị sửa", context: {}, phase: "DONE", response: {
        type: "ANSWER", requestId: "x", answerMode: "GROUNDED", route: "HYBRID_RAG", answer: "Không nguồn.", citations: [], trace: {},
      } }],
    }]));
  });
  await page.goto("/");
  await expect(page.getByText("Chưa có cuộc trò chuyện nào.")).toBeVisible();
});

test("20 Markdown answer shows lists and bold, and a marker lights up its card", async ({ page }) => {
  await fakeAnswer(page, { ...grounded, answer: "Kết luận: **được miễn** [E1].\n\n- Điều kiện một\n- Điều kiện hai\n\n<b>không phải HTML</b>" });
  await submit(page);
  await expect(page.locator(".answer-text strong")).toHaveText("được miễn");
  await expect(page.locator(".answer-text li")).toHaveCount(2);
  await expect(page.locator(".answer-text b")).toHaveCount(0);
  await expect(page.getByText("<b>không phải HTML</b>")).toBeVisible();
  await expect(page.locator(".answer-text")).not.toContainText("**");
  await page.getByRole("button", { name: "Mở căn cứ số 1" }).hover();
  await expect(page.locator(".citation-card")).toHaveClass(/is-linked/);
  await expect(page.getByRole("button", { name: "Mở căn cứ số 1" })).toHaveClass(/is-linked/);
  await page.locator(".composer textarea").hover();
  await expect(page.locator(".citation-card")).not.toHaveClass(/is-linked/);
});

test("21 About dialog explains the system and closes", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Về hệ thống" }).click();
  const dialog = page.getByRole("dialog", { name: "Về hệ thống" });
  await expect(dialog).toBeVisible();
  await expect(dialog).toContainText("HHRAG");
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await page.getByRole("button", { name: "Về hệ thống" }).click();
  await page.getByRole("button", { name: "Đã hiểu" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
});

test("22 On mobile the history is a drawer and nothing overflows", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Cuộc trò chuyện mới" })).toBeHidden();
  await page.getByRole("button", { name: "Mở danh sách hội thoại" }).click();
  await expect(page.getByRole("button", { name: "Cuộc trò chuyện mới" })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)).toBe(false);
  await page.locator(".sidebar-close").click();
  await expect(page.getByRole("button", { name: "Cuộc trò chuyện mới" })).toBeHidden();
});

test("23 Light and dark themes: system default, toggle, remembered without a flash", async ({ browser }) => {
  const context = await browser.newContext({ colorScheme: "dark" });
  const page = await context.newPage();
  await page.goto("/");
  const html = page.locator("html");
  await expect(html).toHaveAttribute("data-theme", "dark");
  const toggle = page.getByRole("button", { name: "Đổi giao diện sáng/tối" });
  await expect(page.locator(".theme-icon-sun")).toBeVisible();
  await toggle.click();
  await expect(html).toHaveAttribute("data-theme", "light");
  await expect(page.locator(".theme-icon-moon")).toBeVisible();
  await expect(page.locator(".theme-icon-sun")).toBeHidden();

  // The saved choice beats the system setting, and is applied by the <head> script before hydration.
  await page.route("**/*", (route) => route.request().resourceType() === "script" ? route.abort() : route.continue());
  await page.reload();
  await expect(html).toHaveAttribute("data-theme", "light");
  await page.unroute("**/*");
  await page.reload();
  await toggle.click();
  await expect(html).toHaveAttribute("data-theme", "dark");
  await expect.poll(() => page.evaluate(() => getComputedStyle(document.body).backgroundColor)).toBe("rgb(12, 17, 29)");
  await context.close();
});

test("24 The logo in the top-left corner goes back to the home screen", async ({ page }) => {
  await fakeAnswer(page, grounded);
  await submit(page);
  await expect(page.getByText("Điều kiện X theo quy chế.")).toBeVisible();
  await page.getByRole("button", { name: "Về màn hình chính" }).click();
  await expect(page.getByRole("heading", { name: "Bạn muốn hỏi gì về quy chế đào tạo?" })).toBeVisible();
  await expect(page.locator(".turn")).toHaveCount(0);
  await expect(page.getByRole("navigation", { name: "Cuộc trò chuyện đã lưu" }).getByRole("button", { name: /^Điều kiện X là gì\?/ })).toBeVisible();
});

test("25 Editing a question replaces that turn in place and asks it again", async ({ page }) => {
  const bodies: unknown[] = [];
  await page.route("**/api/v1/answer-streams", async (route) => {
    bodies.push(route.request().postDataJSON());
    await route.fulfill({ status: 200, contentType: "text/event-stream", body: sse(grounded) });
  });
  await submit(page, "vnu_qd_3626_2022");
  await expect(page.getByText("Điều kiện X theo quy chế.")).toHaveCount(1);
  await page.getByLabel("CÂU HỎI CỦA BẠN").fill("Câu thứ hai?");
  await page.getByLabel("CÂU HỎI CỦA BẠN").press("Enter");
  await expect(page.getByText("Điều kiện X theo quy chế.")).toHaveCount(2);

  const first = page.locator(".turn").first();
  await first.hover();
  await first.getByRole("button", { name: "Chỉnh sửa câu hỏi" }).click();
  const editor = page.getByLabel("Câu hỏi đang sửa");
  await expect(editor).toHaveValue("Điều kiện X là gì?");
  await editor.press("Escape");
  await expect(editor).toHaveCount(0);
  await expect(page.locator(".turn")).toHaveCount(2);

  await first.hover();
  await first.getByRole("button", { name: "Chỉnh sửa câu hỏi" }).click();
  await editor.fill("Điều kiện Y là gì?");
  await editor.press("Enter");
  await expect(page.locator(".turn")).toHaveCount(1);
  await expect(page.locator(".question").getByText("Điều kiện Y là gì?")).toBeVisible();
  await expect(page.getByText("Điều kiện X là gì?")).toHaveCount(0);
  await expect(page.getByText("Câu thứ hai?")).toHaveCount(0);
  await expect(page.getByText("Điều kiện X theo quy chế.")).toHaveCount(1);
  expect(bodies).toHaveLength(3);
  expect(bodies[2]).toEqual({ question: "Điều kiện Y là gì?", context: { documentId: "vnu_qd_3626_2022" } });
});

test("26 Formulas are drawn in the answer and in the source excerpt", async ({ page }) => {
  await fakeAnswer(page, { ...grounded, answer: "Học phí tính theo công thức $M = a \\sum_{i=1}^{k} h_j n_i$ [E1]" });
  await page.route("**/api/v1/sources/**", async (route) => {
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({
      ...citation, documentTitle: "Quy chế", excerpt: "Học phí được tính theo công thức:\n$$\nM = a \\sum_{i=1}^{k} h_j n_i\n$$",
      canonicalPageStart: 5, canonicalPageEnd: 5, coveredNodeIds: [],
    }) });
  });
  await submit(page);
  const answer = page.locator(".answer-text");
  await expect(answer.locator(".katex")).toHaveCount(1);
  // The drawn part; the LaTeX source stays only in the hidden MathML annotation for screen readers.
  await expect(answer.locator(".katex-html")).toContainText("∑");
  await expect(answer.locator(".katex-html")).not.toContainText("\\sum");
  await expect(answer.locator(".ref")).toHaveCount(1);
  await page.locator(".citation-card").click();
  const excerpt = page.locator(".source-detail blockquote");
  await expect(excerpt.locator(".katex-display")).toHaveCount(1);
  await expect(excerpt.locator(".katex-html")).toContainText("∑");
  await expect(excerpt).toContainText("Học phí được tính theo công thức:");
  await expect(excerpt).not.toContainText("$$");
});
