# ADR-0097 — Loại bỏ hoàn toàn fine-tune và ACD khỏi phạm vi

16/10/2026. **ACCEPTED / CANCELLED_NOT_DEFERRED.**

User chốt không fine-tune model và không dùng ACD; yêu cầu xóa phần kế hoạch
đó, không tiếp tục để “hoãn/làm sau”. Quyết định này thay phần phạm vi training
trong ADR0020/0021/0063 và các đề xuất trước, không viết lại hồ sơ thí nghiệm.

Loại khỏi backlog/acceptance/dependency hiện hành: SFT dataset/training,
QLoRA2B/4B, adapter/checkpoint, so sánh Base–SFT, T39–T44/T53/checkpointM1 và
phần Base–SFT củaT51. Không dùng ACD hoặc dành milestone cho ACD. Giữ fixed
evidence contexts cho kiểm soát so sánh retriever/prompt, không phải model training.

Mục tiêu duy nhất về phương pháp vẫn là Adaptive router + Hybrid + Hierarchy,
đánh giá retrieval và đáp án so baseline trên cùng model API đã chốt. Không
đổi corpus/gold/scorer/quality gates hoặc kết quả T136/T138. Query-time vẫn
Qwen4B/EmpirioLabs, DeepSeek official judge/data; không train embedding/reranker.

Rà consumer không thấy training/ACD implementation hoặc training CLI/config
đang chạy. Enum SFT trong schema dữ liệu cũ và leakage regression còn được giữ
để đọc/kiểm dữ liệu lịch sử; không phải khả năng training. Không xóa assertion
hoặc đổi schema chỉ để làm sạch từ khóa. Không sửa tài liệu khóa/freeze/raw
outputs/scores/thesis artifact ngoài yêu cầu; references lịch sử không tái mở task.

T139 dọn workspace chỉ xóa cache/test fixtures/generated build đã kiểm không
phải source hoặc experiment evidence; giữ model embedding/runtime indexes,
venv/node_modules, corpus/gold và raw experiment/seals. Không đọc credential,
không đổi ACL/kill process. Mục delete bị chặn chỉ move tới folder manual nếu
an toàn; nếu move cũng chặn, ghi đường dẫn gốc để user tự xóa.
