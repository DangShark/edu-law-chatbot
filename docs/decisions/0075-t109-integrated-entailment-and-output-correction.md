# ADR-0075 — T109: kiểm kết luận đích và correction có ràng buộc cụ thể

Trạng thái: ACCEPTED_DEVELOPMENT_ONLY, 12/10/2026. User yêu cầu thực hiện
xuyên suốt T109; không xin lại từng sửa chữa trong scope đã xác nhận.

## Bằng chứng

ADR-0074 đã chữa HTTP400 nhưng G3B v2 còn hai local false positives: reviewer
nhắc lại một quy tắc đúng mà chưa chứng minh kết luận đích; FACT label đổi dấu
ngưỡng. Một review tiếp tục trả nhãn169 ký tự vượt160 ở cả hai attempts vì
correction chỉ báo sai JSON/schema, không nói field và ràng buộc cụ thể.
Giữ receipt v2; không dùng overall FAIL của holistic che local PASS sai.

## Quyết định

Giữ typed premise contract, full server acceptance, source isolation, two-attempt
cap và mọi semantic/holistic/repair gates. Không thêm field/model/LLM call.
Prompt tập trung backward entailment từ chính claim: tách kết quả cuối, kết quả
ban đầu, nguyên nhân hoặc quyền; liệt kê tiền đề tối thiểu và quy tắc còn thiếu;
không thay kết luận bằng paraphrase nguồn đúng. FACT chỉ nhãn dữ kiện/giả định
caller; phép tính/phân loại là bước áp dụng, không dữ kiện caller tự cung cấp.
Nhãn tiền đề ngắn, không chép đoạn nguồn; giữ max160, không clip strings.

Shared structured correction nhận diagnostic allowlisted: static field path,
error type, numeric constraints và actual length nếu xác định được. Không đưa
raw error/input/unknown keys/credential vào correction. Effective grammar và
original question/source/catalog giữ nguyên; valid semantic FAIL không retry.
Không áp logic pháp luật hay case IDs vào helper chung.

## Verification xuyên suốt

Independent RED cho correction trước production; test guard thiếu tiền đề,
source ownership/default/common parity không đổi; focused/root/Ruff/mypy.
Freeze một phiên mới exact8controls + failures v2, tối đa40 requests mới theo
standing authorization và yêu cầu tiếp tục của user. Budget riêng, không reset
hoặc ghi đè v1/v2. Không chỉnh prompt sau kết quả từng ca, không best-of/retry
whole-case; dừng batch khi output/provider error. Audit mọi local/holistic,
bao gồm NOT_RUN/error; source audit không là gold approval hoặc accuracy.

Chỉ khi đủ8controls đúng local/overall/source và0output/provider errors mới
full workflow confirmation (lookup, comparison, multi-hop, clarification,
insufficient-evidence, offscope) rồi web/API/SSE cùng profile, cap40/batch đã
khóa trước run. Không tự promote default web hoặc comparison trước gate đủ.
Nếu cơ chế này vẫn thất bại, nói rõ T109 chưa thể hoàn tất trong contract hiện
tại; không tiếp tục tuning vụn, giảm gates, đổi model/thinking hoặc ép PASS.

## Giới hạn

Prompt và schema không bảo đảm Qwen4B suy luận đúng. Đây là sửa tổng quát ở
pipeline chung, không thay retrieval/corpus/gold/scorer/judge/embedding. Không
finetune, ACD, Modal hoặc DeepSeek query-time fallback. DefaultOFF giữ nguyên.
