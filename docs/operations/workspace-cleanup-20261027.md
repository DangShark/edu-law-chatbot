# Dọn workspace T165A (27/10/2026)

Quyết định user 27/10: baseline cuối không còn BookRAG chính thức T158; bỏ hẳn Modal/Colab; luận văn chỉ dùng kết quả
T140 trở đi; xóa thẳng thứ tải lại được (model cache, ảnh render PDF). Lượt này không sửa code, không đụng chuỗi
`tmp/t164r-chain2.sh` đang chạy, `tmp/t140+`, `data/indexes`, `data/processed`, `output/archives` cũ.

## Đã xóa (sinh lại được)

- Cache: `.mypy_cache` (97 MB), 39 thư mục `__pycache__` ngoài `.venv` (25 MB), `.ruff_cache`, `apps/web/.next` (54 MB),
  `apps/web/test-results`, basetemp `tmp/pytest-t161c|t162|t163c|t163d|t163f`.
- Model cache: `data/model_cache/graph-v5-v2` (2,2 GB, chỉ gradient ER v5), `qwen3-reranker-0.6b-e61197ed` (1,2 GB, chỉ
  baseline T158). Tải lại từ Hugging Face nếu cần.
- Ảnh render trang PDF trong `tmp/pdfs/` (khoảng 160 MB); giữ `tmp/pdfs/tectonic/` (compiler LaTeX đang dùng).

## Đã nén rồi xóa bản gốc (không sinh lại được)

`tmp/` giai đoạn 24/09–08/10: `t71-live t80-verify t81 t82–t87 t97–t104 query-token-audit-20261003
bookrag-integration-20261001 cleanup-20261002 bookrag-v4-2-review legacy-reports
development-quality-check-40-seed-20260925` (2,5 GB, 1947 file thường).

- Archive: `output/archives/tmp-history-t71-t104-20261027.tar.gz` (250 MB),
  sha256 `f1d736292b33d5d3b2133c41ab63bc71055a93791b5be7a3f877aa8d06eda4bc`.
- Manifest: `output/archives/tmp-history-t71-t104-20261027.sha256.tsv` (định dạng `sha256sum`, đường dẫn tương đối
  `tmp/`). Đã giải nén thử ra thư mục ngoài repo: 1947/1947 hash khớp; 5 mục thừa là symlink cache tokenizer HF.
- Khôi phục: `cd tmp && tar -xzf ../output/archives/tmp-history-t71-t104-20261027.tar.gz`.

Không test hoặc module nào đọc các thư mục này làm đầu vào (đã grep `packages/` và `apps/`); chỉ CLI và script Modal dùng
chúng làm thư mục output mặc định. `test_coverage_calibration.py` tự tạo lại `tmp/t103/altered-test.json`: 8 passed.

## Còn lại

- `tmp/pytest-retrieval-lab-*` (3), `tmp/retrieval-lab-stage/.pytest_cache`, `.pytest_tmp`: bị khóa ACL Windows, cần user
  xóa bằng quyền admin. `.pytest_tmp` khóa khiến pytest với basetemp mặc định lỗi; tạm dùng `--basetemp=tmp/pytest-<task>`.
- T165B (sau chuỗi T164-R): gỡ code Modal/Colab, T158, module/test eval T82–T139 đọc `tmp/` cũ, rồi nén + xóa `tmp`
  T109–T139. Chi tiết `tasks/todo.md` T165.

Dung lượng: `tmp/` 6,1 → 3,7 GB; `data/model_cache/` 5,4 → 2,2 GB; `output/archives/` 114 → 352 MB.
