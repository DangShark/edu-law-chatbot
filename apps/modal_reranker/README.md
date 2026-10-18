# Modal Vietnamese Reranker — T99 development

## Tạm dừng — 08/10/2026

Modal đã stopped để ngừng compute. Các lệnh deploy/run/serve và launcher bên
dưới bị khóa mặc định trước credentials/network. Giữ code và cache, chưa xóa key.
Chỉ khi người dùng yêu cầu dùng lại: đặt EDU_LAW_MODAL_ENABLED=1 trong process
chạy lệnh và deploy lại; thao tác này có thể phát sinh phí. Không đưa opt-in này
vào cấu hình tự động. [Receipt](../../docs/operations/modal-pause-20261008.md).


T99 đã hoàn tất và cho kết quả âm với cách rerank trực tiếp body: giữ DISABLED.
[Kết quả / giới hạn / hướng tiếp theo](../../docs/operations/vietnamese-reranker-20261007.md).

Deployment độc lập `edu-law-vietnamese-reranker`, L4 float32/batch2, min0/max1.
Model/revision/policy khóa tại rag_engine/reranking/contracts.py. T98 vẫn off.
Secret `edu-law-qwen-host` hiện có được reuse nội bộ; không in token. SDK dùng
`apps/modal_qwen/.venv/Scripts/python.exe`, không tạo env/model cache mới local.

```powershell
$env:PYTHONUTF8 = '1'
apps/modal_qwen/.venv/Scripts/python.exe -m modal deploy apps/modal_reranker/main.py
uv run --locked --offline pytest packages/rag_engine/tests/retrieval/test_cross_encoder.py packages/rag_engine/tests/serving/test_reranker_host.py packages/rag_engine/tests/serving/test_reranker_windows.py -q --basetemp=tmp/t99/host -p no:cacheprovider
```

Deployment không tự chứng minh chất lượng/VRAM. Smoke/repeated input rồi saved
paired; fresh qua router chỉ nếu gate đạt. Run wrappers phải stop/verify riêng
classifier app và Qwen app trong finally. Endpoint request chỉ query/documents,
response logits/windows/usage, không lời giải/gold. Long evidence không truncate;
windows phục vụ scoring, output generation vẫn là text nguyên của units.
[Plan/gates](../../tasks/vietnamese-reranker-improvement-plan.md).

Chạy synthetic smoke hoặc saved ablation (billable, tự cleanup cả hai apps):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_reranker/run-experiment.ps1 -Mode Smoke -OutputDir tmp/t99/smoke
powershell -NoProfile -ExecutionPolicy Bypass -File apps/modal_reranker/run-experiment.ps1 -Mode Saved -OutputDir tmp/t99/saved
```

Wrapper giải mã token DPAPI đang có vào process environment, không đọc dotenv
hoặc in token. Fresh mode chỉ dùng sau saved gate theo plan. Giới hạn HTTP303
của Modal được xử lý bằng same-origin/path GET lấy kết quả có sẵn, không POST lại.
