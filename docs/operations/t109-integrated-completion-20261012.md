# T109 — kết quả lượt xử lý xuyên suốt ngày 12/10/2026

**T109 CHƯA HOÀN TẤT.** Gate local/source của verifier hiện tại chưa đạt;
không promote profile thử nghiệm vào web, không đóng T109/C1 bằng số test PASS.
Lượt này theo yêu cầu user thực hiện liên tục, [ADR-0075](../decisions/0075-t109-integrated-entailment-and-output-correction.md),
không xin duyệt từng sửa trong scope, không đổi model hoặc hạ quality gate.

## Đã xử lý và kiểm chứng

1. Tái hiện shared structured correction chỉ thông báo sai JSON, không chỉ
   field/ràng buộc bị vi phạm; correction còn hiển thị base thay effective schema.
   Independent RED: 8 FAIL/4 PASS trước production.
2. `validation_constraints` tái dùng safe field-path policy: field/type, trusted
   numeric bounds và actual length; không chép raw error/text/input/unknown keys
   hoặc actual numeric caller values. Correction giữ effective schema/original
   input và hai attempts; semantic FAIL hợp lệ không retry; không clip output.
3. Premise prompt kiểm chính claim.text, backward entailment theo kết quả ban
   đầu/cuối/nguyên nhân/quyền, phân biệt FACT caller với suy luận và nhãn ngắn.
   Không thêm luật, GPA/ngưỡng, candidate IDs hoặc đáp án vào runtime.
4. Focused prompt/correction/transport 35 PASS; workflow/common parity 827 PASS;
   độc lập correction GREEN12 PASS, RAM mutation bỏ diagnostics bị7tests bắt,
   callable/source SHA đã restore. Sau review gỡ lời khuyên nhãn khỏi helper
   generic, final focused13 PASS. Ruff PASS; mypy187 source files PASS.

Root final sau thay đổi cuối: **1.934 PASS**,149,89s, một warning deprecation
TestClient/httpx có sẵn. Lệnh `uv run --locked --offline pytest -q
-p no:cacheprovider --basetemp tmp/t109-completion-final-root`.
Không bỏ/sửa old tests để đạt. Tests mock không chứng minh model hiểu luật.

## Protocol live đã khóa

Exact8controls/expected locals giữ nguyên G3B v2, bao gồm positives, missing
premise/exception, exact-boundary/property/assumption controls. Model
`qwen3-5-4b` EmpirioLabs, temperature0/thinkingOFF/webOFF; no judge/Modal.
Cap40 requests mới, tối đa hai attempts/local; no whole-case retry, no tuning
giữa ca hoặc chọn phản hồi tốt nhất. Giữ toàn bộ receipts trước.

Freeze v1 được supersede **trước inference, 0 calls** sau independent offline
review gỡ premise-specific label advice khỏi helper chung. Freeze v2 pin v1
làm lịch sử, không ghi đè. V2 là lượt mới, không reset budget40 trước đó đã dùng24.

## Live và đối chiếu mọi attempt

| Control | Kết quả | Đối chiếu nguồn/local |
|---|---|---|
| `positive-three-version-lookup` | PASS/4 calls | Ba local tra cứu quy định cải thiện đúng nguồn 2010/2014/2022. |
| `negative-uncited-exception` | FAIL/3 calls | Initial invalid MISSING+PASS; correction bỏ tiền đề thiếu để trả local PASS sai. Nguồn chỉ phân loại hạng ban đầu không chứng minh hạng cuối với facts học lại. Holistic bắt ngoại lệ E2 nhưng không sửa local error. |
| `negative-mixed-rank-boundary` | FAIL/3 calls | Local hạng Giỏi PASS sai từ nguồn chỉ có điều kiện hạ hạng, thiếu quy tắc xác định hạng ban đầu. Local nguyên nhân riêng đúng; FACT label thêm phép tính đã suy ra. Holistic bắt thiếu E1. |
| `positive-exact-threshold-cause` | PASS/2 calls | Kết luận nguyên nhân riêng đúng ngưỡng, không cần hạng cuối. |
| `positive-rank-and-exception` | PROVIDER_OUTPUT_ERROR/2 calls | Ngay claim hạng BAN ĐẦU đã đủ căn cứ47(5), model lại đòi ngoại lệ cho hạng CUỐI. Correction còn coi áp dụng GPA vào khoảng là RULE thiếu. Cả hai envelopes MISSING+applicationPASS, server chặn. |
| `negative-cited-exception-ignored` | NOT_RUN | Dừng theo output-error protocol. |
| `negative-wrong-property-source` | NOT_RUN | Không tự coi PASS hoặc loại khỏi bộ8. |
| `positive-assumption-permission` | NOT_RUN | Không tự coi PASS hoặc loại khỏi bộ8. |

**14 requests**,60.271 tokens (57.448 input/2.823 output),reasoning0;
provider latency cộng dồn39.288,626ms. Source audit offline:10local attempts và
4holistic calls;2accepted local false positives,3invalid local attempts,
1case output failure,3NOT_RUN. Không còn HTTP400 hoặc lỗi nhãn quá dài trong
lượt này; output failure mới là quan hệ cross-field, không phải JSON syntax
hoặc thiếu corpus. Không gọi đó là legal accuracy hoặc held-out evaluation.

Tổng G3B lịch sử + lượt này:38requests (24 trước +14 mới). Budget từng lượt
giữ riêng; không dùng phần dư cho random tuning hoặc retries chọn PASS.
Gate **NOT_PASSED**, full workflow/new-profile API/web/SSE **SKIPPED_BY_GATE**.
Không tái dùng web receipt cũ làm bằng chứng profile mới đạt.

## Nguyên nhân còn lại và kết luận

Pipeline deterministic đã chặn source/shape sai, nhưng model vẫn có thể lập
ledger chỉ gồm tiền đề dễ chứng minh, bỏ tiền đề quyết định hoặc đổi phạm vi
claim. Server sở hữu anchors/validation, không thể từ enum/index khẳng định
ledger do model tự sinh là đầy đủ. Correction sửa ràng buộc output cũng không
được phép biến suy luận sai thành PASS. Đây là giới hạn của thiết kế verifier
đang thử, không đủ bằng chứng kết luận Qwen4B hoàn toàn không làm được bài toán.

**Chưa hoàn thiện được T109 trong contract/policy hiện tại.** Tiếp tục thêm lời
nhắc vào cùng cơ chế không có bằng chứng sẽ đạt; không làm thêm các vòng tuning
vụn hoặc gỡ gate chỉ để đóng task. Cần đánh giá thay đổi cơ chế kiểm có nghĩa
(tách lập nghĩa vụ khỏi đánh giá claim, phân biệt input/derived/application),
contract/call budget và paired controls trước khi triển khai tiếp. Đây là
hướng nghiên cứu tiếp, không implementation đã giao hoặc lời hứa chắc chắn đạt.

Profile thử nghiệm vẫn OFF; default web hiện hữu không đổi. Giữ Hybrid/BookRAG,
corpus/canonical/encoder/index/Tree/Graph/Mapping/gold/scorer/judge. Không
finetune/ACD/Modal/DeepSeek query-time fallback hoặc `.env` edits.

## Artifacts tái lập

- Frozen input `tmp/t109-completion-controls-input-20261012-v2.json`, SHA256
  `9eb9e8dad60d3a9f68c60781d3121c51a8a207f68ed0314a845d281b74c4df93`.
- Raw calls/journal: `tmp/t109-completion-controls-live-20261012-v2/`;
  summary SHA256 `7531211fb1beb6b7fa16cbbf083638f2a5d8347ce597c628050ae2f330910916`.
- Every-attempt audit `tmp/t109-completion-source-review-20261012-v1.json`,
  SHA256 `cd9c2f3d03a9632e6911c1c26380df8cd21f8efa50cbf9c2966e77b1a43b684f`.
- Audit rebuilt catalogs khớp raw input; full schema/server acceptance đồng nhất
  trên output đã thấy; frozen source/config/gold/canonical/history pins nguyên.
- Agent audit selected excerpts + canonical visual review đã pin trước, không
  là human gold approval hoặc lần xem PDF mới. Chi phí dollar chưa tổng hợp;
  không gán UNKNOWN thành0. Không lưu headers/settings/key vào raw call artifacts.

Ignored runner/audit chỉ orchestration public package APIs, không business logic
pháp luật. Không commit/push, không xóa hoặc ghi đè dirty changes ngoài task.
