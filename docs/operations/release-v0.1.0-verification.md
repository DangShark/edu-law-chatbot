# Verification cho prototype v0.1.0

Ngày: 01/10/2026. Đích xuất bản: `DangShark/edu-law-chatbot`.

## Repository hygiene

Rà nội dung index Git cuối: 413 file, không có `.env`, model checkpoint, local index,
processed/report artifacts, cache, scratch hay output khóa luận. Scan pattern
token DeepSeek/GitHub và private key trên source/asset text không thấy match.
Git diff whitespace check PASS; benchmark giữ nguyên byte CRLF qua attributes.

Đã chuyển tám nhóm cục bộ vào `tmp/release-v0.1.0/cleanup-backup/`:
`scratch`, Java modernization hook, `.pytest-tmp-t72-focused`,
`.pytest-tmp-t72-full`, `.pytest_tmp`, `.pytest_cache`, `.ruff_cache`, `.mypy_cache`.
Các mục này có thể phục hồi; không xóa model, corpus hoặc dữ liệu nghiên cứu.

## Gates đã chạy

| Gate | Kết quả |
| --- | --- |
| Full pytest tại workspace | 718 passed, 1 dependency deprecation warning |
| Ruff `packages apps/api` | PASS |
| Strict mypy target Python 3.12 | PASS, 147 source files |
| Web unit tests | 7 passed |
| Web lint/typecheck/production build | PASS |
| Playwright browser E2E | 12 passed |
| BookRAG bundle verification | 1.513 tree node / 1.475 provision / 3.667 graph node / 2.726 semantic edge |
| Full pytest trên source export + assets | 718 passed, cùng warning |

Export không chứa `.env`, `.venv`, model hoặc cache của workspace. Full pytest
chạy với Python/dependency từ môi trường uv hiện hành, `PYTHONPATH` trỏ hoàn toàn
sang source export. Test và bookrag-verify không cần `D:/BookRAG` hoặc LLM API.
Không gọi LLM thật trong release verification.

Lỗi E2E đã sửa: nhãn ngoài phạm vi dùng locator exact; full-stack fixture có
evidence 2022 nên chọn document 2022 trước khi gửi câu hỏi. Không sửa gate coverage.
Export initial phát hiện batch JSONL regression bị thiếu; asset cuối bổ sung đủ.
Với Windows không bật long paths, dùng đường dẫn checkout ngắn để tránh lỗi tạo
journal trong test fixture lồng nhiều cấp.

## Asset đóng gói

| Asset | Bytes | SHA-256 |
| --- | ---: | --- |
| `edu-law-runtime-v0.1.0.zip` | 9.943.682 | `fdf88cbe431665bd5a395a43974568816e5dfe6097f3994b060af62f02d77554` |
| `edu-law-regression-data-v0.1.0.zip` | 22.507.846 | `57f04574266c73586a57a6f46484a914c09352308382ce470261db948dc987d7` |

13 serving files và 582 regression files; timestamp ZIP xác định, nội dung
artifact giữ nguyên byte. Asset regression có snapshot dữ liệu lịch sử phục vụ
test; không phải benchmark gold đã được phê duyệt.

Hướng dẫn cài đặt: [github-release-v0.1.0.md](github-release-v0.1.0.md).

## Xuất bản đã xác minh

Main đã fast-forward và push, không force-push. Bốn commit phát hành:
`7dd7d81` (data/dependencies), `ec23006` (RAG/evaluation), `bf6d79b` (API/web),
`bd5bedc` (documentation). Tag annotated `v0.1.0` có object
`8e48a78e47ee5b913d2dcb7c058617dd5f7b798b`, peeled commit
`bd5bedc20a3cc5e5fb392be44ee3cb7f548104cb`.

[GitHub prerelease](https://github.com/DangShark/edu-law-chatbot/releases/tag/v0.1.0)
đã xuất bản với ba asset ở trạng thái `uploaded`; size và SHA-256 digest phía
GitHub khớp local. Repo giữ nguyên visibility `private`; người tải cần quyền
truy cập GitHub tương ứng. Checksum file SHA-256:
`27de06705e6f1617fde51259dda17026bb966169a55860ca3b0dbe63eb1045f4`.
Commit tài liệu sau tag chỉ ghi nhận việc xuất bản hoàn tất; không thay code
hoặc di chuyển tag. Không gọi LLM thật, không thay held-out/gold approval gate.
