# T109C3-A — Coverage bookkeeping và chẩn đoán selection

Ngày: 11/10/2026. Trạng thái: **A_IMPLEMENTED_AND_STAGE_CONFIRMED;
T109C3_READINESS_NOT_PASSED; DEFAULT_RUNTIME_UNCHANGED**.

## Phạm vi và contract

Theo yêu cầu tiếp tục T109C3, triển khai lát A của
[ADR-0065](../decisions/0065-server-owned-document-coverage-development.md).
`GroundedGenerator(..., server_owned_document_coverage=True)` dùng declaration
status/missingInformation, không giao LLM đánh số claimIndices. Server derive
links từ citation canonical đã resolve rồi kiểm consistency; không thêm citation
hoặc sửa nội dung. Derived links chỉ dùng validation, không persist vào draft.

Default False giữ contract cũ trong web/comparison. Không đổi `.env`, factory,
router, retrievers, budget, verifier/repair hoặc public API. Lỗi khai báo thiếu/
thừa văn bản, status không khớp citation, citation sai ownership và extra
claimIndices vẫn bị từ chối; không có fallback giữa hai contracts.

Phần này không chữa entailment, omission hoặc applicability. Không promote
bằng stage PASS; mọi methods phải dùng chung policy nếu promote sau controls.

## Tái hiện và kiểm offline

- Independent synthetic reproduction: 19FAIL/1PASS trước implementation;
  PASS ban đầu là default legacy. Không mạng hoặc gold trong unit tests.
- 42 focusedPASS sau implementation; sau review bổ sung exact derived links,
  duplicate references và diagnostic privacy: file mới có25tests, restored25PASS.
- Mutation bỏ phủ định `if not indices` → `if indices`:10FAIL/15PASS;
  restore SHA `2e8ac1551ddae3b75573916fe141a8180ddc7f1b71253b9af279810634c94689`.
- Independent scoped review không Critical/Required. Giữ public shape, provenance,
  exact question order, own-document citations, insufficient contradiction và
  bounded correction. Missing coverage vẫn FAIL ở verifier; không hạ gate.
- Root suite trước khi thêm5tests review:1543PASS/1warning; lượt cuối sau bổ sung
  **1548PASS/1warning trong131,81s**. Warning Starlette/httpx đã có từ trước.
- RuffPASS; mypyPASS185sourcefiles (`--python-version 3.12`).
- Scoped diff-checkPASS; source/input hashes sau live và sau mutation restore
  không drift. Không commit/push trong dirty worktree.

Lệnh kiểm:

```powershell
uv run --locked --offline pytest packages/rag_engine/tests/workflow/test_server_owned_document_coverage.py -q -p no:cacheprovider --basetemp tmp/t109c3-pytest-restored
uv run --locked --offline pytest -q -p no:cacheprovider --basetemp tmp/t109c3-pytest-final
uv run --locked --offline ruff check packages/rag_engine
uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
```

## Fixed-input EmpirioLabs stage confirmation

Inputs đã freeze trước implementation từ **first-generation** snapshots T109C v2.
Giữ question/context/evidence/questionParts/requested scope; không đưa gold,
reference answer, rubric hoặc expected label vào prompt. Không retrieval lại,
forced route, whole-case retry, verifier hay judge. Chỉ thay internal coverage
contract/prompt. Dùng Qwen3.5-4B/EmpirioLabs, temperature0/thinkingfalse/webfalse,
deep role output budget giữ16384tokens. Hai ca, tối đa4inference kể cả correction;
shared journal cap40 chỉ là backstop, wrapper và hai agent caps giới hạn thực tế4.

| Saved input | Generation calls | Tokens | Generation time | Structural outcome |
|---|---:|---:|---:|---|
| `pilot-008` — multiversion exclusions | 1 | 30946 | 15,106s | Accepted declarations/citations/sections |
| `general-improvement-lookup` | 1 | 32483 | 11,874s | Accepted declarations/citations/sections |

Tổng **2inference/63429tokens**, không correction; costUNKNOWN chưa có đơn giá
khóa. Đã giữ private raw messages/schema/output trong ignored tmp, không HTTP/
SSE/log/commit. Manifest pin code/input/dataset và old T109B summary; hash guardPASS.
Model revision vẫn UNKNOWN theo provider contract.

**Không đồng nghĩa đáp án đúng.** `pilot-008` vẫn kết luận sai sự thay đổi giữa
các phiên bản khi context thiếu Điều48/2010, Điều40/2014 và định nghĩa học phần
điều kiện. Lookup vẫn nói2022 D trở lên và dẫn Điều41(2)(b), là loại đạt không
phân mức P, không phải quy định đăng ký học cải thiện Điều21(5). Đây là cùng lớp
defect đã đối chiếu scan canonical page20 trong receipt T109C trước, và đã đọc
lại node/excerpt canonical hiện tại. Không gọi verifier trong lượt mới nên không
gọi kết quả mới này là verifier falsePASS; đây là **unverified draft defect**.

Riêng pilot-008, v2 cũ bị2attempt coverage rejection; stage mới1attempt accepted
trên cùng selected input. Đây là diagnostic một ca, không latency/cost benchmark
hoặc bằng chứng cải thiện pháp lý. Lookup generation cũ vốn đã1attempt accepted;
không tính các calls repair/verification của run cũ như generation baseline.

## B diagnostic — Đã xác định chính xác ranh giới mất nguồn

Replay saved ranked candidate IDs bằng nguyên article text từ Tree hiện tại
qua **public `select_hybrid_context`**, budget36000UTF-8bytes. Assert đồng nhất
toàn bộ selected node IDs/thứ tự/text với snapshot production; cả hai PASS.
Không embedding/search/LLM lại hoặc suy scores đã mất từ snapshot.

| Ca | Retrieved candidates | Selected | Text bytes |
|---|---:|---:|---:|
| pilot-008 | 81 | 9 | 35924 |
| improvement lookup | 88 | 11 | 35951 |

Các nguồn sau **đã được retrieval trả về nhưng bị loại ở byte-budget selection**:

| Ca | Nguồn | Rank trong document | Bytes | Selected |
|---|---|---:|---:|---|
| pilot-008 | Điều48/2010 | 8 | 1718 | Không |
| pilot-008 | Điều40/2014 | 7 | 2346 | Không |
| pilot-008 | Điều5/2022 | 22 | 3380 | Không |
| improvement lookup | Điều21/2022 | 3 | 6235 | Không |

Selector round-robin theo document lấy whole articles còn fit, không xét thuộc
tính pháp lý đang hỏi. Các article lớn ở trước chiếm budget; ngay nguồn rank3
cũng có thể rơi. Document coverage vẫn đủ3 nên gate đó không phát hiện thiếu
quy định cần thiết. **Không phải index thiếu các nguồn này**; cũng không chứng
minh rằng mọi câu đều chỉ lỗi selection. Không tăng budget hoặc thêm gold IDs
vào selector để chữa riêng ví dụ.

## Các lát còn mở / checkpoint tiếp

1. **T109C3-B:** freeze positive/negative selection controls từ source và candidate
   traces (direct, versions, điều kiện/ngoại lệ, irrelevant dài); test general
   predicate/requirement coverage trước thử selection. Giữ budget/unit provenance,
   không biến keyword/candidate ID thành rule. Cần kiểm lại cả nhánh Hierarchy,
   không suy từ hai ca Hybrid. T98–T103 từng có kết quả âm; không bật lại rerank/
   support hoặc chỉ đổi thứ tự bằng LLM rồi mặc định coi đã chữa được.
2. **T109C3-C:** rule/fact/source-bound semantic review và giả định đã cho, kiểm cả
   near-topic wrong citation và đúng-source positive control. Giữ controls cho
   >5%/đúng5%, clarification thiếu scope/period, irrelevant evidence và offscope.
   Empty/dropped context không được ép thành câu trả lời; không dùng chính
   verifier làm gold hoặc bật source-only isolation đã thất bại.
3. Full-workflow live confirmation và common policy cho baseline/Adaptive sau
   các gate trên. A accepted schema không đủ để đóng T109C3/T109/C1 hoặc mở
   T116/T117. Không có kết quả judge/retrieval score/superiority mới trong lượt này.

## Artifact và bảo toàn

- Input: `tmp/t109c3-coverage-input-20261011-v1.json`, SHA
  `cc2874d73f60dfb37e56349577ece0804fcefae0b30d72a2b9656618bd699ab1`.
- Stage: `tmp/t109c3-coverage-stage-20261011-v1/summary.json`, SHA
  `af169a9809607be61999a44520f81bd284b1a7a5c6697c3c26305cc9dcb354df`.
- Selection audit: `tmp/t109c3-selection-audit-20261011-v1.json`, SHA
  `617402b5a67b00d8a17cdbe3ee08eda3888d2691fcbf9a9f5a35b1fa57f5abbb`.
- Dataset giữ SHA `ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`.
- T109B summary giữ SHA `4ab923df4042cfe1794bac5f2772ef0f557866b16c6328657725d0c8b91a29bb`.

Không sửa corpus/Tree/Graph/Mapping/index/scorer/model/provider config, không
đọc/in/edit `.env` hoặc keys bằng agent; runner chỉ privately consume key do user
đã setup. Không gọi DeepSeek judge/Modal, không fine-tune/ACD/commit/push. Giữ mọi
receipt cũ và thay đổi chưa commit của người dùng.
