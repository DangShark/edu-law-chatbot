# T113D — Shared source/ID/error consolidation

14/10/2026. **COMPLETE_VERIFIED_OFFLINE.** Không đo legal accuracy hoặc promote
quality. Giữ Hybrid + Hierarchy + LLM router, provider/model/index/gold/scorer.

## Thay đổi đã kiểm

- `workflow/source_witness.py` sở hữu bounded ASCII evidence index và source frame.
  Clarification/generation/verifier/arithmetic dùng chung; không còn5sites tự
  chuyển integer. Kiểm claim references lẫn Citation trước arithmetic.
- Canonical node identity/document/pages thống nhất. Primary clipped/family/
  canonical heading được nhận khi text trace về own/selected covered canonical
  spans; mọi phần body không trace được bị chặn, kể cả trộn dòng thật và dòng bịa.
  Fragments ghép bằng space/newline được xử lý cùng whitespace-only policy.
- Secondary phải hiện full excerpt hoặc mọi nonblank fragments trong chính item;
  source thiếu/hidden/end-page ngoài item không được quảng bá trong prompt/schema
  hoặc được verifier cứu bằng semantic PASS. Primary verifier không mở rộng sang
  unselected canonical body. Literal quote vẫn contiguous/presented+own canonical.
- Malformed/out-of-range label dùng bounded schema correction≤2; generation
  ownership/page/visibility violations giữ fail-fast `INVALID_ENVELOPE` như trước.
  Verifier deterministic FAIL trước semantic call; arithmetic không skip invalid
  ID. REST503/provider output error và SSE200/error+done, không uncaught ValueError.
- Safe SOURCE_BINDING reason/path/hash giữ qua provider adapter; không raw ID,
  quote hoặc credential trong public error/log. Không catch-all mới để biến sai
  nguồn thành PASS, không tăng repair/transport budgets.

Đã sửa fixtures cũ để có canonical metadata/visible text đúng contract, giữ các
assertions về arithmetic, semantic rejection, coverage, rendered answer/call order.
Các fixture E1+empty evidence nay có một neutral source không số. Không thay câu
gold/reference hoặc scorer. Contract B6 làm rõ correction-vs-fail-fast; D1 receipt
giữ hash bản trước clarification, không giả rằng contract hiện tại chưa từng đổi.

## Verification

- Independent RED source matrix18fail/44pass; ID9fail/1pass; primary provenance
  follow-up6fail/68pass; collapsed-fragment layout2fail/4pass. Sau sửa source matrix
  78cases và focused clarification/ID/API130PASS.
- Root **2468PASS**,1Starlette/httpx deprecation warning có sẵn; Ruff packagesPASS;
  mypy215source filesPASS. Root count ở checkpoint D4, trước test/module T121A mới;
  root sẽ chạy lại sau A2, không giấu test A2 đang RED trong con số này.
- Ownership mutation bỏ identity guard trong memory làm4cross-consumer tests FAIL
  đúng dự kiến; source filesystem không bị sửa trong mutation.
- `bookrag-verify`:1513tree nodes/1475provisions/3667graph nodes/2726semantic edges.
- Chỉ5production files thay so snapshot D1;7protected inputs giữ SHA256, gồm
  gold300, active Tree/manifest và T117 archive/raw/audit. Ba canonical PDF hashes
  khớp bundle; Clean Tree hiện hành khớp active citation Tree.
- Snapshot `tmp/consolidation/t113d-final-20261014/authored-source.zip`:545files,
  219untracked, allentry hashes verified. Isolated extract/import rag/eval/API
  PASS, không provider env/network. Không stage/commit/push. Bao gồm untracked
  runtime dependencies thay vì coi HEAD là toàn bộ phiên bản đang chạy.

Receipt: `tmp/consolidation/t113d-final-20261014/verification.json`.
Source ZIP SHA256: `0e0b8f4b7e3b4a198b5a03c3fdbb334c94072ceb53091d4fc0288677934efde1`.
Model weights/index binary assets vẫn là external pinned dependencies, không
nhét vào source ZIP. Test A2 `test_branch_ablation.py` đang RED thuộc bước sau,
không nằm trong snapshot D4. Receipt nói rõ scope, không dùng số D4 để báo A2PASS.

README hiện hành đã bỏ hướng dẫn Modal READY cũ và chỉ EmpirioLabs đang dùng;
legacy private-host factory chỉ active khi chọn QWEN_REMOTE có chủ ý. Research
flags/rerank/support vẫn OFF; giới hạn2schema attempts/2answer repairs giữ.

## Chuyển bước

D2/D3/D4 kỹ thuật đã đạt. T121A protocol/budgets user duyệt theo ADR0087;
tiếp tục A1/A2 harness/parity/freeze mới rồi smoke/development/judge/report trong
cap riêng. Không chạy runtime mới dưới freeze T117 hoặc gọi kỹ thuật PASS là
legal accuracy/superiority. Deterministic provenance cũng không chứng minh mọi
assembly bảo toàn toàn bộ ngữ nghĩa hoặc LLM áp dụng đúng điều kiện/ngoại lệ.
