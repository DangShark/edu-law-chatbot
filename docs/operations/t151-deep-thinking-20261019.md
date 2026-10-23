# T151 — Thinking của Qwen cho vai trò DEEP, đo đầu-cuối trên dev (19/10/2026)

Quyết định: [ADR-0105](../decisions/0105-deep-thinking-end-to-end-dev.md). Receipt: `tmp/t151/dev-v1/`
(freeze, `run/cases.jsonl`, `run-budget/attempts.jsonl`, `run-summary.json`; không commit).

**Kết luận: đạt cả 6 tiêu chí gate trên dev và trên held-out (chạy một lần).** Thinking vẫn là opt-in; bật mặc
định là quyết định của user.

## Cấu hình

- Qwen3.5-4B (EmpirioLabs), `enable_thinking=true`, `thinking_budget=1024`, temperature 0, **chỉ vai trò DEEP**
  (sinh đáp án, sửa đáp án, kiểm chứng ở chế độ DEEP). Router, planner, FAST giữ nguyên non-thinking.
- V4 + `PLAN_SOLVE_V1`, 141 câu dev (125 grounded + 16 hành vi), dataset T146 `5d94e440…`.
- Arm OFF chạy hết rồi mới tới ON; router/planner dùng chung bộ đệm (156 + 92 lần dùng lại), nên hai arm có
  cùng route và retrieval. Judge deepseek-flash `7025b82b…`.
- 885 call Qwen / 247 call judge (envelope 1.100 / 260), không dừng.

## Kết quả

| | OFF | ON (thinking DEEP) |
|---|---:|---:|
| Strict grounded (125) | 0,840 | **0,920** |
| So sánh + tình huống (88) | 0,807 | **0,920** |
| Tra cứu trực tiếp (37) | 0,919 | 0,919 |
| Câu hành vi đúng (16) | 3 | 6 |
| Verifier FAIL | 7 | 7 |
| Câu lỗi provider | 1 | 1 |

- Nhóm mục tiêu: thắng 13, thua 3 (cả 125 câu grounded: thắng 14, thua 4).
- Gate ADR-0105: tăng ≥ 0,03 **đạt** (+0,114); thắng > thua **đạt**; tra cứu trực tiếp không giảm **đạt**;
  hành vi không giảm **đạt** (3 → 6); verifier FAIL **đạt** (7 = 7); lỗi provider **đạt** (1 = 1).
- Arm OFF tái lập kết quả cũ: 0,840 so với 0,848 của V4 + A2 ở T145H.

**Kiểm tra nhanh để loại thiên lệch:**
- Độ dài đáp án gần như không đổi (trung vị 165 → 169 ký tự), nên judge không chấm cao vì đáp án dài hơn.
- Các câu thắng cải thiện cả trích dẫn lẫn suy luận/kết luận, không chỉ một tiêu chí.
- 3 câu INSUFFICIENT_EVIDENCE (pilot-020, 197, 246) chuyển từ trả lời sang từ chối đúng.
- Câu thua: pilot-060, 074 (so sánh), 212 (tình huống), 224 (tra cứu).

## Chi phí (vai trò DEEP)

| | OFF | ON |
|---|---:|---:|
| Số call | 211 | 204 |
| Completion token | 46.904 | 260.201 (≈ 5,5×) |
| Độ trễ trung vị mỗi call | 4,1 s | 14,3 s |
| Độ trễ p90 mỗi call | 12,1 s | 22,3 s |
| `finish_reason=length` | 0 | 0 |

- Không có call nào bị cắt cụt, khác với T109 (một call chạy hết 16.384 token). Rủi ro lặp khi greedy chưa xuất
  hiện ở ngân sách 1024.
- API không tách riêng `reasoning_tokens`; mức tăng completion token cho thấy thinking có hoạt động.
- Câu DEEP chậm hơn khoảng 10 giây mỗi call; câu FAST (phần lớn câu tra cứu) không đổi.

## Giới hạn

- 141 câu dev; xác nhận thêm trên 159 câu held-out (mục dưới).
- Judge là LLM; audit mù (mục dưới) khớp 30/36 nên mức tăng thật có thể nhỏ hơn số judge một chút.
- Temperature 0 với thinking trái khuyến nghị của nhà phát triển Qwen; ở lượt này không gây lỗi.

## Audit mù (19/10, 0 call)

36 mục (18 câu đổi kết quả × 2 arm), xáo trộn, ẩn arm và điểm judge; agent chấm theo gold rồi mới mở khóa.
Khớp judge 30/36. Judge dễ hơn ở 4 mục (2 OFF, 2 ON), khắt khe hơn ở 2 mục (OFF). Theo audit, trên 18 câu này ON
đạt 12, OFF đạt 4 (judge: 14 và 4). Nhóm mục tiêu sau hiệu chỉnh: 0,807 → 0,898 (+0,091), vẫn đạt. Audit phát hiện
đáp án mẫu pilot-057 thiếu Điều 38 k7/2022; user cho phép sửa (T154).

## Held-out (19/10, một lần, `tmp/t151/heldout-v1/`)

Code/config trùng từng byte với freeze dev T151; envelope user duyệt ≤ 1.150 Qwen / ≤ 300 judge.

| | OFF | ON (thinking DEEP) |
|---|---:|---:|
| Strict grounded (143) | 0,769 | **0,860** |
| So sánh + tình huống (103) | 0,709 | **0,806** |
| Tra cứu trực tiếp (40) | 0,925 | **1,000** |
| Câu hành vi đúng (16) | 2 | 3 |
| Verifier FAIL | 11 | 7 |
| Câu lỗi provider | 2 | 1 |

- Thắng 16, thua 6 ở nhóm mục tiêu. **Đạt cả 6 tiêu chí gate.** Mức tăng (+0,097) gần mức dev (+0,114).
- 1/275 call DEEP bị cắt cụt (`finish_reason=length`), được pipeline xử lý; câu lỗi provider vẫn ít hơn OFF.
- Độ trễ DEEP trung vị 3,8 s → 13,3 s; completion token ≈ 6,6×. Độ dài đáp án trung vị 162 → 182 ký tự.
- Arm OFF (0,769 trên 143 câu) khớp với mức V4 + A2 ở T147 (0,748 trên 119 câu đã chạy).
- Đây là lần dùng held-out thứ 3; held-out không còn hoàn toàn "chưa thấy", nhưng chưa từng dùng để tinh chỉnh
  cấu hình thinking.

## Bước tiếp theo (chờ user)

1. ~~Audit mù~~ (xong). ~~Held-out~~ (xong, đạt).
2. **Quyết định của user:** bật thinking DEEP làm mặc định cho cấu hình khóa luận (đổi default runtime, cần cập
   nhật ADR-0105/spec và profile demo), hay giữ opt-in và báo cáo như một biến thể.
3. Ghi độ trễ tăng (~10 s mỗi call DEEP) vào phần đánh giá demo.
