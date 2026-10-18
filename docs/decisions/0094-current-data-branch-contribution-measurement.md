# ADR-0094 — Phép đo phân rã trên LEGACY và dữ liệu T128

15/10/2026. **ACCEPTED_FOR_BOUNDED_DEVELOPMENT_MEASUREMENT.**

User duyệt thực hiện phép đo phân rã thay tiếp tục sửa candidate; sau đó duyệt
cụ thể envelope smoke8≤256Qwen, conditional200≤6400Qwen, saved360PRE/POST≤720
DeepSeek attempts,32calls/workflow,8h/batch,temp0/thinkingOFF,no resume/carry/
reset/whole-case retry và source audit mù. Không mở lại T130C đã INCOMPLETE/OFF.

Giữ LEGACY common answer pipeline, graph/Tree T128, pinned AITeamVN, Qwen4B
Empirio query-time và official DeepSeek judge. Chỉ tách experiment identity và
artifacts trong evaluation owners hiện có; không thay production default/API/
prompt/router/retriever/scorer/corpus/gold. T121A và mọi raw/seal cũ bất biến.

[Protocol T132C](../evaluation/t132c-branch-contribution-v1.md) khóa sample/order,
metrics và quy trình audit. Judge vẫn provisional; source audit là USER_DELEGATED_AI,
không human-certified, không thay score tự động hoặc tự nghiệm thu T116 quality.
Kết quả development có thể âm hoặc inconclusive. Không auto-promote/auto-pivot.
