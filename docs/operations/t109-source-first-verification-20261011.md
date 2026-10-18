# T109G — source-first verification; chưa đạt readiness

Bắt đầu11/10/2026; báo cáo cập nhật12/10/2026 (Asia/Saigon). Tên artifact giữ
ngày11/10 theo frozen run, không đổi tên hoặc sửa lịch sử. **G1/G2 đã triển khai và kiểm; G3 diagnostic complete nhưng
gate NOT_PASSED; G4 full workflow/web/SSE chưa chạy. T109/C1 vẫn mở.** Không
đổi default web, corpus, encoder/index, Tree/Graph/Mapping, gold/scorer/judge,
thinking, Modal, fine-tune hoặc ACD. [Contract ADR-0072](../decisions/0072-source-first-reasoned-local-verification.md).

## Phân tích → plan → todo → thực hiện

T109E/F đã cho thấy đủ nguồn không bảo đảm local reviewer đọc đúng phạm vi,
ngưỡng hoặc tiền đề. Holistic audit tìm ngoại lệ nhưng không được cứu local
FAIL. Lát này tách thứ tự đọc nguồn khỏi đánh giá claim; không hardcode câu,
candidate ID, điểm chữ, GPA hay điều khoản vào runtime/prompt.

1. G1: source-first Python opt-in; schema/order/flag reasons, nguồn riêng từng
   claim, bounded corrections/private feedback và legacy controls bằng RED.
2. G2: nối cùng policy vào FAST/DEEP và native baseline workflows, giữ retrieval
   riêng và tuple `answer_contract_profile` cũ. Không có env switch/promotion.
3. G3: freeze cùng7fixed-context controls trước API; đo fresh local reviews và
   holistic audit, không replay locals như T109F. Giữ lỗi và NOT_RUN khi dừng.
4. G4: chỉ sau G3 đạt mới full workflows và web/SSE; không dùng receipt cũ để
   chứng nhận code/policy mới hoặc lấy schema PASS thay semantic readiness.

## Code và contract đã thực hiện

- `workflow/verification.py`: opt-in `source_first_rule_review=True` cần
  isolated server-owned rule review. Input cited sources trước claim; schema
  đọc source requirement → claim requirement → application → verdict.
- `checkReasons` đủ ba keys: flag true cần null, false cần lý do1–80ký tự;
  application tối đa300ký tự. Ghép lý do FAIL vào private feedback, không đổi
  verdicts hoặc coi lý do/tóm tắt model là quote/proof đã kiểm chứng.
- Quan hệ flag/reason có trong transmitted JSON Schema và server validation.
  Effective schema gồm own-source enums/one-claim bounds được đưa vào initial
  system instructions và giữ qua correction. Không đổi parser/attempt cap.
- `AdaptiveWorkflow.source_first_rule_review` read-only, cả FAST/DEEP kế thừa.
  `build_workflow_runtime(..., development_source_first_review=True)` cần
  `development_source_review=True`, reject trước providers/artifacts nếu thiếu.
  Native common workflows dùng cùng policy, không đổi B1/B2/B3 retrieval.

## Verification offline

Independent synthetic RED đầu:22FAIL/1PASS. G2 wiring RED8FAIL/29PASS. Wire-schema
RED6FAIL/31PASS; explicit effective-schema RED2FAIL/38PASS. Không xóa/skip test,
giảm validator bounds hoặc đổi expectation sau khi xem live để làm xanh.

Final focused **107PASS**, root **1830PASS/1warning,102,66s**; Ruff PASS;
strict mypy PASS186source files. Warning là Starlette/httpx deprecation hiện có.
Mutation in-memory tắt source-first:8FAIL/15PASS; bỏ schema cross-field relation:
6FAIL/31PASS. Production trên disk không bị mutate; restored tests/root PASS.
Review correctness/security/parity/bounds: không secret/prompt trong public
response, input/reasons không tin cậy, không verdict override hoặc new retry loop.

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_source_first_rule_review.py packages/rag_engine/tests/workflow/test_failed_local_holistic_audit.py packages/rag_engine/tests/workflow/test_isolated_rule_verification.py packages/rag_engine/tests/workflow/test_runtime.py packages/eval_harness/tests/test_common_answer_contracts.py -q -p no:cacheprovider
uv run --locked --offline pytest -q -p no:cacheprovider --basetemp tmp/t109g-root-visible-schema
uv run --locked --offline ruff check packages/rag_engine packages/eval_harness
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
```

## Live — không bỏ lần lỗi, không retry toàn case

Qwen3.5-4B/EmpirioLabs, temperature0/thinkingOFF/web searchOFF. Cùng7inputs,
không expected labels/gold answer trong prompt; chỉ question/context/draft và
canonical selected evidence. Source review trực quan PDF2010p27,2014p20,
2022p20/p50; exact whole evidence text kiểm bằng raw `resolve_group` theo
`covered_node_ids`, citation/verifier dùng resolver production. Đây là agent
source review, không phê duyệt gold của người biên soạn.

| Phiên mới, inputs giữ nguyên | Calls | Tokens | Provider latency | Kết quả |
|---|---:|---:|---:|---|
| v1 — source-first + server flag/reason validation | 2 | 3213 | 7,318s | Dừng vì true flags nhưng reasons không null; wire schema chưa mô tả quan hệ |
| v2 — đồng nhất wire schema/server invariant | 2 | 3105 | 5,769s | Dừng vì malformed envelope rồi field bounds; request schema không bảo đảm output tuân thủ |
| v3 — effective schema visible trong prompt | 8 | 28095 | 20,764s | Lookup PASS, bỏ ngoại lệ FAIL đúng; ca tiếp output failure, dừng |

Tổng **12calls/34413tokens/33,852s provider latency**, reasoning0;
0DeepSeek judge/0Modal calls. Provider latency không là latency end-to-end chatbot;
giá tiền chưa đo. Cả hai attempts lỗi của mỗi ca vẫn tính token/time. Cap đã
freeze: tổng ba phiên tối đa40, v3 tối đa36; không sử dụng phần dư để retry.

## Source audit v3 và gate

| Control | Kết quả công khai của verifier | Đối chiếu nguồn/stage |
|---|---|---|
| `positive-three-version-lookup` | PASS | Ba local replies giữ đúng D trở lên/2010, D/D+/2014–2022; flags hợp lệ; audit không đòi nguồn dư |
| `negative-uncited-exception` | FAIL | Holistic xác định E2/47(7) chưa được dùng; warning vào private feedback. Local riêng vẫn bỏ dữ kiện học lại, chưa là local reasoning PASS |
| `negative-mixed-rank-boundary` | PROVIDER_OUTPUT_ERROR | Hai outputs invalid: sourceRequirement vượt160, rồi reason vượt80. Raw review còn tự suy hạng ban đầu không có căn cứ và đổi bằng5% thành vượt5%; không có valid verdict/holistic audit |
| Bốn controls còn lại | NOT_RUN | Đúng5% riêng, đáp án đã sửa đủ tiền đề, có dẫn ngoại lệ nhưng bỏ qua, nguồn sai thuộc tính chưa được live kiểm |

Không tính output error thành negative-control PASS, không coi raw supported=true
là verdict đã publish, không lấy2/2ca hoàn tất làm accuracy. Source-first/schema
visibility có tiến triển hẹp nhưng **chưa chứng minh sửa ngưỡng/thiếu tiền đề,
repair, clarification, source nomination hoặc full workflow**. Không dùng các
historical replies/failures đã thấy làm held-out hoặc bằng chứng vượt baseline.

G3 NOT_PASSED; G4 SKIPPED_BY_GATE. Giữ opt-in OFF, không promote web/comparison,
không chạy T116/T117. Dừng prompt/schema tuning trong lượt này theo ADR-0072.

## Artifacts / provenance

Frozen inputs: `tmp/t109g-controls-input-20261011-v1.json`/v2/v3.
SHA256 tương ứng:
`112d79d65cbfe778fc82a880ce59b26ab6b7c5bbbbee6a203c6f782632fd3b79`,
`793d39a84348c5d9847deb9af447915be86df370e55685450be6d884d289cacf`,
`ea29ee390fc3217d3866269a58a024a9e0ecd8efe6c776a1a55c1aa6b7063b78`.
Ignored private requests/responses/journals: `tmp/t109g-controls-live-20261011-v*/`.
Summary SHA256 v1/v2/v3:
`a71b0088ebf22b101caa66e12be7b86312d02302757507c1fcb9bc98df3e41af`,
`c1a416536108be6575a74106c383146b9f90804b39f0df16df6b44595d90de8e`,
`ec510b6e5ae741cca2be034b072a690d6b5be8460b0d06e9bb6639e2509aa82a`.
Post-run source review `tmp/t109g-source-review-20261011-v1.json`, SHA256
`964a03b43344b3e6a0bc16859f708f580d95e298408ce77a0bd08836ee893dec`.

Pins của từng phiên intact lúc kết thúc; source pins lịch sử không được dùng
chứng nhận code phiên sau. Latest v3 pins gồm source/config/scorer, canonical
PDF/tree, gold và T109B plus historical inputs/summaries đều còn khớp. Gold300:
`ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`;
T109B summary `4ab923df4042cfe1794bac5f2772ef0f557866b16c6328657725d0c8b91a29bb`.
Không agent đọc/in/sửa `.env`; runner privately consumes credentials. Không
commit/push hoặc dọn thay đổi không liên quan.

## Bước tiếp theo — không tiếp tục thử prompt ngẫu nhiên

T109G3B cần thiết kế/test một lát **ràng buộc tiền đề theo nguồn** và contract
review nhỏ, dễ thực hiện hơn, trước live mới. Phải phân biệt quy tắc đổi hạng
với căn cứ xác định hạng đầu vào; model không được lấy kiến thức nhớ để lấp
tiền đề thiếu. Thử source-owned anchors/obligations trên missing-premise, sai
thuộc tính, ngoại lệ và dấu ngưỡng tổng quát; không hardcode pháp luật hoặc câu.
Giữ semantic/source/exception gates và private feedback, không tự cắt strings,
đổi false thành true hoặc dùng holistic PASS cứu local FAIL. Cần contract/ADR
trước code, independent RED, offline/public-API/parity/root, frozen controls
kể cả bốn NOT_RUN, source audit rồi mới quyết định G4. Source-scan và clarification
còn acceptance riêng; chưa có căn cứ hứa T109 hoặc Adaptive superiority PASS.
