# Khôi phục Adaptive Hybrid + Hierarchy/BookRAG — 02/10/2026

## Kết quả triển khai

Theo ADR-0043, runtime khởi tạo hai retriever. Router DeepSeek non-thinking,
temperature=0 trả typed JSON và chọn theo nhu cầu xử lý; bỏ policy ép scope
nhiều document và bỏ ghi đè output Hybrid. Tên Standard cũ chỉ còn alias
tương thích. Hybrid core promote về rag_engine; eval dùng chung core.

Hybrid dùng AITeamVN pinned + Qdrant BM25 + weighted RRF, giữ config/index v1.3
đã dựng; không rebuild nguồn/vector chỉ để đổi tên. BookRAG giữ bundle/graph/tree/
planner hiện hành. Encoder/lock dùng chung; thao tác Hybrid blocking chạy worker
thread. Source Tree/bundle/hash/revision/count được kiểm; thêm đối chiếu đầy đủ
payload text/metadata theo canonical ContentUnit để phát hiện index bị sửa.

Context Hybrid được chọn cân bằng theo document trong budget 36.000 byte (config
BookRAG dùng chung), không cắt giữa điều khoản. Khi rỗng/thiếu document coverage,
workflow nâng một lần sang Hierarchy; trace giữ `initialRoute`, route cuối trong
`routeDecision`, `retrievalEscalationReason` và timing riêng. Không chạy cả hai mặc
định, không coi mọi lỗi sinh/verifier là lỗi retrieval. Cả hai nhánh giữ generator/
verifier/repair tối đa hai lượt. Chế độ FAST/DEEP sinh vẫn độc lập với tên retriever;
khôi phục routing không phải một benchmark tối ưu thinking/latency.

Primary citation dùng đúng evidence text đã đưa vào generator; descendant citation
giữ excerpt riêng. Source API hiển thị Điều aggregate nhưng không cho verifier
dùng phần aggregate nằm ngoài selected BookRAG evidence.

## Bằng chứng kiểm tra

- RED: 3 router test cho output Hybrid thất bại do coercion/bypass cũ; 2 dispatch
  test thất bại do workflow không có Hybrid dependency; malformed JSON adapter
  test thất bại trước fix; payload test chưa có validator trước implementation.
- GREEN: typed router/scope, dispatch chỉ gọi nhánh chọn, empty Hybrid nâng một
  lần, normal Hybrid không gọi BookRAG, primary citation không dùng source ngoài
  selected text, byte budget/UTF-8/document balance, payload corruption rejection.
- Full: `uv run --locked --offline pytest -q --basetemp=tmp/t78-complete-tests -p no:cacheprovider`
  → **733 passed**, một warning httpx/FastAPI đã có.
- `uv run --locked --offline ruff check packages apps/api` → PASS.
- `uv run --locked --offline mypy --python-version 3.12` → PASS, 150 source file.
- `uv run --locked --offline edu-law-rag bookrag-verify` → PASS, 1.513 tree node,
  1.475 provision, 3.667 graph node, 2.726 semantic edge.
- Web `npm test`, `npm run lint`, `npm run typecheck`, `npm run build`,
  `npm run e2e` → 7 unit, 12 browser test, build/type/lint PASS.
- Startup thật bằng cấu hình dummy chỉ để dựng provider client (không request):
  Hybrid + BookRAG READY; source payload **164/164 khớp canonical**. Query Hybrid
  local “điểm nào được học cải thiện?” trả top 3 Article 28/2010, 20/2014, 21/2022.
  Candidate count 81 là pool retrieval, không phải 81 căn cứ đã được LLM dẫn.

Hai assertion lịch sử được cập nhật, không bỏ test: trace schema thêm optional
fields; route-pilot confusion phản ánh output Hybrid thật, không coercion thành
Hierarchy. Giữ numerator/denominator và kiểm không đưa expected label vào prompt.

## Giới hạn và sử dụng

Không gọi LLM API thật, không dùng 200 candidate/gold để tune, không tuyên bố
model router đã được chấm độ chính xác mới. Prompt policy/dispatch đúng qua fake
provider và retrieval thật; live route acceptance/rerank ablation còn T78G.
T78H cleanup index/model cũ còn mở; không xóa hoặc thay provenance nghiên cứu.
Không sửa D:/BookRAG, corpus PDF, Tree/Graph/Mapping hoặc release tag v0.1.0.

Khởi động lại API đang chạy để nạp runtime mới:

```powershell
uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

Giữ một process cho Qdrant local index; không đồng thời mở build-index và API
trên cùng thư mục storage. Frontend chạy như trước trong `apps/web` với `npm run dev`.
Không cần sửa `.env` để thay nhánh; vẫn cần DeepSeek key và FPT planner key theo
cấu hình hiện hành. Runtime fail-closed nếu index/bundle/model không hợp contract.
