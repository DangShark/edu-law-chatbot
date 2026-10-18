# T110A/B — development protocol freeze, 10/10/2026

## Phạm vi đã thực hiện

- Đọc lại intent/ADR-0063/spec/status/plan/todo và eval_harness trước code.
- User báo EmpirioLabs đã setup/chạy được: USER_REPORTED_OK, không giả live receipt.
- T110 được tách A (protocol/freezer/tests), B (CLI/tests/README), C (audit/review).
- Thêm `edu_law_eval.development_protocol` và CLI `protocol-freeze`; không gọi
  network, dotenv hoặc HTTP clients. Business logic không nằm trong script một lần.
- Chạy offline freezer vào `tmp/t110/protocol-v1`, không overwrite T104.
  Có `sample/sample.json`, sample manifest, protocol snapshot và protocol manifest.

## Snapshot

50 câu,45 grounded,5 non-grounded; quotas13DIRECT/10SYNTHESIS_COMPARISON/
22SCENARIO_CALCULATION/2CLARIFICATION/3INSUFFICIENT_EVIDENCE,50unique families.
Seed20261008 theo chính sách sample T104 để làm development regression;
không là bộ held-out mới. Manifest pin source/sample/protocol/scorer và judge
prompt hashes, eligible IDs/family IDs và common profile dự kiến.

[Protocol đề xuất để duyệt](../evaluation/empiriolabs-development-protocol-v1.md).
Status DEVELOPMENT_PROTOCOL_PENDING_REVIEW. T110C cần audit granularity B1/B3,
xác minh runners/profile ở T115 và user review trước khóa protocol cuối.
Baseline Graph không được thay bằng Hierarchy-only. Bootstrap/multiple-comparison
policy trong document mới là đề xuất, chưa được implement/chạy statistics.

## Verification

- RED: test trước code fail import module mới chưa tồn tại.
- GREEN:12focused tests PASS. Có byte/hash drift source/sample/protocol/manifest,
  safe output paths, không freeze folder chứa results, no-env/no-client CLI,
  phát hiện missing/duplicate/unexpected method/case pairs, eligibility denominator.
- Ruff rag_engine/eval_harness/query_api PASS; mypy173sourcefiles PASS.
- CLI `--help` và offline freeze PASS, không truyền live opt-in/key.
- Full regression rag_engine/eval_harness/query_api **1199PASS**, một warning
  Starlette/httpx,90,52s; không network. Không coi unit tests là accuracy hoặc
  full T109 acceptance. `--basetemp=tmp/t110/pytest-regression -p no:cacheprovider`.

Không đọc/in/sửa `.env`, không chạy model/judge trả phí, không deploy Modal,
không sửa dữ liệu nguồn/Tree/Graph/Mapping/index, không đổi scorer hoặc hạ gate.
T110 chưa được tick complete vì C còn mở; task kỹ thuật tiếp theo là T112.
