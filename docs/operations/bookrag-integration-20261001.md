# Tích hợp BookRAG vào Edu-Law — 01/10/2026

Runtime mặc định đã thay bằng **BookRAG-style + AITeamVN 2.048** theo quyết định
của người thực hiện. Graph/tree/mapping không sinh lại. Corpus ba quy chế giữ
nguyên, citation 3626/2022 trở về scan canonical. Quyết định/schema tại
[ADR-0042](../decisions/0042-bookrag-retrieval-va-aiteamvn-2048.md); kế hoạch tại
[plan tích hợp](../../tasks/edu-law-bookrag-integration-plan.md).

## Đã thay đổi

- `workflow/runtime.py` chỉ khởi tạo BookRAG retriever. Không khởi tạo Qdrant,
  Hybrid/v4.2 hoặc BOTH. Routing grounded thống nhất HIERARCHICAL_RAG.
- Các thuật toán retrieval cũ đã chuyển khỏi `rag_engine/retrieval` sang
  `edu_law_eval.legacy_retrieval`; adapter policy lịch sử ở `legacy_workflow`.
  RAG engine không import evaluation và không dùng baseline làm fallback.
- BookRAG thực hiện một plan câu hỏi, dense entity/family, typed PPR, Skyline,
  multi-query RRF và chọn tree family trong ngân sách 36.000 byte UTF-8.
- Workflow dùng đúng context đã chọn, không cắt tiếp 4/12 evidence, không tự
  mở rộng heading; repair dùng cùng evidence, không gọi planner/retrieval lần hai.
- Document scope của workflow ràng buộc seed, endpoint và supporting evidence
  trước graph ranking. Không dùng document do LLM tự suy đoán để mở rộng scope.
- Planner riêng dùng DeepSeek-V4-Flash FPT. Routing/generation/verifier giữ
  DeepSeek hiện hành của Edu-Law. Không thay QLoRA hoặc GENERAL_LLM policy.

## Release tự chứa

Config: `configs/retrieval/bookrag-v1.yaml`.
Bundle: `data/indexes/bookrag-aiteamvn-2048-v1/`.
Model: `data/model_cache/bookrag-aiteamvn-dea33aa1/`.

| Thành phần | Số lượng / contract |
| --- | --- |
| Tree | 1.513 node, 1.475 provision |
| Graph | 3.667 node, 2.726 semantic edge |
| Mapping | 3.667 graph entries, bidirectional checks |
| Dense source vector | 726 family, 3.664 entity |
| Embedding | AITeamVN revision dea33aa1ab339f38d66ae0a40e6c40e0a9249568 |
| Encoder | 2.048 token/text, 1.024 chiều, L2 normalized, không prefix |
| Serving cache | Không chứa plan/query/vector benchmark; query mới encode online |

Graph SHA-256:
`F8B35FD28160F5CBA00ED9CC0324207FDAB0AF448D0C4C39B173C1592A092153`.
Mapping SHA-256:
`5591AE35FE6E28460E752CB487BD7DD21E716F74586277B69AF4DA83D97D19B7`.

Import so khớp cả ID, source/normalized text, hierarchy, parent, order và toàn bộ
provenance của 1.513 node với local published tree. Runtime kiểm tra hash nguồn,
bundle, ontology, kiểu endpoint, quote, parent cycle, bidirectional mapping và
crosswalk. Activation authorization nằm riêng trong manifest; status graph
UNREVIEWED/AUTOMATIC_UNREVIEWED không đổi thành human-reviewed.

Model weights/tokenizer pin bằng manifest hash và nạp local-only. Runtime không
cần `D:/BookRAG`, không load pickle, không download model lúc khởi động. Model
tự dùng CUDA fp16/batch 4 nếu torch trong môi trường chạy hỗ trợ CUDA, nếu không
dùng CPU. Môi trường `uv` hiện là PyTorch CPU; môi trường CUDA BookRAG vẫn giữ.
Vector 2.048 được build trên RTX 2050: 33,476 giây, peak VRAM 1,237 GB.

## Matched development diagnostic

| Arm | Complete / 69 | Quote recall | Claim coverage |
| --- | ---: | ---: | ---: |
| v4.2, 18 KB | 40 | 73,6836% | 72,5966% |
| v4.2, 36 KB | 49 | 81,7719% | 80,3261% |
| v2.1, 36 KB | 51 | 84,2248% | 83,4058% |
| BookRAG + AITeamVN 512 | 57 | 89,5963% | 88,7681% |
| BookRAG + AITeamVN 2.048 | 57 | 89,6768% | 89,0097% |
| Edu-Law, workflow document scope + vector/plan cố định | 59 | 91,2871% | 90,7005% |

Port không thêm workflow scope giữ **final visible context 69/69**, bytes và
retrieval metrics trùng nguồn. Candidate order trùng 68/69; pilot-071 khác thứ
tự candidate không được chọn, do độ nhạy sai số số thực của PPR. Không chỉnh
theo từng case. Giữ toàn bộ seed như thuật toán nguồn; cap 256 chỉ giới hạn
mở rộng hàng xóm, không âm thầm cắt seed để đạt con số cap.

Arm có workflow scope đo hiệu quả chính sách nguồn của Edu-Law, không đồng nhất
với arm không nhận workflow scope. Cả hai vẫn dùng plan/query vector cố định,
không bao gồm độ trễ LLM/encode online. 69 câu là development candidates tái dùng,
không phải gold human-reviewed; M9 held-out mới còn chờ duyệt nhãn. Không coi
59/69 là điểm chất lượng chính thức hoặc xác nhận khả năng tổng quát hóa.

## Smoke thật và API

| Câu hỏi mới | Response / verifier | Planner | Query embedding CPU | Graph/family | Retrieval toàn bộ | Toàn workflow |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Điều kiện học cải thiện theo 2022 | ANSWER / PASS | 0,542 s | 0,815 s | 0,062 s | 1,420 s | 6,069 s |
| Cảnh báo học tập, chương trình thứ hai và tốt nghiệp, 2014–2022 | ANSWER / PASS | 0,875 s | 1,186 s | 0,117 s | 2,179 s | 175,188 s |

Câu đơn giữ 33 evidence, câu liên quy chế giữ 36 evidence. Không bị bộ chọn cũ
cắt xuống 4/12. Model/planner chạy câu mới online, không tra benchmark cache.
API health READY; 7/7 citation mở được đúng document/node/trang ở endpoint
`/api/v1/sources/{document_id}/nodes/{node_id}`. Probe ban đầu dùng sai URL trả
404; đã sửa probe và kiểm lại 7/7, không cần sửa endpoint ứng dụng.

**Điểm vận hành còn chậm:** câu liên quy chế có generation 20,555 s và verification
151,957 s do thinking của LLM hiện hành; retrieval chỉ 2,179 s. Đây là một smoke,
không phải latency benchmark đại diện. Không đổi generator/verifier hoặc giảm
gates trong migration để làm số đo nhanh hơn. Verifier PASS không thay thế người
thực hiện duyệt tính đúng pháp lý của đáp án.

## Verification và evidence

```powershell
uv run edu-law-rag bookrag-verify
uv run pytest packages/rag_engine/tests packages/eval_harness/tests packages/query_api/tests -q --basetemp=tmp/bookrag-integration-tests
uv run ruff check packages/rag_engine packages/eval_harness packages/query_api apps/api
uv run mypy --python-version 3.12 packages/rag_engine/src packages/eval_harness/src packages/query_api/src
```

Full regression **633 passed** (71,61 s); sau tối ưu hash streaming/canonical path
guard, focused tests **22 passed**. Ruff PASS, strict mypy PASS trên 129 source files.
`git diff --check` PASS. Có một warning deprecation từ FastAPI/httpx TestClient;
không sửa dependency ngoài scope để che warning. Python thực tế 3.12.11;
target 3.11 cũ gặp syntax ở stub NumPy hiện cài, vì vậy verification chỉ rõ
target 3.12, không tắt strict hoặc thêm ignore. Unit tests không gọi mạng.
Test mới bảo vệ uncached embedding, không dùng benchmark query cache, scope,
context qua repair, planner schema, hash/quote/endpoint/mapping/parent-cycle,
review lineage và full-stack fixture theo schema sections hiện hành.

Evidence local, không commit artifact:

- `tmp/bookrag-integration-20261001/parity-report.json`, `parity-cases.json`.
- `tmp/bookrag-integration-20261001/live-smoke.json`: response/context/trace và API probe.
- `tmp/bookrag-integration-20261001/rollback-verification.json`: import/bindings rollback ở sandbox.
- `D:/BookRAG/output/legal-index/full-corpus-candidate-v3-20260929/evaluation/bookrag-aiteam-2048-20261001/`: source comparison và protocol.

## Chạy và phục hồi

```powershell
uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

Khởi động lại API đang mở để nó nạp config/index mới. FPT key hiện có được runtime
dùng qua FPT_API_KEY hoặc FPT_LLM_API_KEY; template tên biến nằm trong `.env.example`.
Generator/verifier tiếp tục yêu cầu DEEPSEEK_API_KEY. Không gửi key trong chat.

`edu-law-rag bookrag-import --help` hướng dẫn nhập release khác vào thư mục mới;
không ghi đè bundle đang dùng. Không đổi config sang 512 trong khi giữ vector 2.048.

Khôi phục cũ chỉ khi chủ động lựa chọn: snapshot engine/runtime/routing/contracts/
public exports ở `tmp/bookrag-integration-20261001/before/`; modules retrieval cũ
hiện ở namespace offline. Đã thử phục hồi import/bindings trong `rollback-sandbox`
không chạm runtime thật, không gọi mạng. Việc quay lại online cần khôi phục đồng bộ
các file và đường import, rồi chạy lại verification; không chỉ trỏ config mới sang
file graph v4.2. Không dùng git reset/checkout để làm mất thay đổi chưa commit.
