> HISTORICAL / RETIRED. Các gate Colab chưa đạt đã bị hủy theo ADR-0050.


### T79H6 [ ] — Chuyển default host sang BF16 theo yêu cầu mới

- [x] Cập nhật [plan](colab-host-audit-plan.md): BF16/native 262144, GPU L4/A100.
- [x] RED/GREEN defaults backend/app/notebook; BF16 GPU preflight trước weights.
- [x] Đồng bộ ADR-0049/Intent/Spec/runbook; giữ verification FP16 cũ là lịch sử.
- [x] Focused 407/full 953 pytest, Ruff lint, format scoped, mypy 159 files;
  tiny CPU BF16 cache probe PASS; global format có 72 tệp ngoài phần sửa H6.
- [x] Gói notebook/ZIP/manifest mới dưới tmp/t79h6, equality/import/syntax checks.
- [ ] Live BF16: health/JSON smoke, hai nhánh và VRAM/latency/context tăng dần.
- **Depends/Verify:** T79H5; acceptance và lệnh trong plan riêng, basetemp H6.
- **Status:** CODE_AND_BUNDLE_OFFLINE_VERIFIED_AWAITING_COLAB_BF16_PILOT;
  [báo cáo](colab-bf16-implementation-20261003.md). Bộ H5 giữ FP16.

### T79H5 [ ] — Audit host FP16/native 256K và bundle tái lập

- [x] Audit luồng host/notebook/transport/wiring; [plan](colab-host-audit-plan.md).
- [x] RED/GREEN profile FP16, GPU L4/A100 explicit, bounded prefill/cache/mask.
- [x] Timeout factory override; source bundle manifest; notebook không dùng hash cũ.
- [x] Full 948 PASS; Ruff/format, strict mypy 159 files PASS; ZIP/manifest và
  notebook giao trong tmp/t79h5; [audit](colab-host-audit-20261002.md).
- [ ] Live Colab FP16/VRAM/context/quality, vẫn là gate T79.
- **Depends/Verify:** T79B/C/H; lệnh trong plan riêng và runbook.
- **Status:** CODE_AND_BUNDLE_OFFLINE_VERIFIED_AWAITING_COLAB_FP16_PILOT.

### T79H4 [ ] — Native Qwen context, source ZIP và tmp cleanup

- [x] Tái hiện HTTP 422 CONTEXT_LIMIT tại generation; kiểm chứng model native 256K.
- [x] Test RED/GREEN native context + strict overflow + lỗi context tới workflow.
- [x] Backend/app/notebook đồng bộ; giữ user toggles/output, OOM/JSON gates.
- [x] ZIP working tree root tmp + manifest/hash, audit từng byte và isolated import.
- [x] Kiểm kê 78 pytest/bytecode folder (~2,25 GiB), lưu inventory; không đổi ACL.
- [ ] Dọn pytest/cache đã kiểm kê; giữ reports/release/backup chưa phê duyệt xóa.
  Lệnh bị execution policy chặn trước thực thi; chưa xóa folder nào, không bypass.
- [x] Full 905 pytest/Ruff/format/mypy 159 file và docs/status.
- [ ] Live Colab sau upload/restart source mới; không lấy mock làm chất lượng thật.
- **Depends/Verify:** T79B/C/H3; acceptance/lệnh tại T79H4 trong plan.md.

### T79 [ ] — Qwen Colab query-time; DeepSeek xây dữ liệu và judge

- [x] Phân tích call sites; user duyệt implementation và giữ DeepSeek offline.
- [x] Pin Qwen3.5-4B weights/tokenizer; ADR-0045/Intent/Specification đồng bộ.
- [x] T79C: remote client/factory, auth/errors/redirect/no fallback, HTTP mock.
- [x] T79D/E code: toàn bộ query-time wiring; planner/repair Việt, CLI chung factory;
  fake E2E cả Hybrid và Hierarchy, không dùng vendor key.
- [x] T79B code: một host BF16/L4, token budget/final JSON, auth/schema/queue tests.
- [x] T79F phần offline: bounded probe/queue/request/decode timeout, lỗi dịch vụ;
  không đổi API/SSE thành stream draft chưa verifier.
- [x] T79H tài liệu: notebook mỏng/runbook/layout và regression offline.
- [x] T79H1: sửa token/start/readiness/log/stop trong notebook; RED 20 failure,
  GREEN 28 cell tests, full 826 PASS; notebook/package Ruff và mypy PASS.
  Giữ live activation mở; không đổi host/model/context hoặc source ZIP.
- [x] T79H2 implementation/offline: generation EOS model + tokenizer; RED 7
  failure → 20 generation tests PASS; 2 diagnostic tests RED/GREEN, focused 302,
  full 848 PASS; Ruff/mypy PASS. ZIP working-tree mới trong `tmp/t79h2/` đã audit;
  runbook hướng dẫn upload/restart. Smoke GPU sau hotfix vẫn chờ xác nhận.
- [ ] T79A/B live: Colab sạch, dependency lock đầy đủ, GPU/VRAM/context thực tế;
  duyệt phương án transport phù hợp policy, không tự mở tunnel.
- [x] T79H3 implementation/offline: ngrok HTTPS phiên demo opt-in; typed lifecycle/auth/readiness,
  notebook default-off, stop listener trước host, runbook và source ZIP mới.
  RED/GREEN + full 890 pytest PASS, Ruff/format/mypy 158 file PASS; ZIP mới đã audit.
  Live activation chưa xác minh; JSON smoke Colab PASS theo báo cáo người thực hiện.
- [ ] T79F còn lại: tổng workflow deadline/cancellation/in-flight dedup;
  disconnect/restart/recovery trên endpoint thật.
- [ ] T79G: chốt ngưỡng rồi paired quality/latency/VRAM, judge DeepSeek opt-in.
- [ ] T79H activation: reproduce sạch và đạt live gates trước khóa cấu hình demo.
- **Depends:** T78 core/ADR-0043/44; QLoRA và T78G/H vẫn mở.
- **Acceptance/Verify:** [T79 plan](../../../tasks/plan.md), [contract](colab-remote-llm-inference-v1.md),
  [runbook](colab-qwen-query-time.md).
- **Status:** PARTIALLY_IMPLEMENTED_OFFLINE_VERIFIED_AWAITING_COLAB_PILOT.
  Không đọc/sửa `.env`, tải weights hoặc mở endpoint trong lượt triển khai này.
  Fake tests không chứng minh chất lượng/latency Qwen thật.

