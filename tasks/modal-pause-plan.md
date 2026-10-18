# T105 — Tạm dừng Modal vì chi phí (08/10/2026)

User yêu cầu dừng Modal đang trừ tiền, giữ lại code để dùng lại sau.

## Dependency

Existing T81/T99 deployments; cost-stop task does not depend on further research.

## Acceptance

- Qwen và reranker app đều stopped, tasks0 và container inventory rỗng.
- Deploy/run/serve entrypoints và mọi billable PowerShell launcher mặc định
  từ chối trước cloud resource creation, credential access và network.
- Chỉ cho phép bật lại có chủ ý bằng EDU_LAW_MODAL_ENABLED=1; không tự redeploy.
- Giữ code, model cache/Volumes và Secrets; không đọc/sửa .env hoặc in key.
- Không chuyển query-time sang provider khác; demo Qwen remote tạm không dùng được.
- Chi phí cũ/storage/subscription được báo riêng, không tuyên bố tổng bill=0.

## Verification

- modal app list --json; modal container list --json (read-only control plane).
- uv run --locked --offline pytest packages/rag_engine/tests/serving -q --basetemp=tmp/modal-pause/green -p no:cacheprovider
- uv run --locked --offline ruff check apps/modal_qwen apps/modal_reranker packages/rag_engine/tests/serving/test_modal_entrypoint.py packages/rag_engine/tests/serving/test_modal_pause_launchers.py
- uv run --locked --offline mypy --python-version 3.12 packages/rag_engine/src
- Full offline pytest; no inference/model/judge calls.

## Checkpoints

plan -> task -> code -> test -> complete; COMPLETE: serving68/full1232 PASS; Ruff/mypy131 PASS; cloud stopped/tasks0/containers[].
