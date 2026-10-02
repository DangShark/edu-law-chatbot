# ADR-0044 — Router theo phụ thuộc căn cứ và requested document scope

Ngày: 02/10/2026. ACCEPTED theo yêu cầu triển khai sau review router; T78I.
Bổ sung ADR-0043, không thay hai nhánh hoặc mô hình/provider hiện hành.

## Bối cảnh

Tra cứu song song nhiều văn bản khác với nối căn cứ xuyên văn bản. Tình huống
cá nhân và phép tính đơn giản không tự là multi-hop. Scope cũ xử lý cohort trước
văn bản yêu cầu, khiến câu có cohort và yêu cầu đối chiếu mất nguồn.

## Quyết định

- LLM router phân loại theo phụ thuộc giữa các căn cứ. Tra cứu độc lập, trình
  bày/đối chiếu trực tiếp → Hybrid; nối điều kiện/ngoại lệ/dẫn chiếu/chuyển tiếp
  để rút ra kết luận → Hierarchy, kể cả trong một văn bản hoặc không có cá nhân.
  Câu nhiều ý có ít nhất một yêu cầu multi-hop dùng Hierarchy cho toàn câu.
- Phép tính một công thức với dữ kiện đủ có thể Hybrid; cần nối quy định để
  chọn công thức/mẫu số/loại trừ là Hierarchy. Không classifier từ khóa hay ví dụ gold.
- Văn bản được nêu rõ trong question quyết định requested retrieval scope;
  cohort/context giữ dữ kiện applicability nhưng không xóa nguồn được yêu cầu.
  Không dùng năm cohort/nhập học làm thành viên của danh sách năm quy chế.
  Không có requested documents thì giữ policy scope theo context/cohort hoặc
  cả ba văn bản như trước. Phân tích lại normalized context không làm mất scope.
- Giữ schema route/confidence/reason, temperature=0, non-thinking, threshold 0.6,
  invalid/uncertain fallback Hierarchy-only. Confidence là self-report về độ rõ
  của phân loại, không phải xác suất được calibration hay độ đủ căn cứ pháp lý.
- Scope parser là heuristic trên corpus khóa, không bảo đảm mọi diễn đạt năm
  được hiểu đúng. Không suy diễn thêm cohort hoặc sửa nội dung pháp lý.

## Verification và giới hạn

Regression tests phải RED trước GREEN, kiểm scope qua clarification/router/
retrieval và bảo toàn các quyết định LLM hợp lệ. Prompt-contract/fake-provider
tests không chứng minh model thực tế phân loại đúng. Live development acceptance
và Route Macro-F1/confusion/fallback rate còn ở T78G; không tune benchmark/gold.
Không đổi API response schema, retrieval budget, verifier, artifacts hoặc release.
