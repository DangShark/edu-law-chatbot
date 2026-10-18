# ADR-0073 — Premise-bound local review, development only

Trạng thái: ACCEPTED_DEVELOPMENT_ONLY,12/10/2026; user duyệt
[contract G3B](../specs/t109g3b-premise-bound-review-v1.md).

## Bằng chứng và quyết định

G3 source-first chưa đạt: valid lookup nhưng boundary review lỗi schema và
raw review tự bổ sung quy tắc phân loại không có trong cited excerpt. Không
coi raw invalid reply là published verdict; giữ receipts ADR-0072.

Thử `premise_bound_rule_review=True` cần isolated server-owned rule review,
không chọn cùng `source_first_rule_review`. Runtime opt-in
`development_premise_review=True` cần `development_source_review=True`.
DefaultsFalse; không env switch, không promote web hoặc dùng DeepSeek runtime.

Server tạo indexed RULE/FACT anchors nguyên văn từ own cited excerpts và
question/validated context, không từ draft. Model nêu premises/status và bốn
checks; schema nhỏ bỏ các đoạn paraphrase/application/reasons trùng lặp.
Wire/server cùng kiểm ownership/kind/status/check-code invariants. Missing
premise là semantic FAIL hợp lệ; không retry để đổi FAIL hoặc dùng audit cứu.
Anchor đúng không chứng minh premise đúng nghĩa hoặc danh sách đã đầy đủ.

Giữ một local call/claim, tối đa2structured attempts và holistic audit hiện có.
Các indices/source flags/feedback được derive từ validated review, không sửa
verdict sai để nhận output; private feedback chọn tối đa hai nhãn premise lỗi
nguyên vẹn cùng toàn bộ codes, không cắt strings, trong bounds hiện có.
Historical profiles/tests giữ nguyên; common native workflows kế thừa cùng
policy, không dùng Adaptive selector cho baseline hoặc thay native retrieval.

## Lát triển khai và verification

B1 catalog/models/schema/public verifier, independent synthetic RED trước code.
B2 wiring/runtime/parity, mutation/root/Ruff/mypy và docs. B3 frozen8controls:
7G3 cases giữ nguyên + synthetic permission/assumption, tối đa40livecalls;
source audit từng local/holistic verdict, failures/NOT_RUN vẫn trong denominator.
Không gold labels/đáp án trong prompts. Chỉ khi mọi control đúng và0output/
provider failures mới G4 full workflow/web-SSE; giữ source nomination, repair,
clarification acceptance riêng. Không hứa T109 PASS hoặc Adaptive vượt baseline.

## Alternatives và giới hạn

Không tiếp tục tăng prompt/thinking/retry hoặc nới existing bounds. Hai-stage
LLM extraction/review thêm calls chưa có bằng chứng đủ ích; ledger một call
giữ call budget nhưng vẫn phụ thuộc Qwen hiểu nguồn. Không hardcode pháp luật
hoặc benchmark. Nếu gate FAIL, giữ defaultOFF và báo cụ thể, không promote.
