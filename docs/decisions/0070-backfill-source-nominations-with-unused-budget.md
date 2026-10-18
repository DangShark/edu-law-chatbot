# ADR-0070 — Bảo toàn nominated sources bằng phần ngân sách còn dư

Trạng thái: ACCEPTED_DEVELOPMENT_ONLY,11/10/2026. Lát T109C3-B tiếp nối T109D,
user yêu cầu tiếp tục; không promote web/comparison hoặc thay kiến trúc/model.

## Bằng chứng và quyết định

SourceSelector hiện consolidate riêng từng văn bản với quota chia đều. Scan có
thể đề cử đúng nguồn nhưng consolidation bỏ nguồn ấy, dù context tổng còn dư.
Saved v6 pilot-008: nominees38559bytes, context sau consolidation20847bytes trong
budget36000; nguồn định nghĩa2022 đã đề cử nhưng bị bỏ. Nomination là self-report
relevance, không chứng minh nguồn cần thiết/đủ hoặc kết luận đúng.

- Thêm opt-in `backfill_nominations=True`, chỉ hợp lệ khi có bounded scan và
  `preserve_fitting_nominations=True`; default False. Development source-review
  runtime bật flag này; legacy/default web và native baseline preparation giữ.
- Giữ nguyên mọi Evidence đã được chọn bằng quota cũ. Phần ngân sách **tổng**
  còn dư chỉ được dùng cho whole Evidence đã được scan đề cử, thuộc requested
  documents và chưa selected. Không bổ sung source ngoài nominees, child/node
  suy ra, không cắt body hoặc sửa text/page/provenance/score/native trace.
- Xét missing nominees theo kích thước UTF-8 tăng dần; tie theo nomination order.
  Đây là heuristic bảo toàn được nhiều whole units, **không** là semantic rerank
  hay bảo đảm không mất nguồn dài quan trọng. Append admitted units theo original
  nomination order; giữ relative order của selected units. Không tăng budget.
- Không thêm provider calls, correction/retry/fallback. Sau focus, Hybrid byte
  packing chỉ đổi order nếu toàn context đã vừa tổng budget; kiểm integration
  không mất backfilled source. Pending clarification vẫn chạy trước answer focus.
- Không sửa generator/verifier/prompt/scorer/gold trong lát này. Các semantic
  defects và claim/global flags không nhất quán của T109D vẫn là blockers khác.

## Verification và gate

Independent synthetic RED trước production; test UTF-8, ownership/scope, không
gọi thêm, whole-source identity, tie/order, no-nominee, oversized và legacy.
Ruff/mypy/root và mutation cần qua trước live. Exact replay v6 là diagnostic dùng
saved model selections, không là lượt retrieval mới hoặc held-out score.

Sau đó freeze controls trước bounded non-thinking EmpirioLabs workflows theo
ADR-0068, một case/version, cap40/case, dừng provider failure, giữ mọi lỗi và
NOT_RUN. Không judge/Modal/thinking/fine-tune/ACD. Không sửa source/index hoặc
ngưỡng gate để đóng T109. Source retention PASS không thay full answer/source
review/web readiness; không mở T116/T117 khi blockers vẫn còn.
