# T109B — Workflow thật và web/SSE qua EmpirioLabs

Ngày11/10/2026. **MEASUREMENT_COMPLETE_WITH_DEFECTS; không đóng T109/C1.**
User duyệt tối đa40 inference; thực tế **36**, không reset counter, không retry
toàn case, không judge/Modal/fallback. Query-time `qwen3-5-4b`, temperature0,
thinking/webfalse, rerank/supportDISABLED. Không sửa prompt/router/retrieval/
benchmark/scorer để đạt smoke. Không đo legal accuracy hoặc superiority.

## Phân tích → plan → todo → thực hiện

T109A chỉ cấp sẵn evidence. T109B dùng runtime thật (AITeamVN + Hybrid/BookRAG),
router thật, căn cứ truy xuất thật và API hiện có. Lát A: test/counter dùng chung
sáu role, journal trước transport. Lát B: audited runtime + entrypoint loopback;
lát C: freeze câu dev trước network, HTTP/browser, receipt và verification.
Business logic nằm ở `rag_engine/workflow/development_smoke*.py`, app chỉ wiring.
Giữ entrypoint thường `apps.api.main:app`, không đổi cách chạy demo của user.

Counter chặn trước attempt41; transport failure chặn inference tiếp theo.
Journal ghi attempt/result/hash, không key, prompt, raw output hoặc raw exception.
Private workflow files giữ câu hỏi/context/draft đã parse để debug, không public
API/SSE; đều dưới tmp ignored. Existing output directory bị từ chối để restart
không lặng lẽ reset cap. **Chỉ dùng một process, không reload/multi-worker.**

## Kết quả từng câu — không phải điểm benchmark

| Case | Nhánh | Output | Workflow giây | Calls | Tokens |
|---|---|---|---:|---:|---:|
| pilot-001: tỷ trọng điểm thi 2010 | Hybrid | ANSWER:60% | 14,579 | 4 | 41.479 |
| pilot-008: loại khỏi GPA ba quy chế | Hybrid | ERROR:PROVIDER_OUTPUT_ERROR | 36,688 | 3 | 68.827 |
| pilot-017: hạng tốt nghiệp/tín chỉ học lại | Hierarchy | ANSWER nhưng kết luận sai | 17,852 | 4 | 47.341 |
| pilot-019: GPA1,35/cảnh báo cá nhân | Hierarchy | ABSTENTION thay vì làm rõ | 81,473 | 13 | 188.687 |
| offscope-weather | General | từ chối ngoài phạm vi | 3,301 | 2 | 2.158 |
| web-improvement | Hierarchy | ANSWER ba quy chế | 53,434 | 6 | 100.929 |
| pilot-002-web-supplement: lưu bài thi 2010 | Hybrid | ANSWER:ít nhất2năm kể từ ngày thi | 14,466 | 4 | 38.839 |

Tổng **488.260tokens**, reasoning0. Cash costUNKNOWN vì chưa khóa đơn giá/
billing receipt; không báo0. Latency lấy stage total, không gồm startup/browser.
Lượt web đầu chồng thời gian với cuối request clarification: khác dự kiến serial,
đã lưu deviation trong summary; không dùng các thời gian này làm latency benchmark.
DEEP ở trace là role budget, **không có nghĩa thinking mode được bật**.

## Lỗi cần khắc phục trước readiness/comparison

1. **Structured generation:** pilot-008 retrieve9evidence, router không fallback;
   generation hai attempts đều finish=stop, transport/envelope thành công, parser
   trả INVALID_JSON; verifier chưa chạy. Snapshot có Q1/Q2. `grounded.py` dùng
   cùng mã cho schema hoặc sai section IDs; receipt không có raw output và không
   có field paths. Chưa đủ chứng cứ để khẳng định chính xác trường/mismatch nào.
   Cần diagnostic phân biệt rõ các rejection xác định, rồi replay/test offline;
   không nới parser hoặc biến lỗi provider thành INSUFFICIENT_EVIDENCE.
2. **Sai áp dụng ngoại lệ nhưng verifier PASS:** pilot-017 đáp “Xuất sắc”. Context
   generation đã có Điều47(7)/2022 (trangPDF50): hạ một hạng nếu học lại vượt5%
   tổng tín chỉ. `7/120×100=5,83%>5%`; với GPA3,70 và giả định đủ điều kiện khác,
   kết luận phải Giỏi. Đây là phát hiện đối chiếu context cụ thể, không là metric
   accuracy toàn tập hoặc human approval. Tìm đúng nguồn không bảo đảm đã dùng
   đúng điều kiện/ngoại lệ; không được dùng verifier PASS làm bằng chứng đúng.
3. **Clarification:** pilot-019 không giữ missing slots ở kết quả cuối, chạy13calls,
   qua grounded review/generation/verifier/repair rồi abstain. Thiếu quy chế/khóa,
   năm học và tiêu chí đơn vị ảnh hưởng kết luận cho cá nhân; cần xem vì sao
   pending bị bác trước generation. Không hardcode GPA/câu/ID; test các biến thể
   thiếu/thừa dữ kiện, lookup đối chiếu nhiều bản và tình huống đủ dữ kiện.
4. **Routing/context cost:** câu học cải thiện đơn giản đi Hierarchy, dùng100.929
   tokens/6calls; câu lookup đơn bản cũng dùng gần39–41ktokens. Ghi nhận diagnostic
   để kiểm policy và trùng context sau khi sửa correctness; không tự cắt evidence,
   đổi model hoặc bật reranker/thinking trong lượt smoke.

## Browser/SSE

Chrome DevTools MCP không có trong phiên; dùng Chromium/Playwright đã cài của
repo, isolated profile, không gắn browser cá nhân. Không sửa frontend/client.
Web đầu backend hoàn tất ANSWER nhưng harness tự viết lỗi `Unexpected end of
JSON input` khi parse SSE; không lưu được raw stream. Harness cũ không bỏ frame
không có data (ví dụ keepalive), đã reproduce/fix offline. Vì không giữ stream
đầu, không khẳng định byte/frame cụ thể gây lỗi. Không gọi lại câu đó.

Replay saved live answer chỉ kiểm UI: nguồnGET200/citation panel/screenshot,
0inference; receipt ghi **NOT_LIVE_SSE**, không dùng thay acceptance live.
Sau đó freeze supplement khác là pilot-002 khi đã dùng32calls, cùng runtime và
cap còn8; không thay/xóa ca lỗi trước. Một submit thật Next3002→API8002→EmpirioLabs:
SSE HTTP200, đủ `status/route/citations/delta/done`, ANSWER, sourceGET200, không
console/pageerror, browser14,681s. Screenshot đã xem: năm2010, citationE1,
Điều43(8), nguồn trang44, trace4calls/38.839tokens đều hiển thị.
Server kiểm thử đã dừng, ports3002/8002 không còn listener. Không mở ra Internet.
SSE delta vẫn là answer sau workflow, chưa phải provider token streaming.

## Receipt và verification

Artifacts ignored tại `tmp/t109b-live-20261011-v1/`: configuration, append-only
attempts,7private workflows, summary, live SSE, browser receipt và screenshots.
SummarySHA256 `4ab923df4042cfe1794bac5f2772ef0f557866b16c6328657725d0c8b91a29bb`.
Initial questionsSHA `35914023566d110e1c036ff6b5d0c69478322ee35e914dd9a29aa3656b3dce52`;
supplementSHA `2c941b2df30e8ac8ac4c200c23df7e0cd9c12aaab69e0aa86661d294dc9b97ed`.
Dataset vẫnSHA `ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`.
Không agent-read/in/sửa `.env`; chỉ runtime opt-in nạp credentials, không serialize.

- RED counter: module absent; RED runtime:2FAIL module absent; GREEN6tests.
- Focused providers/API/counter152PASS/1warning; root1473PASS/1warning,96,57s.
- Thêm3launcher preflight tests sau root: focused9PASS; không gọi API lại.
- Ruff rag/eval/queryAPI + entrypoint PASS; mypy185sourcefilesPASS.
- Mutation cap40→39:2FAIL/4PASS; restore đúng sourceSHA
  `51c1a1f596717e9be75bc6a0180cc3c37a1109f5042d8d2f8e0974a23c2d088e`,9focusedPASS.
- Boundary41, concurrency/allroles, failedattempts, privacy, directory restart,
  disabled-feature/provider preflight và no-opt-in trước credential đều kiểm offline.

Kỹ năng test trước/triển khai từng lát cắt giữ mutation và các ca lỗi thay vì
đánh dấu smoke PASS. Không commit/push thay đổi lẫn trong worktree của user.

## Tiếp theo

T109C: diagnostic parser + sửa chung clarification/áp dụng điều kiện/ngoại lệ
với tests offline, không rule theo candidate IDs. T109/C1 chưa đủ acceptance;
chưa mở T117. Full protocol T110/T115 vẫn cần review; T116 human calibration/
threshold và live DeepSeek cần approval riêng. Không tự dùng4calls còn lại để
chạy thêm phép đo hoặc reset budget sau sửa.
