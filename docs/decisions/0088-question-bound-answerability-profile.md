# ADR-0088 — Question-bound answerability profile

14/10/2026. **ACCEPTED — user “tôi duyệt nhé” cho contract và live envelope đã
đề xuất.** Giữ defaultOFF; quyền48slots≤1536Qwen/0judge mới, không dùng ADR0087.

## Bằng chứng

T121A hoàn tất200slots/360stages:52/53workflowERRORởclarification_grounding;
source audit tìm thấy quote/address/caller-fact/release failures và false
clarification dù đã có căn cứ. H/Tpost chưa thể hiện lợi ích bổ sung của T;
chưa có bằng chứng Adaptive vượt baseline. Không suy T vô dụng toàn miền.

Code clarification nhận family text/covered IDs, generator còn có catalog
citableSources đã validate; chỉ thêm lời nhắc không xử lý bất nhất input này.
R1/frozen requirements đã FAIL nên không bật lại planner/ledger hoặc thêm schema.

## Quyết định

Một profile input/prompt dùng chung ranh giới ý hỏi/caller facts/source excerpts
cho clarification/generation/verification/repair; tái dùng catalog nguồn đúng
own-node/visible span. Giữ output schemas/gates/attempts/arithmetic, hai nhánh,
router/provider/corpus/gold/index và scorer. Python opt-in/defaultOFF; common
baseline parity, không profile mới riêng Adaptive.

[Contract](../specs/t113e-question-bound-answerability-v1.md) quy định semantics,
source visibility, rollback, technical controls và live envelope đề xuất48slots/
≤1.536Qwen/0judge. Chỉ chạy sau offline gates và controls source-reviewed/freeze;
không chuyển cap T121A, không full200/promotion.

## Lựa chọn không thực hiện

- Không rewrite router/graph khi lỗi downstream còn chi phối.
- Không bỏ pending/source witness hoặc coi mọi related evidence là cần cite.
- Không lập requirements ledger bằng LLM mới, không revive R1 hoặc thêm reviewer.
- Không hứa tăng điểm từ technical tests; negative outcome là kết quả hợp lệ.

## Hệ quả

Catalog có thể tăng wire tokens dù không thêm knowledge; phải báo overhead.
Sai semantics vẫn có thể xảy ra với quote đúng. Controls/live phải kiểm bằng
nguồn, không lấy chính verifierPASS làm nhãn đúng. Contract/live approval đã có;
implementation theo task plan, chỉ sau offline gate/freeze mới inference.
T109/T116quality vàfinal gates không tự đóng, không auto-promote web.
