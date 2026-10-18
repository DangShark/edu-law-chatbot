# ADR-0065 — Server-owned document coverage trong T109C3

- Ngày: 11/10/2026.
- Trạng thái: ACCEPTED_DEVELOPMENT_ONLY theo yêu cầu tiếp tục T109C3;
  chưa phê duyệt promotion vào production/comparison.
- Bổ sung ADR-0053 và ADR-0063; không thay public API hoặc kiến trúc Adaptive.

## Bối cảnh

T109C v2 tái hiện JSON hợp lệ nhưng `claimIndices` sai: Qwen sao chép cùng
dãy chỉ số cho các quy chế dù từng claim dẫn văn bản riêng. Correction không
sửa được. Liên kết này có thể tính chính xác từ citation đã resolve; giao cho
LLM vừa thừa vừa tạo lỗi output trước semantic verification.

## Quyết định

Thêm opt-in `GroundedGenerator(..., server_owned_document_coverage=True)`.
Default False giữ contract lịch sử và runtime web/comparison hiện tại.
Không thêm biến môi trường hoặc tự bật cho riêng Adaptive.

Trong chế độ mới, `documentCoverage` vẫn keyed đúng mọi requested document khi
scope có nhiều văn bản. Mỗi giá trị chỉ có `status` và `missingInformation`:
ANSWERED/CONDITIONAL cần null; INSUFFICIENT_EVIDENCE cần lý do không rỗng.
`claimIndices` là extra bị từ chối, không âm thầm bỏ hoặc chuyển contract.
Sau khi validate sections/citation provenance, code tính chỉ số zero-based
qua mọi sections từ document canonical thực sự của từng reference.

Không cho ANSWERED/CONDITIONAL không có own citation; không cho INSUFFICIENT
đồng thời có claim dẫn own document. Missing/extra document, unknown/mismatched
node/evidence vẫn bị từ chối. Giữ correction cap, section alignment, public
draft/response và tất cả semantic/completeness/applicability/calculation gates.
Derived links không chứng minh entailment, trả đủ thuộc tính hoặc đúng pháp lý.

Lát A chỉ thử fixed-input generation với schema mới; giữ question/context/
evidence/questionParts/scoped documents của saved snapshots, không có gold
answer/rubric trong prompt. So sánh bookkeeping riêng, không gọi judge hoặc
coi stage PASS là readiness. Selection và rule/fact/source verification là
lát B/C phụ thuộc tiếp; không chạy T116/T117 trước các gates.

## Phương án không chọn và giới hạn

- Không bỏ document coverage gate hoặc tự điền citation còn thiếu.
- Không remap chỉ số sai của output cũ rồi coi output đã hợp lệ.
- Không thay model/thinking, mở retry vô hạn hoặc sửa corpus/gold/scorer.
- Chưa promote contract mới bằng kết quả fixture hoặc vài stage calls.

Promotion cần controls source-reviewed của T109C3 trên toàn workflow, gồm
falsePASS và false-abstention. Nếu promote, cùng generator policy áp dụng cho
mọi methods, version protocol/snapshot; giữ nguyên kết quả cũ.
