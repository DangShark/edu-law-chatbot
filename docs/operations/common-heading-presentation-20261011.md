# T110D — Common canonical heading presentation

11/10/2026. **IMPLEMENTATION_OFFLINE_COMPLETE; HEADER_POLICY_USER_APPROVED.**
Full protocol/live/provider readiness/human gold/judge calibration còn mở.
[ADR-0064](../decisions/0064-common-canonical-heading-presentation.md),
[protocol v3](../evaluation/empiriolabs-development-protocol-v3.md).

## Thay đổi đã triển khai

`common_evidence_presentation.py` giữ policy thuần, chỉ thêm source fragment
heading đầu của đúng Điều vào selected evidence nếu thiếu. Không lấy body của
article/khoản/điểm, không có case IDs/gold/question inputs. Không tự suy đoán
heading khi source không có ranh giới fragment; sai ownership/địa chỉ fail closed.

`AdaptiveWorkflow.run(..., evidence_presentation=...)` là callback opt-in, chỉ
runner common truyền. Nó chạy sau retrieval/escalation/selection, trước grounded
clarification và generation. Cả4methods dùng cùng instance policy/cap36000bytes;
default API/web không truyền callback, không đổi retrieval/router/decoding.
Cap tính cả heading; giữ whole units/thứ tự, không backfill, không mid-text cut.

`CanonicalChunkBridge.metric_units(..., texts=...)` chỉ nhận đúng text được
policy tạo từ hit đã pin; IDs/rank/parts vẫn native. Scorer không thay đổi;
header hoặc metadata đơn lẻ không chứng minh body/full article. Không thêm
covered IDs để mặc nhiên credit. Metric context, snapshots, PRE/POST và judge
inputs dùng text thực đã gửi generator/verifier.

Runner giữ `rawBaselineContext`, `rawSelectedContext`, `rawMetricContext` riêng,
cùng presentation receipt (hash/cap/bytes/unit counts). Đây là heading-only
source expansion ở prompt, không phải text đã dùng embedding hay baseline
unmodified-generator comparison. Header lặp giữa units tăng overhead, có thể
ảnh hưởng fragment concatenation/byte selection; không hứa metrics không đổi.

## Audit nguồn toàn kho, không chạy retrieval hoặc LLM

Dùng chính visibility helper của scorer2.2, tính visible set một lần trên toàn
kho mỗi catalog rồi kiểm support alternatives của268grounded development.
Không top5/36000, không selection theo gold runtime; đây không là retrieval
Recall@5/final-context recall thực tế hay legal review.

| Catalog | Units | Units thêm heading | Raw bytes | Presented bytes | Cases thiếu support sau presentation |
|---|---:|---:|---:|---:|---:|
| Native store B1/B2/B3 | 512 | 423 | 393717 | 417549 | 0/268 |
| Adaptive article catalog | 164 | 0 | 384587 | 384587 | 0/268 |
| BookRAG canonical family catalog | 726 | 562 | 383853 | 415312 | 0/268 |

Native raw store trên dataset **sau sửa pilot-005** còn thiếu full-node visibility
của pilot-001/009; presentation giải quyết missing heading fragments. Các con
số 1/45 hoặc3/268 ở auditv2 dùng source hash cũ, giữ nguyên lịch sử, không relabel.
Family catalog không phải grouped context thật của mỗi query. Không suy ra
score100%, legal correctness hoặc Adaptive vượt baseline từ bảng trên.

## Freeze/integrity

Snapshot mới: `tmp/t110/protocol-v3`, loader PASS. Giữ đúng IDs/families và
denominators v1/v2:50cases/50families/45grounded/5non-grounded. Không bỏ câu.
Sample bytes đổi vì candidate pilot-005 đã sửa, không giấu drift nguồn.

- Dataset SHA-256: `ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`.
- Sample SHA-256: `3dc93dd7079490397c220c248deef137b78265c7ad3159d9094501523526d7fb`.
- Policy source SHA-256: `5ced7a624a878f14e541197bf473fa90ecc1d57e395dda8bda66e68f63313cb4`.
- Scorer SHA-256 giữ nguyên: `d514c5753073b41b8ef1aa21d51337bf69b118c6b6a3e6ac57df80676b29df0d`.
- Protocol SHA-256: `b4921396c8a113ee6db5336c1140ff9dbafe45edddbbee566b5bab0fd434fe41`.
- Lock manifest SHA-256: `246110cb805c557f049ec734356fcbf784a2d85947272ab11d9295098613bc67`.

16protected files giữ byte/hash: v1/v2 tám files,3PDFs,Tree,Graphv4.2/v5,
Mappingv4.2/v5. Native57fileHashes đối chiếu inventoryv1 không drift. Bundle
loader kiểm serving artifacts/source PDF hashes PASS, không nạp encoder/model.
Không sửa dataset thêm trong T110D, index, external checkout, credential hoặc
lịch sử scores. Worktree có thay đổi trước lượt này; không commit/revert chúng.

## Verification/review

- Lát A policy test RED7FAIL→GREEN7PASS.
- Lát B fake4method parity RED2FAIL/6PASS→GREEN; cả Hybrid/Hierarchy route được
  kiểm cùng actual generation/verifier messages và metric text.
- Focused cuối **51PASS**; root **1447PASS**, một Starlette/httpx deprecation warning.
- Ruff3packages PASS; strict mypy Python3.12 **182sourcefiles PASS**.
- Mutation bỏ việc thêm heading: **4FAIL/14PASS**, restore đúng policy source hash;
  focused51PASS sau restore. Không bỏ/hạ assertions hoặc scorer threshold.
- Loader v3 kiểm lại sau restore PASS; inject policy-hash drift trong isolated
  process bị từ chối trước provider setup. Formatcheck3file mới/sửa PASS.
- Whitespace check các tracked task/spec/status/layout/engine/rag README PASS;
  eval README còn dòng trống cuối file đã có trước lượt này, không tự dọn thay đổi
  ngoài scope. Không coi toàn dirty worktree là clean hoặc sẵn sàng commit.
- Đã kiểm wrong document/article, no fragments, heading-only thiếu body, idempotence,
  exact byte boundary, native split IDs, budget-drop no-credit và callback không
  tồn tại sang production invocation kế tiếp.

Review5axes: policy source-bound/no arbitrary path, không thêm dependency/network,
không copy legal body; optional hook giữ package dependency một chiều và defaults;
raw/final/metric kiểm parity; work chỉ trong current slice. Không có known
blocking failure trong offline suites. Test/mock/availability không xác nhận
độ chính xác pháp lý hoặc provider live.

Tiếp theo: duyệt các phần budget/unit/statistics còn lại của v3, hoàn tất T109
role/dev/web receipts và T116 calibration theo plan trước comparison trả phí.
Không tự dùng operator flags reviewed/live hoặc mở T117 từ việc freeze thành công.
