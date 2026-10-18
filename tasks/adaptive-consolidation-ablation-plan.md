# Task plan — Củng cố thống nhất và đo đóng góp Adaptive

Ngày14/10/2026. Hướng/mốc được user duyệt, [ADR0086](../docs/decisions/0086-consolidation-before-branch-ablation.md).

**Cập nhật hiện hành14/10:** D/A đãcomplete; T113E đã CLOSED_FAILED/OFF. T113F
hoãn, không chuyển sang ruleengine hai chủ đề. T121B0 objective audit đã xong;
[bằng chứng/chuỗi tiếp](../docs/operations/adaptive-objective-alignment-20261014.md).
T121B1 chọn tối đa một can thiệp tổng quát có đối chứng; sau contractapproval
mới prototype/kiểm thử/newprotocol/pairedmeasure/giữ-bỏ. Không tự thêm features,
resumebatch hoặc suy shared improvement là Adaptive superiority. Plan/todo đứng
trên các checkpoint lịch sử bên dưới khi xác định bước tiếp theo.

Task index/states chính: [todo](todo.md); thứ tự hiện hành: [plan](plan.md#milestone-consolidation).
T113D1–D4 COMPLETE_VERIFIED_OFFLINE14/10;
[receipt](../docs/operations/t113d-consolidation-20261014.md). T121A1 protocol/
caps đã được duyệt theo ADR0087; A2 COMPLETE_VERIFIED_OFFLINE/freeze374inputs,
source snapshot552files. **A3/A4 COMPLETE_DIAGNOSTIC:**smoke8/39Qwen,
development200/1115Qwen/53ERROR;judge360stages/82DeepSeekcallsCOMPLETE.
[Báo cáo/disposition](../docs/operations/t121a-branch-contribution-20261014.md).
Không demonstratedsuperiority; câu "T113E chỉ đề xuất" ở checkpoint A4 đã được
supersede bởi FAILED disposition phía trên; không autoimplementation/live mới.

## Mục tiêu và ranh giới

Giữ Hybrid + Hierarchy/BookRAG + LLM router. Tạm dừng mở rộng tính năng để xác
định hai nhánh có bổ sung nhau và router có khai thác được lợi thế đó không.
Không dùng số task/test PASS làm bằng chứng tăng retrieval/answer quality.

Giữ Qwen4B EmpirioLabs cho query-time, official DeepSeek cho judge/temp0; cùng
AITeamVN, corpus/index và gold300 user-approved. Không fine-tune/ACD/Modal, không
rebuild graph, thêm reranker/reviewer hoặc tự đổi semantic prompts. Shared fixes
áp dụng công bằng cho các phương pháp; không mở lại T111/duyệt300 từ đầu.

T117/C2 và T113C giữ kết quả/lỗi/receipt lịch sử. Mốc mới là S1/ablation profile
mới, không chạy source mới dưới old freeze, không so hai batch khác điều kiện để
gọi là causal gain. T109/T116quality OPEN; không bắt chúng PASS để chuẩn bị
diagnostic, cũng không đổi tolerance/calibration hoặc gọi judge đã được xác nhận.

## Trình tự và timebox

1. T113D1 → D2 → D3 → D4: một đợt consolidation, dự kiến1–2ngày làm việc.
2. T121A1 → A2: protocol và harness ablation, dự kiến2ngày; có thể chuẩn bị
   inventory A1 trong D4 nhưng không freeze/run trước khi D4 đạt.
3. T121A3 → A4: smoke/batch mới sau gate/quyền đầy đủ và report, dự kiến3–6ngày.

Tổng ước lượng7–10ngày, không cam kết thời gian inference/điểm số. Sau2ngày phải
review scope/blocker nếu D4 chưa đạt; không kéo dài vô hạn để làm hoàn hảo mọi
thử nghiệm. Các slice dưới đây là checkpoint nội bộ, không xin “tiếp tục”.

<a id="t113d--consolidation-ready-chưa-implementation"></a>
## T113D — Consolidation (COMPLETE_VERIFIED_OFFLINE)

### T113D1 — Chốt một contract và danh sách consumer

**COMPLETE_CONTRACT14/10.** [Shared source/reference contract](../docs/specs/t113d1-shared-source-boundary-v1.md)
chốt bounded IDs, ownership/doc/page, visible frames, literal quote và typed error
adapters. Driver synthetic đã chạy lại khớp receipt:11source cases/4literal controls/
4ID consumers/1public workflow/2API requests;0real provider calls. 224source và
protected-input hashes không đổi. Receipt ignored:
`tmp/consolidation/t113d1-20261014/verification.json`. Đây là reproduction của
code trước fix, không phải regression GREEN hoặc legal quality. D2 READY;
T113D tổng thể vẫnOPEN, D2–D4 chưa thực hiện.

- **Depends:** review đã tái hiện, T113C COMPLETE_OFFLINE; S,2–3files.
- **Acceptance:** lập ma trận clarification/generation/verifier/arithmetic/repair/
  API về source IDs, node ownership, document/page, visible text/fragments và error
  handling; chốt policy khác nhau có chủ ý với sai lệch cần sửa, giữ legal guards.
- **Acceptance:** định nghĩa source/page contract dùng chung, gồm article aggregate,
  covered child, clipped excerpt và heading; không chỉ kiểm start page. Canonical
  fragments có thể rời nhau: không nhầm excerpt không liên tục với thêm căn cứ;
  không mở rộng nguồn chưa truy xuất hoặc bỏ số/phủ định để dễ qua gate.
- **Verify:** V-DOC/source-code call-site cross-check, synthetic reproduction cho
  cả chấp nhận/từ chối chéo. **Files:** contract doc mới theo task, plan/todo.

### T113D2 — Đồng nhất source binding xuyên pipeline

**VERIFIED14/10:** shared owner+primary/secondary provenance; source matrix78PASS,
literal whitespace/clipped/heading/family positives, fabricated/missing/end-page
negatives; no semantic quality claim. Xem receipt D4.

- **Depends:** D1; M,≤5implementation/testfiles mỗi slice.
- **Acceptance:** source validator ở module sở hữu được tái dùng cho requirement/
  release và generation citable-source/reference/verifier; exception có chủ ý
  ghi rõ, không còn hai guard trái nhau cho cùng loại source binding.
- **Acceptance:** RED→GREEN cho wrong doc/node/sibling/page-end, heading/clipped
  excerpt và fragment positives; fake full-run cho Hybrid/Hierarchy/common workflow
  giữ đúng sources, không lấy snippet ngoài context để cứu claim. Quote PASS vẫn
  không là semantic entailment; source sai phải bị chặn, không nới quality gate.
- **Verify:** focused source/grounded/verification/shared-contract tests, mutation
  ownership; full regression ở D4. **Files:** source_witness/grounded/verification
  và source-contract tests; không chạm graph/index/model.

### T113D3 — Đồng nhất bounded IDs và typed failures

**VERIFIED14/10:**5integer sites dùng chung bounded index, source reason qua
adapter, two-branch REST/SSE controlled ERROR. Ownership fail-fast hiện hành giữ,
malformed ID schema correction≤2; không silent skip hoặc tăng repair budget.

- **Depends:** D2 contract; M,≤5files mỗi slice.
- **Acceptance:** inventory mọi phép chuyển evidence/citation ID tại generation,
  verification, calculation và clarification; malformed/absent/oversized IDs không
  thoát thành uncaught ValueError/IndexError hoặc leak raw output.
- **Acceptance:** shared typed handling giữ public response union, max attempts/
  repair policy hiện hành; synthetic invalid IDs qua workflow/API/SSE có error
  được kiểm soát và trace an toàn. Không broad catch để biến source sai thành PASS.
- **Verify:** RED→GREEN boundary/full-run tests hai nhánh và common workflow,
  request/source API errors parity. **Files:** validator owner, consumers theo
  slice và workflow/query_api tests; không thêm public enum nếu không cần thiết.

### T113D4 — Nghiệm thu kỹ thuật, docs/defaults và snapshot tái lập

**VERIFIED14/10:** root2468PASS/Ruff/mypy215PASS; mutation caught; protected7inputs/
3canonicalPDF hashes nguyên; sourceZIP545files/219untracked, isolated importPASS.
Đây là checkpoint trước A2; test A2 RED mới có hồ sơ riêng, root chạy lại sau A2.

- **Depends:** D2/D3; từng slice M, không gom refactor không liên quan.
- **Acceptance:** audit entrypoint/factory/default/flags; runtime chuẩn/common
  profile đồng nhất có chủ ý, legacy chỉ offline. Docs hiện hành không mô tả BOTH
  thường trực, one-repair cũ hoặc renderer khác code; chọn theo ADR được duyệt,
  không sửa lịch sử để tạo nhất quán giả. Không tự bật flags đang OFF.
- **Acceptance:** focused/root/Ruff/mypy/API contract tests đạt, kiểm old archived
  inputs/raw/labels nguyên. Inventory tracked/untracked runtime dependencies và
  tạo snapshot/hash manifest tái lập trước ablation; không gọi checkout HEAD là
  tái lập nếu thiếu untracked modules, không tự stage/commit/push hoặc xóa chúng.
- **Verify:** V-DOC + các lệnh bên dưới + mutation + snapshot replay/import
  check không credential/network. **Files:** docs/spec/README/status và receipt
  ignored trong `tmp/`; artifact/hash manifest không chứa `.env`/model cache.

**Gate D4:** một technical profile đo được, không tuyên bố zero errors cho mọi
input/model hoặc legal quality PASS. Không triển khai hypothesis mới trước phép đo.

<a id="t121a--phân-rã-đóng-góp-planned-phụ-thuộc-d4"></a>
## T121A — Phân rã đóng góp (COMPLETE_DIAGNOSTIC)

### T121A1 — Protocol ablation và inventory

**COMPLETE_APPROVED14/10:** [protocol](../docs/evaluation/branch-contribution-protocol-v1.md),
[ADR0087](../docs/decisions/0087-branch-contribution-live-protocol.md). Smoke8≤256,
development200≤6400Qwen,judge≤720; newfreeze trước live, không capcarry/reset.

- **Depends:** D4 để freeze, inventory có thể chuẩn bị trước; M,≤5files.
- **Acceptance:** bốn variants phân biệt rõ: N native Hybrid baseline; H forced
  internal Hybrid; T forced Hierarchy/BookRAG; A actual Adaptive LLM router.
  Không đổi N thành H hoặc Graph baseline thành T. Forced variants vẫn chạy
  shared clarification/generation/verifier, không dùng retrieval-only bypass.
- **Acceptance:** chốt nguồn sample/family/order, profile/context/decoding và
  statistics/attempt budget/stops/review trước live; reused-data exposure rõ.
  Proposed starting point: frozen development50 của T117 (45grounded/5behavior),
  same36.000bytes, common DEEP non-thinking/16384output; không coi các tham số mới
  hoặc cap số học chưa chốt là quyền đã cấp. Không sửa nội dung gold hoặc chọn
  sample có lợi cho Adaptive; user không cần duyệt lại300câu.
- **Verify:** V-DOC manifest design + inventory current code/interfaces, preflight
  quyền còn thiếu. **Files:** protocol mới ở docs/evaluation, task/plan updates.

### T121A2 — Harness đúng đối chứng và offline freeze

**COMPLETE_VERIFIED_OFFLINE14/10:** independent RED tests rồi113focusedPASS/Ruff packagesPASS/
mypy240sourcePASS, root2582PASS/1existingwarning; đã sửa review judge seal/replay và Adaptive
unknown diagnostics trước freeze. Không thay chất lượng gate/scorer.
real common workflow intervention tests chứng minh H/T không fallback, N không
biến thành H và mọi method giữ cùng generation/verifier. Freeze inventory bao
gồm untracked source và chặn symlink thư mục/file, không đọc private env.

- **Depends:** A1; M≤5files/slice, tái dùng package APIs hiện có.
- **Acceptance:** cùng shared analysis/answer profile cho N/H/T/A; chỉ retrieval
  intervention khác. Forced full-run không fallback nhánh khác; A giữ router/
  escalation production và ghi initial/final route để tách ảnh hưởng. Nếu route
  reason cũng tác động answer policy thì pin cùng reasoning mode và báo adaptation.
  Nếu tái dùng analysis đã khóa để cô lập retrieval, báo controlled ablation,
  không gọi fresh end-to-end; nếu chạy độc lập phải lưu analysis mỗi condition.
- **Acceptance:** case/method/order/caps/stage journal/timeout/dedupe/error/NOT_RUN
  parity tests; shared nguồn/prompt/model không drift. Pin context thực sự vào
  generation, gồm citableSources/fragment semantics; không chỉ đo top-level text.
- **Verify:** V-E + V-L + fake-provider two-branch/common integration, reservation
  và fail-closed freeze tests. **Files:** eval harness/CLI mỏng/tests/manifest.
  Judge completeness cần cả PRE/POST; audit saved input identity và raw response
  replay, source/reservation/seal trước report. Thiếu score giữ unknown/null.

### T121A3 — Smoke rồi phép đo paired mới

**COMPLETE_DIAGNOSTIC14/10:** freezeSHA`b3abbc5ff7f4eeca6f12ac6edb264d5cf922d05b17dd1cdd4358fface91b3668`;
smoke8/39Qwen,development200/1115Qwen/53ERROR,judge360/82DeepSeekCOMPLETE,
seal/source/identity/raw-response replayPASS. Không có reset/retry/drift.

- **Depends:** D4/A2 + protocol/caps/stops mới được chốt; đã thực hiện theo ADR0087.
- **Acceptance:** gate smoke là parity/infra/source/trace/schema, không yêu cầu
  Adaptive thắng; chạy paired matrix mới sau gate, no case retry/best-of/cap reset.
  Technical fatal dừng theo protocol; semantic/output outcomes được giữ trong
  mẫu số theo disposition chốt trước, không bỏ lỗi để có điểm đẹp.
- **Acceptance:** lưu selected/presented/final evidence, initial draft/final answer,
  route/clarification/verifier/repair, provider calls/tokens/time và status mọi slot;
  judge chỉ chấm saved outputs, exact-input dedupe, same DeepSeek profile/temp0.
- **Verify:** completeness/hash/source/counter audit và saved replay. **Files:**
  new ignored artifact directory + docs/operations receipt, không sửa old runs.

### T121A4 — Báo cáo đóng góp và quyết định tiếp/pivot/stop

**COMPLETE_DIAGNOSTIC14/10:** summary/final-audit immutable dưới tmp/t121a;
source audit24randompairs +targeted riêng;10protectedhashes nguyên. N/H/T/A
StrictPOST20/21/14/19trên45; mọi adjustedCI chứa/chạm0. H/Tpost14both,7Honly,
0Tonly,24neither; oracle21vsA19chỉposthoc. Quyết định: chưa có lợi thế Adaptive,
không redesign router/graph lúc này; mộtT113Esharedanswerability/scopePROPOSED.

- **Depends:** A3 settled hoặc explicit incomplete disposition; M≤5files/slice.
- **Acceptance:** primary giữ Recall@5 và Strict POST(Citation∧Reasoning∧Conclusion),
  không bỏ workflow errors; secondary MRR/context recall/PRE/behavior/cost/time.
  Tách presented-before-gate và final-after-gate; same@5 không là same byte/unit.
  Chốt contrasts/CI/multiple comparisons trong A1, không chọn sau khi thấy điểm.
- **Acceptance:** phân loại H/T cùng đúng, chỉ H đúng, chỉ T đúng, cả hai thất bại;
  router chọn/bỏ lỡ cơ hội và shared pipeline losses. Post-hoc best-of chỉ là
  diagnostic upper bound, không policy thật, không kỳ vọng chắc chắn đạt được.
  Với judge provisional, rà các disagreements quan trọng theo quyền/provenance
  riêng; không coi judge/verifier PASS là legal gold hoặc calibration thành công.
- **Verify:** reproduce aggregate/paired family analysis từ saved rows, không
  cherry-pick. **Files:** report, task/plan/status và artifact pointers.

## Quyết định sau ablation — không tự mở thêm vòng tuning

| Bằng chứng | Disposition |
|---|---|
| H/T bổ sung rõ nhưng A bỏ lỡ | Đề xuất một hypothesis router T120 có controls |
| Candidate đúng nhưng chọn/xếp evidence kém | Đề xuất một hypothesis packing/selection T118 |
| Thiếu candidate có nguồn chứng minh | Xem T119; không mặc định rebuild graph |
| H/T cùng có nguồn nhưng cùng trả lời sai | Đề xuất shared-answer experiment, áp dụng cả baseline |
| Không có dư địa bổ sung hoặc data không đủ phân biệt | Báo no demonstrated gain/inconclusive; không prompt sweep ép thắng |

Tối đa một hypothesis được chọn sau report; cần contract/gate trước implementation
thay đổi phương pháp. Không hứa Adaptive thắng hoặc giữ nghiên cứu vô thời hạn.
Ablation4variants không thay final Dense/Hybrid/Graph/Adaptive của T122–124. Không
gọi kết quả reused50 là held-out; final độc lập cần protocol/tập xác nhận riêng.

### Disposition thực tế sau A4 — T113E PROPOSED, chưa triển khai

52/53ERRORởclarification_grounding và source audits cho thấy decisive negative,
hỏi quy tắc vs quyết định cá nhân, loại slot và obligation scope chưa ổn định.
Giữ hai nhánh/router; chưa mở T118packing/T119retrieval/T120router.

Một hypothesis duy nhất: **các bước dùng chung cùng bản đồ ý hỏi/answerability
và phạm vi căn cứ cần thiết**, thay vì mỗi bước tự mở rộng điều kiện. Thiết kế
contract/controls để phân biệt câu hỏi nguyên tắc, thiếu dữ kiện thật và điều
kiện bắt buộc đã bị vi phạm; không dùng case IDs/gold answer vào runtime.
Đây là proposal, không là permission thay nhiều prompts/gates hoặc bỏ literal/
ownership/caller-fact validation. Giữ profile cùng baseline, experimentalOFF.

Trước code/live cần duyệt contract và bounds/go-no-go mới; fixed-context controls
và đối chứng khác câu minh họa; source-reviewed outcome, clarification precision,
scope errors, PRE/POST changes cùng token/time và errors đủ mẫu số. Không tận
dụng remainingbudget hoặc sửa freezes T117/T121A; fail thì dừng hypothesis,
không tuning vô hạn. T109/T116quality vàfinal T121B–T124vẫnOPEN.

## Verification commands và bàn giao

Focused tests chọn theo slice đang sửa, không invent test/module/CLI chưa tồn tại.
Các lệnh hiện có cho nghiệm thu D4 (basetemp mới ở mỗi lần):

```powershell
uv run --locked --offline pytest -q -p no:cacheprovider --basetemp=tmp/consolidation/pytest-new
uv run --locked --offline ruff check packages
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
git diff --check
```

Tạo parent tmp bằng thao tác an toàn nếu cần; không xóa basetemp/artefact của run
cũ. Lập hồ sơ hiện tại chỉ V-DOC/link/state/diff check, không chạy lại root để
ghi số PASS mới khi chưa có code change. Runtime test counts2.376 là lịch sử audit.

Mốc bàn giao gồm consolidation receipt + freeze/manifest + paired rows/report +
quyết định dựa trên bằng chứng (hoặc blocker/disposition rõ khi không thể đo).
Plan/todo cập nhật ngay mỗi bug/version/proposal; trạng thái IMPLEMENTED, VERIFIED,
MEASURED và PROMOTED không thay thế nhau. Không kết thúc chỉ vì xong helper/test.
