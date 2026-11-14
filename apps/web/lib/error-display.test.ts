import { describe, expect, it } from "vitest";

import { ApiStatusError, failureDisplay, responseErrorDisplay } from "./error-display";

describe("responseErrorDisplay", () => {
  it("explains an output error with a next step and keeps the code as detail", () => {
    const display = responseErrorDisplay("PROVIDER_OUTPUT_ERROR");
    expect(display.title).toBe("Chưa trả lời được câu hỏi này");
    expect(display.text).toContain("Thử lại");
    expect(display.text).not.toContain("PROVIDER");
    expect(display.detail).toBe("Mã lỗi: PROVIDER_OUTPUT_ERROR");
  });

  it.each(["PROVIDER_TIMEOUT", "PROVIDER_RATE_LIMIT", "PROVIDER_REQUEST_ERROR"])("treats %s as a busy service", (code) => {
    expect(responseErrorDisplay(code).title).toBe("Hệ thống đang bận");
  });

  it("asks for shorter questions on a context limit and falls back for unknown codes", () => {
    expect(responseErrorDisplay("PROVIDER_CONTEXT_LIMIT").title).toBe("Câu hỏi quá dài để xử lý");
    const unknown = responseErrorDisplay("INTERNAL_ERROR");
    expect(unknown.title).toBe("Hệ thống tạm lỗi");
    expect(unknown.detail).toBe("Mã lỗi: INTERNAL_ERROR");
  });
});

describe("failureDisplay", () => {
  it("tells a 503 from other HTTP failures and keeps the status as detail", () => {
    expect(failureDisplay(new ApiStatusError(503))).toMatchObject({ title: "Hệ thống đang khởi động", detail: "HTTP 503" });
    expect(failureDisplay(new ApiStatusError(500))).toMatchObject({ title: "Không kết nối được máy chủ", detail: "HTTP 500" });
  });

  it("maps a network failure and an invalid payload", () => {
    expect(failureDisplay(new TypeError("Failed to fetch")).title).toBe("Không kết nối được máy chủ");
    const invalid = failureDisplay(new Error("Câu trả lời thiếu nguồn."));
    expect(invalid.title).toBe("Phản hồi không hợp lệ");
    expect(invalid.text).toBe("Câu trả lời thiếu nguồn. Vui lòng thử lại.");
    expect(invalid.detail).toBe("Câu trả lời thiếu nguồn.");
    expect(failureDisplay("x").detail).toBe("Không thể xử lý yêu cầu.");
  });
});
