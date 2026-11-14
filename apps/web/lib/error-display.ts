// F31 (user 14/11/2026): errors are shown in plain Vietnamese with a next step; the API code or
// HTTP status stays available under "Chi tiết kỹ thuật". The API contract is unchanged: an
// ERROR stays an ERROR, so no evaluation can read it as a refusal.

export type ErrorDisplay = { title: string; text: string; detail: string };

/** The HTTP status of a failed request to the Query API. */
export class ApiStatusError extends Error {
  readonly status: number;

  constructor(status: number) {
    super(`Không kết nối được API (${status}).`);
    this.name = "ApiStatusError";
    this.status = status;
  }
}

const RETRY_OR_REPHRASE =
  "Bạn có thể bấm Thử lại, hoặc hỏi cụ thể hơn: nêu quy chế (2010, 2014 hay 2022) hoặc năm nhập học.";

/** An ERROR response of the workflow, by its API code. */
export function responseErrorDisplay(code: string): ErrorDisplay {
  const detail = `Mã lỗi: ${code}`;
  switch (code) {
    case "PROVIDER_OUTPUT_ERROR":
      return {
        title: "Chưa trả lời được câu hỏi này",
        text: `Hệ thống chưa tạo được câu trả lời đáng tin cậy cho câu hỏi này. ${RETRY_OR_REPHRASE}`,
        detail,
      };
    case "PROVIDER_TIMEOUT":
    case "PROVIDER_RATE_LIMIT":
    case "PROVIDER_REQUEST_ERROR":
      return {
        title: "Hệ thống đang bận",
        text: "Mô hình ngôn ngữ đang phản hồi chậm hoặc quá tải. Vui lòng thử lại sau ít phút.",
        detail,
      };
    case "PROVIDER_CONTEXT_LIMIT":
      return {
        title: "Câu hỏi quá dài để xử lý",
        text: "Câu hỏi và các điều khoản liên quan vượt giới hạn xử lý. Hãy tách thành các câu hỏi ngắn hơn.",
        detail,
      };
    default:
      return {
        title: "Hệ thống tạm lỗi",
        text: `Đã có lỗi khi xử lý câu hỏi. ${RETRY_OR_REPHRASE}`,
        detail,
      };
  }
}

/** A request that did not produce a workflow response (network, HTTP status, bad payload). */
export function failureDisplay(cause: unknown): ErrorDisplay {
  if (cause instanceof ApiStatusError) {
    if (cause.status === 503) {
      return {
        title: "Hệ thống đang khởi động",
        text: "Máy chủ đang nạp dữ liệu hoặc tạm thời chưa sẵn sàng. Vui lòng thử lại sau vài phút.",
        detail: `HTTP ${cause.status}`,
      };
    }
    return {
      title: "Không kết nối được máy chủ",
      text: "Không gửi được câu hỏi tới máy chủ. Vui lòng thử lại sau.",
      detail: `HTTP ${cause.status}`,
    };
  }
  if (cause instanceof TypeError) {
    return {
      title: "Không kết nối được máy chủ",
      text: "Không gửi được câu hỏi tới máy chủ. Kiểm tra kết nối mạng rồi thử lại.",
      detail: cause.message,
    };
  }
  // The client's own checks (e.g. "Câu trả lời thiếu nguồn.") are user-facing safety messages:
  // they stay in the main text, not under the collapsed details.
  const reason = cause instanceof Error && cause.message ? cause.message : "Không thể xử lý yêu cầu.";
  return {
    title: "Phản hồi không hợp lệ",
    text: `${reason} Vui lòng thử lại.`,
    detail: reason,
  };
}
