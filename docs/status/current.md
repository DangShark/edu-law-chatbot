# Trạng thái hiện tại

Cập nhật: 2026-08-17.

## Đã khóa

- Đề tài: hệ thống truy vấn quy chế đào tạo đại học dựa trên RAG thích ứng.
- Corpus: đúng ba logical document 3079/2010, 5115/2014 và 3626/2022.
- Kiến trúc đích: Clarification, Standard RAG, Hierarchical Legal Tree–Graph RAG,
  General LLM, grounded answer và citation/applicability verifier.
- Nhánh nghiên cứu QLoRA: Qwen 2B/4B/9B.

## Đã triển khai

- Package `packages/data_pipeline` có inventory allowlist, phân loại trang,
  extraction/routing, VLM client/batch có validation và ghép Markdown.
- CLI `uv run edu-law data ...` gọi package thay vì script rời.
- Kết quả hiện có tại `data/interim_markdown/` được giữ nguyên và không track Git.
- Report hiện tại đánh dấu đủ ba document/158 trang là `complete`, không còn
  `PENDING_VLM`, `FAILED` hay trang cần review.
- Baseline kiểm tra: 27 test, Ruff và mypy đều đạt trong lần dọn repo ngày
  2026-08-17.

## Chưa triển khai

- Clean legal hierarchy và stable node ID hoàn chỉnh.
- Dense/sparse index, Standard RAG và entity/tree graph retriever.
- Adaptive workflow, answer generator và citation verifier.
- Benchmark/evaluation harness, QLoRA, API và web demo.

Không tạo placeholder cho các phần này. Specification mô tả thiết kế đích;
`tasks/todo.md` quyết định thứ tự triển khai.

## Bước tiếp theo

Sau khi baseline pipeline được xác nhận, thực hiện T05: clean-data schema và
golden fixture. Không bắt đầu index/graph trước khi clean dataset và provenance
qua checkpoint F1.
