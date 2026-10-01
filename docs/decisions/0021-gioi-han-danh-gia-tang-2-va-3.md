# ADR-0021: Giới hạn đánh giá nghiên cứu ở Tầng 2 và Tầng 3

## Trạng thái

Phạm vi hai tầng được người thực hiện xác nhận ngày 07/09/2026. Chi tiết protocol,
nhãn gold, ngân sách mẫu và judge còn phải khóa ở T59/T59A trước final evaluation.
Không phê duyệt R2/B1, không cho phép gọi live LLM hoặc train trong lượt lập kế hoạch.

## Bối cảnh

Framework có bốn tầng nhưng backlog mới chỉ nhắc chung về metric. Người thực hiện
chọn đúng mục 4 (hiểu câu hỏi/retrieval) và mục 5 (sinh/kiểm tra câu trả lời).
Giữ toàn bộ bốn tầng sẽ tạo thêm việc annotation dữ liệu/Tree/Graph và điểm tổng
workflow không thuộc lựa chọn này, trong khi deadline cả báo cáo là 20/11/2026.

## Quyết định

- Chỉ có bốn nhóm đánh giá nghiên cứu: semantic analysis, retrieval, grounded
  answer, citation/applicability verifier. Giữ ba Answer Score nhị phân riêng.
- Không yêu cầu Legal Data Accuracy, Tree Structural Accuracy, Entity/Relation F1,
  Mapping Accuracy, Behavior Accuracy hoặc End-to-End Success Rate trong báo cáo
  nghiên cứu. Các phần tương ứng trong framework được đánh dấu ngoài phạm vi.
- Quality gate nguồn/provenance/hash, audit lỗi đã biết, test hành vi và browser
  E2E vẫn bắt buộc. Không tạo bộ gold riêng cho Tầng 1 chỉ để tính metric đã bỏ;
  không bỏ kiểm nguồn gold QA hoặc coi artifact PASS là semantic correctness.
- Giữ A/B/C nhưng thu hẹp phép đo: A so sánh S1 Standard/S2 Hierarchical bằng
  retrieval và answer; B so sánh 2B/4B Base/SFT bằng answer trên fixed context;
  C đo các thành phần Tầng 2/3 của S3 adaptive và verifier, không có điểm tổng Tầng 4.
- S0 LLM-only và H1 Tree-only không bắt buộc; chỉ chạy khi pre-register và có
  ngân sách riêng. Không thêm runtime route hay suy tác động riêng từng thành phần
  từ so sánh toàn pipeline. Chưa tự thay reranker/config; T59 giải quyết protocol.
- Không đổi corpus, runtime architecture, QLoRA 2B/4B hoặc deadline của ADR-0020.

## Hệ quả

Specification mục 8, framework, plan và todo phải cùng dùng phạm vi này. T54 đổi
tên/nội dung, không bị hủy; T38/T49 vẫn kiểm hệ thống end-to-end. T50 được chia
thành scorer theo nhóm; thêm gold semantic labels và bộ verifier challenge có
review độc lập. Việc đã viết contract không đồng nghĩa metric đã được triển khai.

ADR này điều chỉnh phần đánh giá rộng hơn trong thiết kế/ADR-0002 và cách diễn
giải thí nghiệm C tại ADR-0020; không thay các quyết định kỹ thuật/review lịch sử.
