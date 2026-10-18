# T105 — Modal pause receipt (08/10/2026)

## Authorization and scope

User yêu cầu dừng Modal đang trừ tiền và gỡ khả năng tự chạy; giữ lại code
theo yêu cầu trước đó. Không xóa corpus, cache, Secret, credentials hoặc sửa .env.
Không thay Adaptive/router/retrieval/model/QLoRA hoặc dùng provider khác tự động.

## Verified control-plane result

- Qwen: ap-WkAAZ6yL8ZLyGh4QfFYJbU / edu-law-qwen35-4b.
  Before deployed/tasks0; stopped qua modal app stop --yes.
  Modal stopped_at: 2026-10-08 21:18:35+07:00.
- Reranker: ap-i7oXL49fCnbDrEle9nRLAs / edu-law-vietnamese-reranker.
  Đã stopped từ 2026-10-08 21:02:14+07:00; giữ trạng thái stopped/tasks0.
- modal app list --json sau stop: cả hai stopped/tasks0.
- modal container list --json sau stop: [].
- Hai Volumes còn tồn tại: edu-law-qwen35-hf-cache và
  edu-law-vietnamese-reranker-cache. Không mở nội dung hoặc xóa.
- Không warm/health probe hoặc inference; chỉ list/stop qua control plane.

## Prevent accidental reuse

Hai apps/*/main.py từ chối local import trước modal.App/Volume/image tạo
resource trừ khi EDU_LAW_MODAL_ENABLED=1. Cloud import giữ nguyên contract.
Cả 7 billable .ps1 launchers kiểm flag trước đọc token/decrypt/env setup/HTTP/CLI.
stop-containers.ps1 vẫn được phép cleanup. Kiểm .github không có Modal workflow.

API/provider riêng vẫn giữ contract remote; endpoint stopped không thể tự khởi
GPU trở lại. Demo remote sẽ fail thay vì âm thầm gọi provider tính phí khác.
Key không làm app tự chạy. Không cần xóa key để ngăn hai deployment đã stopped.
Việc này không thu hồi credential account-wide: người có token vẫn có thể
chủ động tạo app khác hoặc bật opt-in/redeploy.

## Costs and recovery

Stop app dừng deployment; muốn dùng lại phải deploy từ source, không có
restart deployment cũ. Source/model pins và host Secret được giữ.
[Modal deployment lifecycle](https://modal.com/docs/guide/managing-deployments).

Không tuyên bố tổng bill=0: usage cũ vẫn có thể được thu khi hết chu kỳ hoặc
đạt incremental threshold; account plan/invoice chưa được kiểm tra.
[Billing](https://modal.com/docs/guide/billing). Volumes có allowance1TiB/mo,
phần vượt tính riêng theo [pricing](https://modal.com/pricing); chưa đo dung lượng.

Dùng lại chỉ sau yêu cầu mới của user: đặt EDU_LAW_MODAL_ENABLED=1 trong
process vận hành và deploy lại đúng app. Không tự bật, không lưu opt-in vào
startup/CI hoặc .env. Nếu muốn thu hồi quyền đăng nhập Modal account-wide,
user có thể revoke API token trong Modal Settings; không gửi key vào chat.

## Verification

RED: six paused-deploy regression cases failed before guard, legacy2 passed.
GREEN: serving68 PASS gồm actual7 PowerShell launchers blocked trước credential
access/network và enabled local/cloud import contract vẫn PASS.
Ruff PASS; mypy131 source files PASS. Full offline suite: **1232 PASS**, 140.61s, one existing Starlette deprecation warning.
Final control-plane app inventory again confirms both stopped/tasks0.
Git diff --check reports an existing trailing blank line at EOF of the
specification (unchanged by this task); no unrelated cleanup was performed.

[Acceptance/task](../../tasks/modal-pause-plan.md).
