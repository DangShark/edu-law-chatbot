# T88 — Kiểm tra chất lượng candidate v7 với PDF gốc

Yêu cầu 06/10/2026: review 50 câu `data/benchmarks/gold-50-candidates-v7.json`;
không sửa candidate, không chạy retrieval/Modal và không tự duyệt thành gold.

## Acceptance / verification

- [x] Khóa hash input và ba PDF canonical; kiểm schema và provenance.
- [x] Đối chiếu đủ 50 question/referenceAnswer/requiredClaims/supportOptions với
  PDF gốc. Text/index chỉ hỗ trợ tìm trang; kiểm ảnh các trang scan liên quan.
- [x] Tách lỗi đáp án/điều kiện áp dụng khỏi lỗi nhãn bằng chứng/metadata.
- [x] Kiểm độ phủ, trùng lặp và ranh giới benchmark đã dùng chạy T87.
- [x] Ghi báo cáo từng case, hướng sửa và nguồn điều/khoản/trang PDF (1-based).
- [x] Kiểm 50 ID duy nhất, tính lại thống kê từ review, xác nhận input/source
  không đổi. Kết luận assistant review không thay cho người duyệt cuối.

Artifact kiểm tra tại `tmp/t88/`; báo cáo bền vững tại
`docs/operations/gold-v7-source-review-20261006.md`. Không thay code runtime,
không điều chỉnh gold theo kết quả thắng/thua của retriever.

## Kết quả 06/10/2026

**AUDIT_COMPLETE / NOT_READY_FOR_GOLD / HUMAN_REVIEW_PENDING**.
[Review từng case](../docs/operations/gold-v7-source-review-20261006.md).
ReferenceAnswer: 9 PASS, 18 WRONG, 14 PARTIAL, 9 UNSUPPORTED theo review
assistant. C1 nội dung + claim/support: 4 PASS, 46 cần sửa; metadata khiến cả
50 chưa dùng nguyên trạng được. 67 schema errors/67 page mismatches giữ nguyên
trong input; source/input hashes sau review không đổi. Verification tại
`output/archives/workspace-artifact-history-20261006/curation/t88/verification.json`; không gọi Modal, không sửa runtime/candidate.
Chưa tạo bản sửa, chưa người duyệt cuối, chưa rescore ba RAG.
