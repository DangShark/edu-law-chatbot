# ADR-0024: Dùng DeepSeek-V4-Flash tạm thời cho Adaptive workflow

## Trạng thái

Người thực hiện chọn ngày 14/09/2026 cho giai đoạn phát triển T31–T38. Đây là
lựa chọn model query-time tạm thời, không phải khóa model cho đánh giá cuối.

## Bối cảnh

T31 đã có provider FPT và fake provider nhưng chưa chọn model sinh câu trả lời.
Nhánh QLoRA Qwen 2B/4B thuộc thí nghiệm offline T39–T43, chưa dùng làm runtime
Adaptive workflow. Model `DeepSeek-V4-Flash` đã có trên FPT Marketplace trong
pipeline Graph, nhưng quyền gọi API cho Graph không tự mở rộng sang workflow.

## Quyết định

- Dùng `DeepSeek-V4-Flash` qua FPT cho Clarification, Routing, General và grounded
  answer trong quá trình phát triển Adaptive workflow khi các node đó được xây.
- `FPT_WORKFLOW_LLM_MODEL` tách khỏi `FPT_LLM_MODEL` của Graph; workflow chỉ chấp
  nhận đúng model đã chọn và không fallback âm thầm. Key/base URL FPT vẫn phải
  được validation trước network.
- Chưa gọi smoke live trong quyết định này; test mặc định dùng fake provider.
  Một lượt live cần opt-in riêng, không đọc/in/log credential trong báo cáo.
- Không dùng Qwen 2B/4B query-time lúc này và không thay đổi kế hoạch QLoRA.
- Cập nhật 16/09: workflow gửi chat tới endpoint được FPT công bố là
  `https://mkp-api.fptcloud.com/chat/completions`. Cấu hình Graph extraction
  vẫn giữ base URL `/v1` và đường gọi cũ để không thay đổi pipeline dữ liệu.
  Đây là đổi endpoint của cùng provider/model, không phải đổi model hoặc bỏ
  citation verifier. HTTP 524/độ trễ từ gateway vẫn có thể xảy ra.
- Với câu quy chế có đúng các Khoản ngắn, đủ nguồn và được thu hẹp có điều kiện,
  generator/verifier thử ngân sách đầu ra 2.048 token thay vì 8.192. Câu khác
  giữ 8.192; nếu lượt ngắn bị `finish_reason=length`, thử lại bằng ngân sách
  đầy đủ. Repair ngữ nghĩa vẫn dùng ngân sách đầy đủ, không bỏ verifier.

## Hệ quả và thay đổi sau này

Workflow phụ thuộc vào provider protocol, không phụ thuộc trực tiếp model ID.
Khi người thực hiện yêu cầu đổi model, cần cập nhật settings/adapter tương ứng,
test lỗi và output schema, tài liệu quyết định, rồi kiểm development trước khi
thay cấu hình demo. Nếu chuyển sang provider/local runtime khác, thay adapter ở
boundary provider; không sửa Tree/Graph/retriever để đổi LLM. Không dùng benchmark
held-out để chọn model hoặc prompt.
