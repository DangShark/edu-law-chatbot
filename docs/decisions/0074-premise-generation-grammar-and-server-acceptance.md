# ADR-0074 — Premise generation grammar và full server acceptance

Trạng thái: ACCEPTED_DEVELOPMENT_ONLY,12/10/2026; user duyệt
[compatibility contract](../specs/t109g3b-schema-transport-compatibility-v1.md).
Điều chỉnh chỉ generation/wire phần ADR-0073, không thay semantic acceptance.

## Bằng chứng và quyết định

G3B v1 full schema bị HTTP400 trước output; distinct transport controls cùng
provider/model cho thấy contains/uniqueItems bị từ chối trên schemas nhỏ.
Không suy model reasoning failure từ transport failure; giữ original receipt.

`premise_review_schema` giữ full contract để kiểm/test và hiển thị yêu cầu;
`premise_transport_schema` tạo grammar riêng từ typed envelope, không xóa
keywords cơ học khỏi điều kiện full schema. Grammar giữ required/extra-forbid,
enums/bounds và own-kind/index/status bindings; không contains/uniqueItems.
Server Pydantic + `valid_premise_review` vẫn enforce đủ unique/kind/index,
ít nhất RULE, missing/contradicted/check-code và field bounds; invalid output
không trở thành semantic PASS hoặc gọi audit. Không auto JSON-mode fallback.

Prompt tách rõ full acceptance khỏi grammar subset; cả hai/input/catalog giữ
nguyên qua correction tối đa2. Giữ valid semantic FAIL, holistic/repair gates,
temperature0/thinkingOFF và shared FAST/DEEP/native policy. Không bật web/default,
đổi legacy/source-first wire, retriever hoặc DeepSeek judge/data-building.

## Verification và rủi ro

Independent RED trước production: schema grammar không unsupported keywords,
typed bounds/ownership giữ, grammar-valid duplicate/noRULE/codes inconsistency
vẫn bị server/full schema chặn; strict2attempt/error stops và validFAIL/audit.
Focused/parity/root/Ruff/mypy rồi freeze exact8controls phiên mới; prior10calls
tính chung40, remaining30calls gồm correction, giữ errors/NOT_RUN/raw provenance.
Source audit từng local/holistic; tất cả controls đúng/0provider-output errors
mới G4. Không lấy schema receipt thành chứng nhận pháp lý hoặc superiority.

Grammar hạn chế ít hơn lúc sinh có thể tăng output failures; server checks giữ
nguyên không bảo đảm model hiểu đủ tiền đề. Nếu gate FAIL, giữ defaultOFF và
báo lỗi cụ thể, không tăng bounds/thinking/retry hoặc bỏ negative controls.
Alternative lossless grammar cho đủ constructs chưa có implementation/provider
proof; chuyển provider/JSON fallback hoặc giảm semantic gate không được chọn.
