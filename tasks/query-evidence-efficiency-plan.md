# T82 — Sửa truy vấn không chọn quy chế và giảm context dư thừa

Ngày 04/10/2026. Theo yêu cầu người dùng; tiếp nối quality gate T81.

## Phạm vi và acceptance

- Tái hiện hai câu người dùng, context rỗng; ghi stage, output/schema error,
  bằng chứng, bytes prompt và usage từng call, không ghi credential.
- Không bắt người dùng chọn quy chế cho câu tra cứu có thể trả theo từng bản.
- Candidate retrieval rộng, selected evidence đúng phạm vi và giữ nguyên điều
  kiện/ngoại lệ. Không cắt văn bản giữa câu để ép vào budget.
- Chẩn đoán lặp nội dung khi serialize; giảm whole evidence dư mà vẫn giữ nguyên
  excerpt từng citation. Thử nghiệm dedup span đã rút lại vì gây dẫn sai nguồn
  ở Qwen 4B (quality gate), chưa promote tối ưu này. Phân biệt tổng usage và context
  lớn nhất mỗi call. Verifier lỗi schema phải sửa chính output kiểm chứng,
  không tự coi đó là lỗi pháp lý của draft hoặc chấp nhận draft chưa kiểm.
- Giữ Adaptive Hybrid/Hierarchy, corpus/index/embedding và QLoRA/ACD.
- Không dùng đáp án gold để viết rules/prompt. Bộ 200 hiện có nhãn
  CANDIDATE_UNREVIEWED: đánh giá chẩn đoán, không tuyên bố thắng baseline khi
  chưa chạy so sánh cùng generator/context/metric và review độc lập.

## Các bước

1. [x] Capture trước sửa bằng hai câu người dùng; audit retrieval/serialization.
2. [x] Regression tests RED; sửa lỗi schema và context theo bằng chứng.
3. [x] Tests GREEN, lint/types; đánh giá retrieval offline trước/sau với cấu
   hình khóa, giữ hash benchmark; không sửa benchmark/source/index.
4. [x] Live smoke sau sửa trên hai câu và biến thể ngoài benchmark, ghi giới hạn.
5. [x] Cập nhật status/runbook và hướng dẫn khởi động lại; kiểm scale-to-zero.

## Verification

`uv run --locked --offline pytest -q --basetemp=tmp/t82/explicit-excerpts-full -p no:cacheprovider`

`uv run --locked --offline ruff check packages/rag_engine apps/api apps/modal_qwen`

`uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src`

Artifact chẩn đoán dưới `tmp/t82/`. Live giới hạn cho tái hiện/kiểm lại; không
chạy toàn bộ 200 câu qua GPU trong vòng sửa lỗi này.

**COMPLETED_WITH_LIMITATIONS:** 875 pytest PASS, Ruff/mypy 118 files PASS,
web 7 unit/13 E2E + lint/types/build PASS. Hai câu và C+ live đạt, B+ 30.585
tokens/6 selected/4 calls; benchmark forced-Hybrid 181 grounded recall không đổi,
19 behavior cases không score Recall. GPU container list rỗng. Không chứng minh
thắng baseline/độ chính xác pháp lý rộng; Hierarchy packing và formal evaluation
còn nghiên cứu riêng. [Báo cáo và cách chạy](../docs/operations/query-evidence-efficiency-20261004.md).
