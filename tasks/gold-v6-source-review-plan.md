# T90 — Chốt v8 và kiểm chất lượng 50 scenario v6

Yêu cầu 06/10/2026: người dùng chốt v8, yêu cầu xóa candidate v7; review
`gold-scenario-50-candidates-v6.json`. Không sửa v6, runtime, scorer hoặc corpus;
không gọi Modal/LLM API. Dùng ba Markdown hiện có để đọc nội dung, PDF canonical
quyết định khi có bảng/con số/câu chữ chưa chắc chắn.

Status: **COMPLETE / V8_USER_APPROVED / V6_NOT_READY_FOR_GOLD_AS_IS**.
[Báo cáo 50 câu và verification](../docs/operations/gold-v6-source-review-20261006.md).

## T90A — Ghi nhận quyết định v8

- [x] Ghi nguyên văn user approval trong manifest/lock có hash v8; không tự
  giả định danh tính người duyệt khác hoặc suy thành kết quả benchmark.
- [x] Xóa đúng `data/benchmarks/gold-50-candidates-v7.json` đã được yêu cầu;
  lưu deletion receipt/hash, giữ changelog T89 và các snapshot/results lịch sử.
- [x] Hash v8 không đổi; ghi rõ schema candidate và approval bên ngoài khác nhau.

## T90B — Review đủ 50 câu v6

- [x] Snapshot/hash input, Markdown, ba PDF, schema và citation tree.
- [x] C1: question/facts/answer/claims/AND-OR evidence đủ nghĩa; kiểm điều kiện,
  ngoại lệ, loại GPA, phép tính, thẩm quyền và đáp án chấm được.
- [x] C2: điều áp dụng/cohort/năm quy chế; canonical doc/path/hash/page/quote.
- [x] C3/C4: phân bố thực tế, trùng nguyên văn/họ tình huống và giới hạn
  development vs test; không dùng kết quả RAG để quyết định gold.
- [x] 50 review records có nguồn/trang/lý do và PASS/PARTIAL/REPAIR rõ ràng;
  schema/reference checks riêng, không coi kiểm máy thay review pháp lý.
- [x] Verify v6/corpus/runtime/results không đổi; báo cáo bền vững và cập nhật task.

Output: `docs/operations/gold-v6-source-review-20261006.md`; records/manifest/
verification tại `tmp/t90/`. Verification offline bằng JSON Schema và API công
khai SourceResolver/load_candidate_cases; đọc Markdown theo page markers, chỉ
render PDF tại `tmp/t90/` khi cần. Đánh giá readiness của v6, không tự sửa dataset
hoặc gán user approval cho v6.

Verification đã chạy: prepare_review/author_review/verify_review offline.
Đủ 50 records, 40 trang Markdown/7 trang PDF đã đọc, 50/50 schema và 61 source
entries hợp lệ; 43 answer PASS/7 PARTIAL, 29 C1 PASS/21 REPAIR. Cả 50 cần sửa
requestedRegulationYears. V6/input/corpus giữ hash; 171 frozen runtime inputs
khớp T87; 43 prior-output fingerprints giữ nguyên. V8 lock/approval/hash và
deletion receipt PASS. V6 chưa sửa/chưa user chốt, không chạy benchmark mới.
