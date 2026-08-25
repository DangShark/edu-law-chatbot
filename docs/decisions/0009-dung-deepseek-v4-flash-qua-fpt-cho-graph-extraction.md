# ADR-0009: Dùng DeepSeek-V4-Flash qua FPT cho graph extraction

## Trạng thái

Đã chấp thuận cho T25–T26; chưa chấp thuận cho answer generator hoặc General LLM.

## Ngày

2026-08-23

## Bối cảnh

Người thực hiện khóa luận chọn API OpenAI-compatible của FPT Marketplace tại
`https://mkp-api.fptcloud.com/v1/chat/completions` và model
`DeepSeek-V4-Flash` để sinh toàn bộ candidate entity/relation theo ADR-0007.

Mẫu request được cung cấp có `stream=true`, `temperature=1` và các tham số phục vụ
chat. Graph extraction lại cần JSON hoàn chỉnh, khả năng tái lập, giới hạn chi phí và
validation trước khi bất kỳ output nào được sử dụng.

Không tìm thấy tài liệu công khai chính thức mô tả riêng structured-output/JSON mode
của model này. Vì vậy implementation chỉ dùng các trường có trong contract mẫu do
người dùng cung cấp; không giả định `response_format`, tool calling hoặc tham số riêng
khác được hỗ trợ.

## Quyết định

1. Provider cố định host HTTPS `mkp-api.fptcloud.com`, base path `/v1`, model
   `DeepSeek-V4-Flash`; key chỉ đọc từ `FPT_LLM_API_KEY` dưới dạng `SecretStr`.
2. Extraction dùng `stream=false`, `temperature=0`, `max_tokens=8192`, `top_p=1`,
   presence/frequency penalty bằng 0. Không dùng `top_k` vì không cần cho extraction
   xác định và không dùng `response_format` khi chưa được xác minh.
3. T25 được chia thành 167 context có giới hạn: ba context `DOCUMENT` và 164 context
   `ARTICLE` chứa đầy đủ Khoản/Điểm con. Không gửi toàn bộ clean Tree trong một call.
4. Prompt coi nội dung pháp lý là dữ liệu không tin cậy. Output phải là JSON-only và
   chỉ được phép dùng bốn entity allowlist; T25 không được sinh relation.
5. Boundary Pydantic từ chối extra field, sai enum, response rỗng/truncated và evidence
   ngoài context. Evidence quote phải xuất hiện nguyên văn trong `normalizedText` của
   đúng node đã gửi.
6. Candidate hợp lệ vẫn bắt đầu `UNREVIEWED`, ghi model/prompt/confidence và không
   được tự động đưa vào graph retrieval.
7. Batch preparation là offline và xác định. Live execution phải là opt-in riêng,
   có resume/failure artifact và không retry mù khi trạng thái request không rõ.
   Smoke runner chỉ gọi năm context đã khóa; full runner là bước riêng cần xác nhận
   chi phí trước khi chạy.
8. Batch/manifest chỉ được ghi trong `data/graph_extraction/` (hoặc `tmp/` khi test),
   không cho config ghi đè clean Tree hay dữ liệu nguồn.

## Threat model ngắn

| Rủi ro | Kiểm soát |
| --- | --- |
| Lộ API key | `.env` ignored, `SecretStr`, không log header/body chứa key |
| SSRF qua base URL | Chỉ chấp nhận đúng HTTPS host/path FPT đã khóa |
| Prompt injection trong văn bản | Model không có tool; output chỉ là data và qua schema/evidence validator |
| Hallucinated node/quote | Node allowlist theo context và kiểm tra quote nguyên văn |
| Chi phí/token không giới hạn | 167 context bounded, context tối đa 50.000 ký tự, output tối đa 8.192 token; prompt giới hạn 8 entity/ARTICLE |
| Quota/429 hoặc response lỗi | Typed error; không ghi output giả và batch sau phải resume được |

## Hệ quả

- Provider adapter có thể dùng lại ở T26, nhưng relation extraction chỉ bắt đầu sau
  khi T25 có tập entity candidate đã validation/review theo đúng dependency.
- Pilot v1 đạt 4/5 context nhưng gán sai `COHORT_PERIOD` cho năm học/học kỳ và gặp
  một provider response lỗi. Prompt v2 sửa ontology nhưng diagnostic xác định Điều
  23/2022 bị `PROVIDER_TRUNCATED` ở trần 4.096 token.
- Prompt v3 giới hạn 8 entity/ARTICLE, evidence ngắn và tăng trần lên 8.192 token.
  Live smoke v3 đạt 5/5 context, 0 failure và 14 candidate có evidence hợp lệ. Đây
  mới là sample validation, không phải hoàn tất T25 hay cho phép tự động chạy full.
- Nếu FPT công bố structured-output contract chính thức, cần pilot và ADR bổ sung
  trước khi thêm field mới vào request.

## Tài liệu thư viện

- HTTPX timeouts: <https://www.python-httpx.org/advanced/timeouts/>
- HTTPX mock transports dùng trong unit test:
  <https://www.python-httpx.org/advanced/transports/#mock-transports>
