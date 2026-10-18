# T89 — Sửa 50 candidate v7 thành phiên bản v8 có căn cứ

Yêu cầu 06/10/2026; phụ thuộc review T88. Giữ 50 case IDs, v7/T87 bất biến;
không sửa runtime/scorer và không gọi Modal. Bản sửa vẫn CANDIDATE_UNREVIEWED.

Status: **CORRECTION_COMPLETE / HUMAN_REVIEW_PENDING**. Đã chạy verification
offline; [báo cáo và 50 case](../docs/operations/gold-v8-corrections-20261006.md).

## T89A — Nội dung và nhóm bằng chứng

- [x] Sửa referenceAnswer, requiredClaims, prohibitedClaims theo PDF gốc.
- [x] Sửa question/providedFacts khi cần dữ kiện để có kết luận xác định;
  ghi riêng từng thay đổi tiền đề, không coi là chỉ rescore câu hỏi cũ.
- [x] Giữ 11 câu thiếu nguồn theo giả định đã thông báo trong lúc chưa nhận
  lựa chọn; không bịa quy định đơn vị. Tách 2 câu thiếu dữ kiện thành CLARIFICATION.
- [x] Nhóm allOf gồm đủ định nghĩa/điều kiện/ngoại lệ cần dùng; quote đúng
  source node đã được đối chiếu PDF, không dùng quote chỉ vì node tồn tại.

Output: `data/benchmarks/gold-50-candidates-v8.json` và change log từng ID.
Verification: đọc lại đủ 50 bản sửa theo T88/source PDF, kiểm calculations,
loại điểm/GPA/cohort, thẩm quyền, AND/OR, hậu quả và ngoại lệ.

## T89B — Metadata, provenance và đóng gói

- [x] JSON Schema PASS; ID/question/evidence/claim references duy nhất hợp lệ.
- [x] Năm quy chế yêu cầu khác cohort; basis ghi điều áp dụng; page PDF 1-based,
  path/hash/quote/node/location khớp; sourceForms/sourceScope/family có nghĩa.
- [x] Manifest sửa ghi hash v7/v8/ba PDF, lịch sử trợ lý sửa, không tự gán
  model sinh gốc hoặc human approval; phân bố grounded/clarification/insufficient.
- [x] Xác nhận v7/ba PDF/T87 scores không đổi; báo cáo 50/50 IDs và nội dung
  chưa thể xác nhận riêng, không tự rerun/rescore.

Verification offline tại `tmp/t89/`; báo cáo bền vững tại
`docs/operations/gold-v8-corrections-20261006.md`. Không công bố “gold đã duyệt”
chỉ từ schema/quote checks; human review và benchmark lock là bước riêng.

Kết quả: 17 DIRECT/20 SCENARIO/2 CLARIFICATION/11 INSUFFICIENT; retrieval có
căn cứ có 37 câu, 85 evidence entries/79 node/51 claim groups. 31 câu đổi
question/providedFacts; 44 đổi input/context hoặc caseType. 50/50 schema,
claim references, source metadata, change log PASS; 171 frozen runtime inputs
khớp T87. Human review vẫn pending; chưa chạy benchmark v8.
