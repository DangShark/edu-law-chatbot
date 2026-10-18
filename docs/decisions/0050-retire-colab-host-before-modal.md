# ADR-0050 — Ngừng host Colab, giữ client remote trước khi chuyển Modal

- Ngày: 2026-10-03
- Trạng thái: ACCEPTED theo yêu cầu trực tiếp của người thực hiện.
- Supersede phần triển khai/vận hành Colab trong ADR-0045–0049. Các quyết định
  query-time Qwen, DeepSeek offline và fail-closed còn hiệu lực như mô tả dưới.

## Quyết định

Người thực hiện yêu cầu gỡ toàn bộ host Colab/ngrok trước khi chuyển sang Modal.
Task này ngừng host cũ, chưa triển khai hoặc xác nhận endpoint Modal.

- Gỡ entrypoint GPU, notebook, toàn bộ capability `serving/`, test host,
  source ZIP builder, tunnel ngrok và hai file dependency Colab.
- Giữ client `providers/remote.py`, factory và wiring tất cả query-time roles.
  Client không phụ thuộc Colab SDK hoặc serving implementation; không tự dùng
  DeepSeek/FPT khi chưa có host mới. Missing/invalid config fail trước network.
- Giữ pin `Qwen/Qwen3.5-4B` và revision hiện tại. BF16/native context 262144 vẫn
  là yêu cầu mục tiêu cho host kế tiếp; GPU/runtime/budget cần thiết kế và đo lại,
  không chuyển nguyên profile L4/chunk/queue cũ thành cam kết Modal.
- Giữ Adaptive Hybrid/BookRAG, corpus/index/embedding/citation/arithmetic gates,
  DeepSeek cho data-building/judge offline và QLoRA.
- Live gates Colab của T79/H1–H6 bị hủy do đổi nền tảng, không phải đã đạt.
  Workflow deadline/cancellation/dedup và quality/latency live còn cần giải quyết
  trong task host mới. Các kết quả mock/CPU cũ chỉ là lịch sử.
- Tài liệu cũ được lưu ở `docs/archive/colab/` và có nhãn không còn áp dụng.
  Snapshot source đang sửa và artifact không xóa được gom dưới
  `tmp/_delete-manually-colab-20261003/`, không commit. Không đọc/sửa `.env`.

## Hệ quả và verification

API/web/retrieval vẫn local. Trả lời bằng LLM cần endpoint đã triển khai theo
[contract remote](../specs/remote-llm-inference-v1.md). Health local CONFIGURED
không chứng minh host mới READY; adapter hiện tại yêu cầu health và payload riêng,
không coi mọi OpenAI-compatible server là tương thích ngay.

Kiểm tra dependency/residual references, HTTP mock/client/workflow/API tests,
full pytest, Ruff và strict mypy theo [T80 plan](../../tasks/retire-colab-host-plan.md).
Modal deployment/smoke/VRAM/quality chưa thuộc verification của lượt dọn này.
