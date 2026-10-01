# ADR-0035: Chuyển toàn bộ LLM API sang DeepSeek‑V4.1‑Flash chính thức

Ngày: 24/09/2026. Trạng thái: được người thực hiện chọn; thay quyết định provider
hiện hành của ADR-0009, ADR-0024 và ADR-0031. ADR-0036 thay riêng cấu hình
thinking/output của query-time; các quyết định provider/base URL/model ở đây vẫn giữ.

## Bối cảnh

Query-time, pipeline Graph và LLM-as-a-judge từng dùng `DeepSeek-V4-Flash` qua
FPT Marketplace với nhiều tên biến/lớp riêng. Người thực hiện chuyển toàn bộ
LLM call trong repo sang API chính thức của DeepSeek và model mới
DeepSeek‑V4.1‑Flash. Retrieval, prompt nghiệp vụ, corpus và artifact đã khóa
không cần thay đổi theo việc đổi provider.

Tài liệu chính thức DeepSeek ngày 10/09/2026 quy định tên model API là
`deepseek-flash`; alias `deepseek-v4-flash` chỉ được định tuyến tạm thời. Base URL
OpenAI-compatible là `https://api.deepseek.com`. Model mặc định bật thinking;
`temperature` không có hiệu lực trong thinking mode.

## Quyết định

- Dùng duy nhất `DEEPSEEK_API_KEY`, `DEEPSEEK_API_BASE_URL` và
  `DEEPSEEK_MODEL`; giá trị khóa là `https://api.deepseek.com` và
  `deepseek-flash`. Không fallback sang biến FPT.
- Query-time, Graph extraction/review và LLM-as-a-judge dùng chung
  `DeepSeekChatSettings`/`DeepSeekOpenAIChatClient`. Request chat luôn non-stream,
  `temperature=0`, `thinking={"type":"disabled"}` và
  `response_format={"type":"json_object"}`.
- Giữ output budget query-time 8.192 và judge 2.048 token. Trần API 393.216 token
  chỉ là validation cap, không phải output mặc định.
- Chỉ chấp nhận `finish_reason=stop`; `length` là truncated, còn content filter,
  tool call, aborted hoặc thiếu tài nguyên đều fail closed.
- Config Graph đang vận hành ghi `DEEPSEEK_API`/`deepseek-flash`. Contract vẫn
  đọc được cặp provenance FPT/model cũ để mở artifact lịch sử; khả năng đọc này
  không phải fallback gọi FPT.
- Không sửa `.env` chứa secret. Người vận hành tự đặt key DeepSeek; unit test chỉ
  dùng fake/mock transport và live smoke vẫn cần opt-in riêng.

## Hệ quả

Toàn bộ call LLM hiện hành dùng một key/provider chính thức, giảm nhánh cấu hình
và tránh phụ thuộc endpoint FPT. Thinking bị tắt có chủ đích để `temperature=0`
thực sự áp dụng và để giữ độ trễ có giới hạn. Việc đổi model có thể làm thay đổi
answer/judge distribution; các báo cáo benchmark mới phải khóa model/provider
trong manifest và không so ngầm với lần chấm FPT cũ.

Artifact/báo cáo đã sinh bằng FPT vẫn giữ nguyên provenance và không được coi là
đã sinh lại bằng V4.1. Live smoke chỉ chứng minh kết nối/schema, không chứng minh
độ chính xác benchmark.

## Nguồn chính thức

- DeepSeek change log: https://api-docs.deepseek.com/updates/
- Models & Pricing: https://api-docs.deepseek.com/quick_start/pricing/
- Chat Completions API: https://api-docs.deepseek.com/api/create-chat-completion/
- Thinking Mode: https://api-docs.deepseek.com/guides/thinking_mode/
- JSON Output: https://api-docs.deepseek.com/guides/json_mode/
