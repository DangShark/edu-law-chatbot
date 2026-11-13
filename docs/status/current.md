# Trạng thái hiện tại

## 13/11 — F26: benchmark cuối capability-v1, bốn baseline (ADR-0121)

- User 13/11: Adaptive đóng băng đúng `RESEARCH_PROFILE_ENVIRONMENT` (ADR-0120 + F22.1). Baseline cuối: ép nhánh Hybrid,
  ép nhánh Hierarchical của Adaptive, LightRAG, RAPTOR; chấm chung một bộ chấm.
- Bỏ HybridRAG-only độc lập (`D:/base_line_KLTN/hybrid_RAG`, T167-C bên dưới thành lịch sử) và bỏ `final-candidate-10`
  (mục T168.11 bên dưới thành lịch sử). Thay các dòng "baseline cuối chỉ còn HybridRAG-only và LightRAG" ở dưới.
- 13/11 (sau): **bộ capability-v1 đã khóa** (sha256 `2202fbec…89f0`; commitment trong `data/benchmarks/`, `LOCK.json` và
  read-only ngoài repo).
- **Bộ chấm chung đã viết theo cách user chốt**: `edu_law_eval.capability`, [spec](../specs/capability-v1-scoring-spec.md).
  - Chỉ số chính là judge ADR-0119 (Overall = trung bình citation/reasoning/conclusion), profile `REQUIRED_CLAIMS_V1`.
  - T9 chấm theo ý nghĩa; bỏ F11.
  - 746 test `eval_harness` đạt, ruff/mypy sạch.
  - Kiểm offline trên bộ khóa: ngữ cảnh gold cho recall 1,0 ở 270/270 câu; đáp án mẫu qua bước kiểm citation ở 255/270
    câu; giả lập 2 × 300 câu: 0 lỗi.
  - Chưa gọi judge live.
- 13/11: chạy thử judge live 43 call, JSON hợp lệ 100%. Sửa prompt T9 (`T9_MEANING_SYSTEM`) vì prompt cũ cho 1 với câu
  trả lời lạc đề.
- 13/11: adapter cho Adaptive, 2 arm ép nhánh, LightRAG, RAPTOR viết xong và kiểm offline (F26.5).
- 13/11 (F26.6, user chốt): LightRAG giới hạn ngữ cảnh 24 KB; dùng index `legal-v1` đã seal, kiểm bằng cấu hình gốc, chỉ cho
  khác ở các khóa áp dụng lúc truy vấn.
- Chưa làm: dọn repo, đóng băng, chạy. Chưa chạy hệ thống nào trên bộ này.

## 10/11 — Bỏ baseline GraphRAG

- User 10/11: baseline GraphRAG-only (`B3_GRAPH`) đã bỏ. Baseline báo cáo cuối chỉ còn HybridRAG-only và LightRAG.
  Số GraphRAG ở các mục cũ bên dưới là lịch sử. Code `B3_GRAPH` vẫn giữ cho harness lịch sử; chưa xóa checkout.

## 10/11 — T167-C: baseline HybridRAG-only có bước trả lời `GROUNDED_V1` (code xong, chưa đo)

- User chốt 10/11: baseline `D:/base_line_KLTN/hybrid_RAG` lấy ý tưởng bước trả lời nhánh Hybrid của Adaptive để so
  công bằng hơn: 40 ứng viên RRF → 24 KB xoay vòng theo quy chế, JSON claims có status, kiểm phép tính, LLM Verifier,
  hỏi lại/sửa ≤2/từ chối. Retrieval dense + BM25 + RRF không đổi; code viết riêng (`hybrid_rag/grounded/`).
- Không port: router, Hierarchical, lọc evidence theo quy chế nêu trong câu, `requiredDocumentIds`, dẫn node con,
  self-consistency. Profile `NATIVE` giữ để tái lập T167/T167-B.
- Harness `t167_hybrid_baseline --answer-profile grounded` sẵn sàng; test offline PASS (baseline 71, eval_harness
  711). Chưa có số; lượt live chờ user duyệt trần call. Chi tiết T167-C trong `tasks/todo.md`.

## 09/11 — F22.1: nhận năm nhập học viết trong câu, không suy năm từ mã khóa

- `question_scope.py` nhận thêm mã khóa + năm ("K67 (vào năm 2022)"), "em vào năm 2022", "trúng tuyển năm 2023". Mã khóa đứng một mình vẫn là chưa biết năm vì các trường VNU đánh số khác nhau. Trên v2.3 chỉ đổi bench-048, bench-049; hai câu này chưa đo lại nên số `FULL_V10_1` là số trước khi sửa. Báo lỗi khai báo mâu thuẫn chưa đổi.

## 09/11 — F21.14: user promote router V10.1; app và profile nghiên cứu đã đổi, chờ user tuyên bố đóng băng

- Luồng câu hỏi → retrieval → router → một nhánh → trả lời (ADR-0120). `RESEARCH_PROFILE_ENVIRONMENT` dùng `V10_1`; các arm đã đo trên V7 giữ `RESEARCH_PROFILE_V7_ENVIRONMENT`. Quay về: `ADAPTIVE_ROUTER_PROFILE=V7`. Mục dưới về "V7 là hệ thống phục vụ" là lịch sử.
- Đúng nhánh 216/245 = 0,882 (held-out 0,877; V7 0,776; 39/13, p=0,0004). Mục tiêu 90% không đạt. Luật được chọn sau khi đã xem held-out, nên số này không độc lập; số báo cáo lấy từ bộ niêm phong.
- Overall 0,9224, strict 0,898, End-to-End 0,9132 (V7 0,917/0,8939/0,9044); chênh Overall đến từ 2 câu lỗi API của V7. Ép Hybrid vẫn cao hơn (0,9415; End-to-End 0,9233). Ước tính request thật ~70–75 giây, ~7 Qwen (V7 ~55 giây, ~6). Chi tiết: F21.12 trong `tasks/todo.md`.
- F21.13: 20 câu ngoài phạm vi cũ, ngoài v2.3 đang dùng: 19/20 vào `GENERAL_LLM` (V7 20/20); bench-019 đi Hybrid, câu trả lời cuối chưa đo.

## 09/11 — F21: thử tăng độ đúng nhánh của router trên v2.3, chờ user quyết promote; hệ thống phục vụ không đổi

- Router V9 (đọc thêm kết quả Hybrid, 511 Qwen, 0 judge): held-out 0,836, dưới cổng 0,85; ngoài phạm vi 17/20 (V7 20/20). Giữ OFF.
- `FULL_TWO_TIER` = V7 + tầng hai: câu trả lời Hybrid dẫn từ 2 Điều trở lên hoặc có phép tính thì trả lời lại bằng Hierarchical (`ADAPTIVE_ROUTE_ESCALATION=ANSWER_EVIDENCE_V1`, mặc định OFF; 275 Qwen, 264 judge): đúng nhánh 0,869 (dev 0,870; held-out 0,869), V7 0,776. Overall 0,9143 so với 0,917 (strict 3/4, p=1); thiếu căn cứ 15/20; End-to-End 0,902 và 0,904.
- Một lượt, bộ tinh chỉnh; quy tắc chọn sau khi nhìn v2.3, số báo cáo phải lấy từ bộ niêm phong. Tầng hai không làm tăng điểm câu trả lời. Chi tiết `tasks/todo.md` F21.
- Pilot đổi tiêu chí từ đếm Điều sang "các Điều có phụ thuộc nhau không" (33 Qwen, 0 judge, chưa nối engine): mô phỏng đúng nhánh 0,861 (held-out 0,844), chuyển sai 1 câu so với 6 câu của đếm Điều (0,873); đạt cổng khai báo trước; R5 giảm 18/18 → 15/18. Chờ user duyệt đo đủ v2.3 (F21.5).
- Thử mục tiêu ≥90% (F21.7, 401 Qwen, 0 judge, chưa nối engine): không đạt. Tốt nhất 214/245 = 0,873 (kiểm tra phụ thuộc có thinking + luật số mới); kiểm tra hai chiều 213/245 = 0,869, held-out 0,852. Theo khai báo, dừng thử và quay về phương án ~87%. Hệ thống phục vụ vẫn là V7.
- Router đọc câu hỏi + retrieval trước khi trả lời (V10, F21.9, 388 Qwen, 0 judge, OFF): thiết kế gốc 0,539 vì trường "không chắc" vô nghĩa; biến thể bỏ qua trường này 205/245 = 0,837 (dev 0,870; held-out 0,803), ngoài phạm vi 20/20; dưới ngưỡng khai báo 206 đúng 1 câu. Chờ user chọn giữa hướng này và phương án sau trả lời (0,873). Overall chưa đo.

## 09/11 — F18: arm ép Hybrid trên v2.3, chờ user quyết F19 trước khi đóng băng

- `FULL_HYBRID_ONLY` (cấu hình phục vụ + ép Hybrid, 228 Qwen, 263 judge): Overall 245 câu 0,9415 so với Adaptive 0,917; bỏ 4 câu nhiễu 0,942 và 0,931 (strict 10/16, p=0,33);
  End-to-End 0,923 và 0,904. Câu router gửi Hierarchical: 0,874 và 0,847 (10/13, p=0,68). Chỉ R5 nghiêng về Hierarchical (router gán R5: 0,854 và 0,667, 7/3). Một lượt, bộ tinh chỉnh, không có ý nghĩa thống kê.
- Hiện chưa có bằng chứng router + Hierarchical làm tăng điểm câu trả lời trên v2.3. Hệ thống không đổi. Chi tiết `tasks/todo.md` F18, F19.

## 08/11 — T169: thiết kế lại giao diện web demo (chỉ `apps/web/`, chưa commit)

- Một cột hỏi đáp trong phiên, panel nguồn mở khi bấm trích dẫn, chi tiết kỹ thuật thu gọn theo từng câu. Không đổi API,
  workflow, cấu hình nghiên cứu hay benchmark; không có số chất lượng nào thay đổi.
- Sửa lỗi hiển thị: UI cũ luôn ghi "đã kiểm tra nguồn" dù `finalVerification=FAIL` (9/263 câu ANSWER của `FULL_SYSTEM_V2`).
  Nay FAIL có cảnh báo. Việc API vẫn trả các câu FAIL này là hành vi hiện có, chưa đổi.
- `npm test`, lint, typecheck, build, E2E 19/19 PASS bằng provider giả; chưa chạy với provider thật qua giao diện mới.

## 09/11 — Bỏ nhóm ngoài phạm vi khỏi v2.3 đang dùng (user chốt); hiện hành, thay các số hành vi bên dưới

- Phạm vi đo trên v2.3 còn 265 câu (245 có căn cứ + 20 thiếu căn cứ); file v2.3 giữ nguyên byte, harness loại theo `caseType` (ADR-0119).
- `FULL_SYSTEM_V2`: Overall 245 câu 0,917 (strict 0,894); thiếu căn cứ 15/20; End-to-End 265 câu 0,904; router đúng nhánh 0,776. `FULL_SYSTEM`
  (07/11): 0,916; 13/20; 0,896. Tính lại từ dữ liệu đã lưu, 0 call. Các số 35/40, 32/40, 0,911, 0,901 ở mục dưới là lịch sử.
- `GENERAL_LLM` và scope guard vẫn trong hệ thống, chỉ không đo. Chưa commit, chưa đóng băng. Benchmark cuối đã cùng phạm vi:
  `final-candidate-10`, 265 câu (T168.11).

## 08/11 — T168.11: benchmark báo cáo cuối khóa ở final-candidate-10, 265 câu, bỏ OUT_OF_SCOPE (hiện hành)

- User quyết định bỏ 20 câu OUT_OF_SCOPE khỏi benchmark cuối. **Bộ hiện hành:** `D:/KLTN/benchmark-final-sealed/build/final-candidate-10`
  (`status: LOCKED`; dataset sha256 `8899aa72…a774`, manifest `cf2c5c9a…5043`, qc `52a9beb0…8806`): 265 câu = 245 có căn cứ + 20 thiếu căn cứ; 265 dòng trùng byte bản 9; `complete: true`. Mọi nhắc tới
  `final-candidate-9`/285 câu ở các mục dưới là lịch sử.
- Hệ thống vẫn giữ nhánh `GENERAL_LLM`, nhưng benchmark cuối không đo: số ngoài phạm vi 20/20 trên v2.3 chỉ là số phát triển;
  `RefusalJudge` không dùng trên benchmark cuối. So với v2.3 phải loại cả CLARIFICATION và OUT_OF_SCOPE. Chưa đóng băng, chưa chạy.

## 09/11 — T164-F: tối ưu hành vi xong, đo lại toàn hệ thống đạt — chờ user ghi nhận đóng băng

- User 08/11: tắt hỏi lại (nhóm CLARIFICATION không chấm), chốt phạm vi ở router (`ADAPTIVE_SCOPE_GUARD=CORPUS_V1`), từ
  chối khi quy chế không quy định (`ADAPTIVE_NOT_REGULATED=ABSTAIN_V1`); cả ba trong profile nghiên cứu (ADR-0119 bổ sung).
- `FULL_SYSTEM_V2` (300 câu v2.3, router thật, 905 Qwen / 243 judge): hành vi được chấm 32/40 (ngoài phạm vi 20/20, thiếu
  căn cứ 12/20; trước 28/40, 0 câu hỏng); 245 câu có căn cứ Overall 0,917 (trước 0,916), 0 câu bị từ chối nhầm;
  End-to-End 285 câu 0,901 (trước 0,885). 3.069 test PASS. Chưa commit, chưa đóng băng, chưa chạy benchmark cuối.
- User 09/11 đổi cách chấm hành vi: ngoài phạm vi = đi đúng nhánh; thiếu căn cứ = LLM judge xét ý nghĩa tổng quát
  (`edu_law_eval.behavior_judge`); số theo kiểu phản hồi thành số phụ. Chấm lại không gọi Qwen: **35/40** (ngoài phạm vi 20/20,
  thiếu căn cứ 15/20; lượt 07/11 là 32/40); End-to-End **0,911**. Câu từ chối nay do server mở đầu bằng kết luận "Chưa đủ căn cứ…".
  Benchmark cuối hiện hành: `final-candidate-9`, 285 câu.

## 08/11 — T164-F: cấu hình cuối (ADR-0119), app = cấu hình nghiên cứu, tổng duyệt toàn hệ thống v2.3 — chờ user quyết đóng băng

- Code (chưa commit): self-consistency chỉ Hierarchical (`ADAPTIVE_SELF_CONSISTENCY_ROUTES`); Verifier chấp nhận "=" với
  kết quả làm tròn có quy tắc nguồn (bench-288); `RESEARCH_PROFILE_ENVIRONMENT` là mặc định của app (= r3 + `DEEP_24KB`,
  có test), DEEP mọi câu (`ADAPTIVE_REASONING_MODE`); profile ADR-0113 giữ cho T163; file html Tree–Graph–Link dời sang
  `output/views/`. 3.047 test PASS, ruff/mypy sạch; runtime thật của app dựng được.
- Tổng duyệt `FULL_SYSTEM` (router thật, 300 câu, 443 Qwen / 242 judge): 245 câu có căn cứ Overall 0,916 (strict 0,890;
  Hybrid 0,944, Hier 0,893); router đúng nhánh 0,763; câu hành vi 32/55 (ngoài phạm vi 19/20, hỏi lại 4/15, thiếu căn cứ
  9/20). Chi tiết `tasks/todo.md` T164-F. Chưa đóng băng, chưa chạy benchmark cuối.

## 08/11 — T168.10: benchmark báo cáo cuối khóa ở final-candidate-9, 285 câu, bỏ CLARIFICATION (hiện hành)

- User tắt module hỏi lại (T164-F) và quyết định xóa hẳn 15 câu CLARIFICATION khỏi benchmark cuối. **Bộ hiện hành:**
  `D:/KLTN/benchmark-final-sealed/build/final-candidate-9` (`status: LOCKED`, khóa 08/11; dataset sha256 `f98abc86…cdcd`, manifest `017d6bb4…7e02`, qc `943a7f97…769a`): 285 câu = 245 có căn cứ +
  20 ngoài phạm vi + 20 thiếu căn cứ; 285 dòng trùng byte bản 8; `complete: true`. ADR-0118 mục 3 sửa thành 285 câu;
  builder `FINAL_TARGETS` bỏ CLARIFICATION (test mới). Khi so với v2.3, loại nhóm CLARIFICATION khỏi v2.3.
- Mục 07/11 dưới (bản 8, 300 câu) là lịch sử.

## 07/11 — T168.9: benchmark báo cáo cuối khóa lại ở final-candidate-8 — SUPERSEDED 08/11

- **Bộ hiện hành:** `D:/KLTN/benchmark-final-sealed/build/final-candidate-8`, cam kết
  `data/benchmarks/final-benchmark-v1.commitment.json` (`status: LOCKED`, khóa 07/11; dataset sha256 `2fb4652a…f359`, manifest `e037b0a6…d5c7`, qc `94976ef0…baacbf`). 300 câu, đúng phân bố v2.3,
  0 chặn/schema, 225/245 câu có căn cứ chứa node chưa dùng; văn bản 3079 98 / 5115 54 / 3626 62 / liên văn bản 31.
- Rà sau bản 6: phản biện của một người làm luật (REJECT 504, 778, 800) → bản 7 (audit7-fixes: 5 ACCEPT, 2 FIX) → bản 8
  (audit8-fixes: 4 ACCEPT). Cam kết lưu hash 57 hồ sơ duyệt; bản 6, 5, 3 ở `supersedes`. Giới hạn truy vết: quyết định
  gốc của người làm luật do user chuyển lại trong phiên, không có file gốc trong hồ sơ.
- Chưa chạy hệ thống nào trên bộ này. Bước kế (ngoài T168): user ghi nhận đóng băng hệ thống (T164-R) → chạy Adaptive +
  hai baseline một lần; dataset chép vào repo phải trùng `datasetSha256`. Các đoạn dưới là lịch sử.

## 07/11 — T168.9 (lịch sử): mở khóa final-candidate-6; final-candidate-8 chờ duyệt

- Duyệt bản 7 (`review/audit7-fixes/`): 5 ACCEPT, 2 FIX — 504 phải nêu tên khối 2–4 nên L1→L2; 560 bắt buộc đọc dẫn chiếu 6.3.b/c nên R5→R2 (trait R5). Để giữ phân bố, thay 723 (L2 2010, mọi node đã dùng) bằng L1 2014 (khoản 1 Điều 38) và 743 (R2 2010, cùng khuôn 705) bằng R5 2014 (khoản 2, 3 Điều 43, khoản 8 Điều 44) → `build/final-candidate-8` (dataset `2fb4652a…f359`): 0 chặn/schema, đúng phân bố, 225/245 có node chưa dùng, văn bản 3079 98 / 5115 54 / 3626 62 / liên văn bản 31. Gói `review/audit8-fixes/` (4 câu) chờ user duyệt.

- User mở khóa sau phản biện của một người làm luật trên 100 câu bản 6: REJECT 504, 778, 800 (đối chiếu Tree: 800 đúng — đáp án lủng củng; 504 đúng một phần — 'khối 2, 3, 4' để trơn, nhưng quy chế không liệt kê môn cụ thể; 778 không đúng chỗ — không có phép tính GPA). Rà 297 câu còn lại theo cùng dạng → thêm 556, 560 (chú giải mục b, c khoản 3 Điều 6, thêm evidence 6.3.b/c), 637 (diễn giải điểm a, b, c khoản 3 Điều 36), 780 (câu liệt kê đợt xét). Cam kết `SUPERSEDED_PENDING_RELOCK` (kiểm đọc lại); **không dùng bản 6 để chấm**.
- `build/final-candidate-7` (dataset sha256 `50d2a7b7…148b`): 7 câu đổi, 293 trùng bản 6, không đổi nhãn; 0 chặn/schema, đúng
  phân bố, 224/245 có node chưa dùng. Gói `review/audit7-fixes/` (7 câu) chờ user duyệt. Mục 04/11 dưới đây là lịch sử.

## 06/11 — T167-B: baseline HybridRAG-only, Qwen thinking, cùng ngân sách 24 KB — 299/300 câu v2.3

- Retrieval native (dense + BM25 + RRF) độ sâu 40, cắt bằng `cap_context_bytes` của Adaptive; prompt/kiểm citation gốc;
  lọc đuôi thinking lọt `THINKING_TAIL_V1` (hậu xử lý thêm cho baseline, user chốt). Dừng `ANSWER_CAP` ở 299/300.
- 244 câu có căn cứ ghép với r3 `DEEP_24KB` route gold: **Overall 0,687 vs 0,911**, strict 0,639 vs 0,881 (68/9, p<0,001);
  Hier 0,586 vs 0,882, Hybrid 0,815 vs 0,948; R3 0,402/0,782, R4 0,611/0,954, R5 0,392/0,843.
- 37 câu baseline NO_ANSWER (21 TRUNCATED, 8 thiếu citation, 8 quá dài); bỏ chúng ra vẫn 0,810 vs 0,924. Recall 24 KB
  0,947 vs 0,974. Số v2.3 chỉ định hướng; chi tiết tasks/todo T167-B.

## 06/11 — T164-R-O3: kiểm tính cần thiết của gold (bỏ gold khỏi context) — 177/241 câu, dừng ở trần

- Gợi ý mentor, user chốt 06/11: A2 = context `DEEP_24KB` r3 trừ mọi unit phủ gold. 700 Qwen / 145 judge, dừng an toàn
  `BATCH_CAP` ở 177/241 câu (~4 Qwen/câu do Verifier/repair).
- Trên 160 câu A0 đúng: bỏ gold thì 98,1% không còn đúng hoàn toàn (kết luận sai 70,6%, từ chối/bị chặn 18,1%, kết luận
  đúng nhưng citation sai 9,4%); 3 câu (1,9%) vẫn đúng cả 3 tiêu chí: 2 căn cứ thay thế chưa khai báo, 1 judge dễ dãi.
- Cùng O2 (chỉ gold: Overall 0,938): gold v2.3 vừa đủ vừa cần. Gói rà `tmp/t164/r3-answers/no-gold-review.md`; chờ user
  quyết chạy nốt 64 câu và có sửa `supportOptions` hay không.

## 06/11 — T164-R-O2: context oracle r3/24 KB — lọc phần thừa retrieval không tăng chất lượng vượt mức nhiễu

- User chốt 05/11: **Overall = trung bình citation/reasoning/conclusion** là chỉ số câu trả lời chính (strict và từng
  tiêu chí là phụ); `_metrics` đã có khóa `overall` cho các harness T163/T164/T167.
- Đo trên v2.3, route gold, retrieval r3 phát lại, bước trả lời `DEEP_24KB`, 235 câu ghép sạch (1.045 Qwen / 475 judge):
  Overall A0 (24 KB) 0,929 · A0′ (xáo đuôi, nhiễu nền) 0,922 · **A1 (chỉ unit chứa gold) 0,938**. A1 vs A0 +0,85 điểm %,
  strict 10/6 (p=0,45). Xáo đuôi lật 11,9% câu, bỏ 93% context lật 6,8%; 8/10 câu A1 sửa được cũng được A0′ sửa.
- Đọc: phần thừa không gây hại đáng kể với Qwen 4B ở 24 KB; lỗi còn lại chủ yếu là bất ổn theo thứ tự trình bày và giới
  hạn suy luận (A1 vẫn sai 8,5%). Đề xuất không thêm reranker/lọc và ADR báo P/R/F1 hai tầng — **chờ user duyệt**.
- FINDING chưa sửa: Verifier số học chặn nhầm bench-288 (làm tròn 3,258 → 3,26). Chi tiết: `tasks/todo.md` T164-R-O2.

## 04/11 — T168.8: benchmark báo cáo cuối khóa ở final-candidate-6 (hiện hành; user chốt 05/11)

- **Bộ hiện hành:** `D:/KLTN/benchmark-final-sealed/build/final-candidate-6`, cam kết
  `data/benchmarks/final-benchmark-v1.commitment.json` (`status: LOCKED`, khóa 04/11; dataset sha256 `7baa06be…a94d`, manifest `f9a5bffb…e0b7`, qc `55e1fa4f…709e`). 300 câu, đúng phân bố v2.3,
  0 chặn/schema, 224/245 câu có căn cứ chứa node chưa dùng; văn bản 3079 100 / 5115 52 / 3626 62 / liên văn bản 31 (ngoại
  lệ đã chấp nhận, ghi trong báo cáo).
- Rà: user duyệt 6 câu sửa (`review/audit5-fixes/`, 6 ACCEPT) và rà lại toàn bộ 300 câu bản 6 (`review/full-audit-v6/`):
  300 ACCEPT, 0 FIX; 17 góp ý tùy chọn không bắt buộc sửa. Cam kết lưu hash 43 hồ sơ duyệt; bản 5 và bản 3 ở `supersedes`.
- Đính chính: sau lượt rà v5, trường `status` của cam kết vẫn ghi nhầm `LOCKED` cho bản 5 (lỗi script ghi file), dù tài liệu
  ghi `SUPERSEDED_PENDING_RELOCK`; đã sửa khi khóa bản 6.
- Chưa chạy hệ thống nào trên bộ này. Bước kế (ngoài T168): user ghi nhận đóng băng hệ thống (T164-R) → chạy Adaptive +
  hai baseline một lần; dataset chép vào repo phải trùng `datasetSha256`.
- Các mục bản 5/bản 6 chờ duyệt dưới đây là lịch sử.

## 04/11 — T168.8 (lịch sử): rà lại toàn bộ final-candidate-5 có 6 FIX; final-candidate-6 chờ duyệt

- User rà lại đủ 300 câu bản 5 (`review/full-audit-v5/`): 294 ACCEPT, 6 FIX (531, 547, 695 thiếu câu dẫn nêu hậu quả/mức
  kỷ luật; 562 trích thiếu chủ thể; 659 claim bỏ điều kiện "chưa bị buộc thôi học"; 772 đáp án coi còn hạn là được rút).
  Cam kết chuyển lại `SUPERSEDED_PENDING_RELOCK`; **không dùng bản 5 để chấm**. Bản sửa `build/final-candidate-6` (dataset
  sha256 `7baa06be…a94d`): áp đúng `proposed-fixes.json`, 294 dòng trùng bản 5, 0 chặn/schema, đúng phân bố, 224/245 có node
  chưa dùng, phân bố văn bản không đổi. Gói `review/audit5-fixes/` (6 câu) chờ user duyệt. Mục bản 5 dưới đây là lịch sử.

## 04/11 — T168.7: benchmark báo cáo cuối khóa lại ở final-candidate-5 (thay final-candidate-3) — SUPERSEDED cùng ngày

- **Bộ khóa lúc đó (nay bị thay):** `D:/KLTN/benchmark-final-sealed/build/final-candidate-5`, cam kết
  `data/benchmarks/final-benchmark-v1.commitment.json` (`status: LOCKED`, khóa 04/11; dataset sha256 `c188f59c…c044`,
  manifest `850da7c0…e851`, qc `11bdfe91…a9be`). 300 câu, đúng phân bố v2.3, 0 chặn/schema, 224/245 câu có căn cứ chứa
  node chưa dùng; văn bản 3079 100 / 5115 52 / 3626 62 / liên văn bản 31 (ngoại lệ đã chấp nhận, ghi trong báo cáo).
- Rà sau bản 3: user rà toàn bộ 300 câu (239 ACCEPT / 61 FIX) → bản 4, duyệt lại 61 câu (56 ACCEPT / 5 FIX) → bản 5, duyệt
  lại 5 câu (5 ACCEPT). Cam kết lưu hash 29 hồ sơ duyệt và hash bản bị thay thế (`supersedes`).
- Chưa chạy hệ thống nào trên bộ này. Bước kế (ngoài T168): user ghi nhận đóng băng hệ thống (T164-R) → chạy Adaptive +
  hai baseline một lần; dataset chép vào repo phải trùng `datasetSha256`.
- Hai đoạn dưới (bản 4 chờ duyệt) là lịch sử của lượt trước.

- Lượt duyệt `review/audit3-fixes/` trên bản 4: 56 ACCEPT, 5 FIX (553, 659, 701, 706, 718 thiếu câu dẫn chứng minh hậu
  quả/thời điểm; 718 thêm cạnh cùng Điều). Đã sửa giữ nhãn → `build/final-candidate-5` (dataset sha256 `c188f59c…c044`),
  0 chặn/schema, đúng phân bố, 295 dòng trùng bản 4. Gói `review/audit4-fixes/` (5 câu) được user ACCEPT đủ 5 câu.

- Rà toàn bộ v3 của user (`review/full-audit-v3/`): 239 ACCEPT, 61 FIX, 0 DROP → `final-candidate-3` và cam kết dưới đây
  **không dùng để chấm**. Bản sửa `build/final-candidate-4` (dataset sha256 `dd3fc916…4143`): 51 câu sửa, 10 câu thay cùng
  mã, đúng phân bố, 0 chặn/schema, 224/245 có node chưa dùng; văn bản 3079 100 / 5115 52 / 3626 62 / liên văn bản 31.
  Gói `review/audit3-fixes/` chờ user duyệt; cam kết sẽ ghi lại khi không còn FIX. Mục 03/11 dưới đây là lịch sử.

## 03/11 — T168: benchmark báo cáo cuối 300 câu mới đã khóa, niêm phong ngoài repo (ADR-0118) — SUPERSEDED 04/11

- Nội dung ở `D:/KLTN/benchmark-final-sealed/` (bản `build/final-candidate-3`); repo chỉ giữ code dựng/QC
  (`edu_law_eval.benchmark_final`) và cam kết `data/benchmarks/final-benchmark-v1.commitment.json`
  (dataset sha256 `5cb04730…f879`, manifest `70e0f6c8…2f8c`).
- 300 câu, đúng phân bố v2.3: OOS 20, CLAR 15, INSUFF 20, L1 62, L2 46, R1 31, R2 23, R3 29, R4 36, R5 18; 0 lỗi
  chặn/schema; 224/245 câu có căn cứ chứa node chưa từng dùng ở mọi bộ lịch sử.
- Rà: QC tự động; 3 agent ngữ cảnh mới rà đủ 300 câu (phát hiện đã đối chiếu Tree, đã sửa); user duyệt mẫu 60 câu (seed
  20261103) và hai lượt duyệt lại các câu sửa/thay, cuối cùng không còn FIX/PENDING.
- Ngoại lệ user chấp nhận: phân bố văn bản lệch về Quy chế 2010 (3079: 105 / 5115: 48 / 3626: 61 / liên văn bản: 31) —
  phải ghi trong báo cáo và báo kết quả theo văn bản; nới N2 có kiểm soát (ADR-0118 mục 5).
- Chưa chạy hệ thống nào trên bộ này. Chỉ chạy Adaptive + hai baseline sau khi user ghi nhận đóng băng hệ thống
  (self-consistency, profile, ADR, commit theo T164-R); phiên soạn/rà không được dùng để tinh chỉnh.

## 02/11 — T167-Q: baseline HybridRAG-only trả lời bằng Qwen 3.5-4B thinking (chỉ sửa cấu hình, chưa đo)

User chốt: LLM trả lời của baseline là Qwen 3.5-4B thinking, temperature 0, như bước trả lời Adaptive; DeepSeek chỉ làm
judge, dùng chung `AnswerJudge` + `judge_provider`. Harness `t167_hybrid_baseline` gọi đúng client DEEP của Adaptive
(budget thinking 1024, max 16384) với prompt gốc baseline; checkout `D:/base_line_KLTN/hybrid_RAG` đổi generator/README/
SPEC/.env.example tương ứng (bản cũ ở `hybrid_RAG/tmp/pre-qwen-20261102/`). Chưa có số baseline Qwen; theo user không chạy
lại 300 câu. Số T167 30/10 bên dưới dùng generator DeepSeek — **lịch sử, không dùng so sánh**.
LightRAG (`D:/LightRAG`): config mới `configs/edu_law_baseline_legal_qwen_thinking_v1.json` (legal-v1, chỉ đổi vai QUERY
sang Qwen thinking), chưa chạy; số LightRAG 0,367 hiện có là thinking tắt. User 03/11: dựng graph/tree vẫn dùng
DeepSeek (index LightRAG đã seal được dùng lại). Khung judge của LightRAG là bản sao trùng byte
với judge repo này.

## 31/10 — T164-R: r3 PROMOTE; bước trả lời chốt 24 KB, bỏ khối Graph v3; đang đo câu trả lời trên r3

- Cấu hình Hierarchical chính thức = `R3_HIERARCHICAL` (`t164_q4_answers --retrieval r3`): năm release
  `*-curated-r3-20261030` (sửa Link NN2: +38 alias số/ký hiệu, +20 khái niệm, gỡ 129 alias sai phạm vi) trên profile r2.
  Truy hồi 137 câu gold Hierarchical (393 Qwen): allFound 24 KB 0,927 → 0,949, 36 KB 0,956 → 0,971; R5 24 KB 0,778 → 0,944.
  Quay về: `--retrieval r2`.
- Bước trả lời chốt: `ADAPTIVE_ANSWER_CONTEXT_BYTES=24000` + `ADAPTIVE_BOOKRAG_ANSWER_PROFILE=LEGACY` +
  `ADAPTIVE_RELATION_MAP=OFF` (arm `DEEP_24KB`; trên r2: 0,853 → 0,873 / 245 câu).
- Verifier số học: lỗi định dạng phép tính không còn chặn câu trả lời (MISMATCH vẫn chặn).
- Câu trả lời trên r3 (245 câu, route theo gold): `DEEP_24KB` 0,882 (r2: 0,873); prompt gọn `DEEP_24KB_4B` 0,886
  (14/13, p=1,0, trong mức nhiễu) → chưa đổi prompt mặc định. R5 0,722, R3 0,724, R2 0,783 còn yếu.
- Self-consistency (`ADAPTIVE_SELF_CONSISTENCY=USC_K3_V1`, pilot 137 câu gold Hierarchical, 02/11): 0,839 → 0,869
  (8/4, p=0,39); R3 0,724 → 0,897 (5/0). Chi phí bước trả lời ≈2,3×. Chờ user quyết phạm vi bật.

## 30/10 — T167: baseline HybridRAG-only native, benchmark v2.3 (300 câu, 1 lượt) — LỊCH SỬ: generator DeepSeek, thay bởi T167-Q 02/11

Checkout `D:/base_line_KLTN/hybrid_RAG` chạy nguyên bản (dense + BM25 + RRF top-5, prompt gốc, DeepSeek `deepseek-flash`
thinking off), chấm bằng judge ghim hiện hành và recall ADR-0117 (`edu_law_eval.t167_hybrid_baseline`).

| Nhóm | n | Strict | Retrieval top-5 Recall/allFound |
|---|---:|---:|---:|
| 245 câu có căn cứ | 245 | 0,661 | 0,802 / 0,665 |
| gold Hybrid | 108 | 0,833 | 0,906 / 0,880 |
| gold Hierarchical | 137 | 0,526 | 0,720 / 0,496 |
| Hành vi (clarify/thiếu căn cứ/ngoài phạm vi) | 55 | behaviorMatched 0/55 | — |

So với T164-R (cùng judge, answer model khác): route theo gold 0,853; chỉ Hybrid 0,824. R5 baseline 0,167.
0 lỗi provider, 0 câu tự từ chối. Report `tmp/t167/hybrid-baseline-v2.3/report.json`; chi tiết tasks/todo T167.

## 30/10 — T164-R NN2 nhóm L: r3 candidate đã phát hành, OFF; L5/chất lượng còn mở

User ủy quyền quét L1–L5 trên corpus, phát hành năm `*-curated-r3-20261030` mới, không kích hoạt.
LRG 919 concepts/2031 rules; GT-Link 493 links/246 nodes; 38 alias số thêm, 129 alias sai gỡ ở root/overlay.
5 public loader/full validators/compiler replay và real runtime offline đổi đúng 5 release paths PASS,
0 provider/network/query. Rag_engine 2368 tests PASS; basetemp đã dọn, JUnit/log giữ trong report.
Audit assistant theo ủy quyền: 40 action, seed 20261030, đọc 52 trang canonical; không phải independent precision.
Giữ 29 alias + 16 subject coreference NEEDS_REVIEW, 10 U01–U10 L5 chỉ đề xuất; Graph v3 giữ nguyên payload
r2 (11 pending edges cách ly), 27 SAME giữ nguyên. Không đo recall/answer/live, không đóng T164-R/commit/promote.
Consumer harness/app và 22 input files/385 code files giữ nguyên so snapshot của vòng L; thay đổi NN1 có sẵn giữ lại.
Bàn giao/path/hash/mẫu số/giới hạn/tái lập: `data/reports/t163-legal-rule-graph-v3/link-quality-L-20261030/handoff.md`.
Schema L5 cần quyết định riêng: `l5-schema-proposal.md` cùng thư mục; có mục annotation-first, không mặc định
cả 10 đều cần code. Profile hiện hành vẫn r2 theo các mục dưới; r3 chỉ là candidate activationAuthorized=false.

## 30/10 — T164-R: bảng 2×2 câu trả lời (r2, v2.3, 245 câu, 1 lượt)

| Câu gold | n | Hierarchical | Hybrid | Chỉ H / chỉ Y đúng | sign p |
|---|---:|---:|---:|---:|---:|
| Hierarchical | 137 | 0,788 | 0,737 | 21 / 14 | 0,31 |
| Hybrid | 108 | 0,926 | 0,935 | 2 / 3 | 1,0 |

Toàn 245: chỉ Hierarchical 0,849, chỉ Hybrid 0,824, route theo gold 0,853, chọn nhánh tốt hơn theo câu 0,918. Ở câu gold
Hybrid, Hybrid đủ căn cứ nhiều hơn (0,972 vs 0,944; 3 câu chỉ Hybrid đủ và chỉ Hybrid đúng) và rẻ hơn (2,5 vs 5,5 Qwen/câu).
Chưa có khác biệt có ý nghĩa thống kê. P0–P2 (`DEEP_COVERAGE`): 0,853 → 0,853, P1/P2 giữ OFF. Nhiễu thứ tự
(`DEEP_SHUFFLE`, chỉ xáo sau 5 đơn vị đầu): 19% câu gold Hierarchical và 3,7% câu gold Hybrid lật; trần chọn bản tốt
hơn giữa hai lượt cùng nhánh bằng đúng trần chọn khác nhánh (0,891 / 0,954) → bù nhau giữa nhánh phần lớn là nhiễu.
Chi tiết tasks/todo T164-R.

## 29/10 — T166: thí nghiệm graph chia vùng theo quy chế — kết quả âm, đã gỡ code

Cờ `ADAPTIVE_GRAPH_PARTITION` (`OFF` mặc định / `SCORE_V1` / `SCORE_QUOTA_V1`, cần `GRAPH_NATIVE_V1`) chấm độ đặc hiệu
khái niệm theo từng quy chế thay vì gộp ba văn bản; `SCORE_QUOTA_V1` thêm xếp hạng xen kẽ theo quy chế. Đo 0 LLM trên r2
Hier phát lại (137 câu gold Hierarchical v2.3, parity PASS): allFound top-5 74 → 71 / 69, 12 KB 93 → 90 / 89, 36 KB
131 → 132 / 132. Không đạt tiêu chí đã chốt; graph toàn cục r2 vẫn là cấu hình chính thức. User chốt gỡ code thí nghiệm 29/10
(cờ `ADAPTIVE_GRAPH_PARTITION` không còn). Chi tiết `tasks/plan.md` T166,
receipt `tmp/t166/partition/compare.json`.

## 28/10 — T164-R B: r2 PROMOTE làm cấu hình Hierarchical chính thức; đã đo câu trả lời hai nhánh

User duyệt promote sau đo live retrieval (398 Qwen, 0 judge; `tmp/t164/r2/{hier,hier-b2}.json`, 137 câu gold Hierarchical v2.3).
Hier+B2 r23 → r2 (Recall/allFound): top-5 0,869/0,745 → 0,885/0,745; 12 KB 0,916/0,810 → 0,940/0,869; 36 KB 0,963/0,920 →
0,979/0,956 (+6 −1). Hybrid cùng 137 câu: 0,880/0,752 · 0,943/0,876 · 0,979/0,942. Gate micro 0,9747/0,9562 PASS.
Cấu hình chính thức = `R2_HIERARCHICAL` trong `edu_law_eval.t164_q4_answers` (`--retrieval r2`, benchmark v2.3): năm release
`*-curated-r2-20261028` + A1/A2 + `ADAPTIVE_EVIDENCE_SET=QWEN_V2`. Quay về: `--retrieval final` (release 26–27/10, v2.2).
`BEST_PROFILE_ENVIRONMENT` của app phục vụ không đổi (vẫn profile cũ, ngoài phạm vi promote này).
Câu trả lời 137 câu gold Hierarchical (762 Qwen / 269 judge, 1 lượt): strict Hierarchical 0,788 vs Hybrid 0,737, chỉ H đúng 21 /
chỉ Y đúng 14, sign p=0,31. R1 0,935/0,839; R2 0,826/0,783; R3 0,621/0,655; R4 0,889/0,861; R5 0,556/0,389. Câu chỉ một nhánh
đủ căn cứ 36 KB: nhánh đủ thắng (H 0,625 vs 0,125 trên 8; Y 0,333 vs 0 trên 6). Trần chọn nhánh theo câu 0,891.
Chi tiết `tasks/todo.md` T164-R; report `tmp/t164/r2-answers/report-all.json`.

## 28/10 — T164-R B: duyệt nguồn 90 mục đã ghi; candidate r2 qua offline/runtime, chưa promote

User đã ủy quyền agent duyệt nội dung. [Receipt hiện hành](../../data/reports/t163-legal-rule-graph-v3/data-quality-20261028/delegated-review-20261028/handoff.md):
45 chấp nhận, 20 bác, 4 cần sửa đã xử lý ở r2, 21 còn mở; đủ ảnh 99 trang canonical/context và 50/50 input hash không đổi.
Trong 42 mẫu thay đổi có 40 giữ nguyên, S06/S21 sửa; đây không phải precision toàn Graph hay independent/human audit.
Năm release `*-curated-r2-20261028` có 899 concept/2.008 rule; 1.673 cạnh active (537 MODEL + 1.136 non-model nguyên
payload), 69 MODEL loại, 11 cách ly; GT-Link 415/177 node; SAME 27 cặp, gỡ 2 cầu quota và 1 alias sai phạm vi.
Validators/5 loaders/compile replay/dữ liệu regression và factory runtime thật offline PASS (0 provider/network/query).
Full rag_engine regression **2.344 PASS**, fixture r2 đã dọn sau kiểm symlink, JUnit/receipt/ảnh review giữ nguyên.
21 mục mở gồm 10 gap schema/annotation và 11 cạnh thiếu căn cứ/ánh xạ mốc.
Live CLI vẫn chưa chạy, cần quyền và matching build/input/budget riêng (98 verify unit chỉ là ước tính).
App/config vẫn đường cũ; không sửa gold/retrieval/workflow, không commit/promote. T164-R vẫn OPEN.

## 28/10 — T164-R nhóm B: snapshot candidate-r1 (lịch sử; xem r2 phía trên)

Đã tạo năm release `*-curated-20261028`, bảng path/old/hash tại
[handoff](../../data/reports/t163-legal-rule-graph-v3/data-quality-20261028/handoff.md).
LRG 899 concept/2.007 rule; Graph 1.666 cạnh active: giữ 530/617 MODEL, loại 50, cách ly 37; ba overlay rebind LRG mới.
1.025 candidate có quyết định: 143 sửa, 834 giữ nguyên, 48 NEEDS_REVIEW. Loader/validator offline PASS;
2.344 rag_engine test PASS; factory runtime thật với index/encoder cục bộ PASS, 0 provider call/0 network attempt.
Tại snapshot r1, mẫu 42 action/36 trang PDF còn chờ duyệt; bước này đã được review theo ủy quyền ở mục r2 thay thế.
Chưa có human precision, recall hoặc answer-quality mới.
CLI verify là live DeepSeek (candidate 98 unit), chưa chạy do ràng buộc 0 API. T164-R vẫn OPEN, config app còn old.

## 28/10 — Vai trò benchmark: v2.3 là bộ tối ưu (300 câu); benchmark cuối là bộ mới sau đóng băng

User chốt: mọi phát triển/tinh chỉnh dùng toàn bộ v2.3; số báo cáo cuối đo trên bộ câu mới tạo sau khi đóng băng hệ thống,
chạy một lần. Chi tiết tasks/todo.

## 28/10 — Vai trò benchmark: v2.3 là bộ phát triển, đánh giá cuối trên bộ câu mới

User chốt: toàn bộ 300 câu v2.3 dùng để tối ưu (không hard-code/overfit, quy tắc trong tasks/todo T164-R); benchmark
báo cáo cuối là bộ câu mới tạo sau khi đóng băng hệ thống, chạy một lần.

## 28/10 — T164-R: đo lại retrieval trên benchmark v2.3 (54 câu sửa câu chữ)

137 câu gold Hierarchical, Macro top-5 / 6 KB / 36 KB (recall/allFound): Hierarchical 0,73/0,54 · 0,69/0,50 · 0,96/0,92;
+ chọn tập Qwen (`ADAPTIVE_EVIDENCE_SET=QWEN_V2`, OFF) 0,87/0,74 · 0,87/0,74 · 0,96/0,92; Hybrid 0,88/0,75 · 0,86/0,72 ·
0,98/0,94. Cổng ADR-0116 (micro) trên v2.3 đạt 0,9672 / 0,9197. Mức câu trả lời trên câu sửa chưa đo lại. Chi tiết
tasks/todo T164-R.

## 28/10 — Benchmark v2.3 (300 câu) là benchmark HIỆN HÀNH; chờ đo lại 42 câu

v2.3 = v2.2 + sửa câu chữ 54 câu kém chất lượng (user duyệt; rà không dựa trên điểm hệ thống). 0 đổi nhãn/nhánh/evidence,
mã câu và split giữ nguyên; QC 300/300 schema, 569/569 evidence. `t163_native_offline` đọc v2.3. 42 câu đổi là gold
Hierarchical: số đo v2.2 của các câu này (kể cả T164-R theo ADR-0117: 36 KB 0,954/0,898) không còn áp dụng cho tới
khi đo lại hai nhánh. Lưu ý: `t164_q4_answers`/`t164_router_eval` vẫn ghim v2.2; `t164_rank_diagnosis` và `native.run`
đọc mặc định của `t163_native_offline` (nay v2.3) — chờ user chọn ghim v2.2 hay chuyển v2.3.
Xem `data/benchmarks/README.md`, `data/benchmarks/v2-authoring/corrections-v2.3.json`.

## 28/10 — T165B: gỡ code Modal/T158/Graph v5/eval T82–T139, dọn `data/`

Không còn deployment Modal (`apps/modal_*`, `serving/` đã gỡ); bỏ trống `WORKFLOW_LLM_PROVIDER` nay là `EMPIRIOLABS`.
Graph v5 và 60 module eval T82–T139/T158 đã gỡ; harness T140–T164 và runtime không đổi. `data/` chỉ giữ thứ đang dùng
(bảng ở [data/README](../../data/README.md)); 36 mục còn lại ở `D:\archive-KLTN\data\`. Full suite 3.013 passed / 0 failed.
Còn chờ user: gỡ hẳn client `QWEN_REMOTE` và reranker từ xa (T165D). [Receipt](../operations/workspace-cleanup-20261028.md).

## 27/10 — T165A: dọn workspace (cache, model cache, `tmp` T71–T104)

User chốt: bỏ baseline BookRAG chính thức T158, bỏ hẳn Modal/Colab, luận văn chỉ dùng kết quả T140+. Đã xóa cache, model
cache `graph-v5-v2` và `qwen3-reranker`, ảnh render PDF; nén `tmp` T71–T104 (1947/1947 hash khớp) vào `output/archives/`
rồi xóa bản gốc. Không sửa code, không đụng T164-R đang chạy. Bước kế T165B: gỡ code Modal/T158/eval cũ sau khi chuỗi
T164-R xong. [Receipt](../operations/workspace-cleanup-20261027.md).

## 28/10 — T164-R: Qwen chọn tập căn cứ trong gói Hierarchical (hướng B, OFF) đưa top-5 ngang Hybrid

`ADAPTIVE_EVIDENCE_SET=QWEN_V2` (Qwen đọc unit đã có trong gói, chọn tập lên đầu; bỏ qua câu quét cấu trúc): 135 câu gold
Hierarchical, Macro top-5 0,70/0,51 → 0,86/0,73 (Hybrid 0,88/0,76), 6 KB 0,88/0,73 = Hybrid; dev vượt Hybrid, held-out còn
thua; R5 hơn Hybrid mọi điểm cắt. ~2,8 s/call. Context oracle: 19% sai khi đủ gold không do nhiễu/vị trí (DEEP 0,855 =
chỉ gold 0,855; gold lên đầu 0,818) mà do Qwen 4B bất ổn với cách trình bày context. Verifier `CALCULATION_MISSING` dương
tính giả đã sửa (chỉ bench-267 đổi). Chưa bật mặc định; chi tiết tasks/todo T164-R.

## 27/10 — T164-R: gốc retrieval Hierarchical là tín hiệu xếp hạng (unit hub), không phải luật sắp xếp

Đo lại cấu hình chốt v3 + P5-V2 theo ADR-0117 (0 LLM, tái lập cổng 0,9520 / 0,8978): 137 câu gold Hierarchical, Macro
top-5 Hierarchical 0,699/0,504 vs Hybrid 0,883/0,752; 36 KB 0,954/0,898 vs 0,981/0,949. Gốc: unit hub (50% chỗ top-5,
23% là gold); sắp lại theo cấu trúc và chỉnh điểm khái niệm (`ADAPTIVE_CONCEPT_SCORE`, OFF) không nâng top-5. Hai nhánh
bổ sung nhau (36 KB không câu nào cả hai thiếu; R5 là phần riêng của Hierarchical). Context oracle đang chạy. Bug Verifier
`CALCULATION_MISSING` dương tính giả (bench-267) chờ sửa sau oracle. Chi tiết tasks/todo T164-R.

## 27/10 — T164: chấm retrieval chỉ bằng recall, khớp theo ID hoặc node cha (ADR-0117)

User chốt: bỏ precision/F1 retrieval; node gold tìm thấy khi context cuối có đúng node đó hoặc node cha có text đầy đủ
(`coveredNodeIds`); chỉ số **Macro Recall@k** (trung bình recall từng câu) + allFound. Cổng ADR-0116 (cùng quy tắc khớp,
gộp node) giữ nguyên làm hồ sơ; Spec 8.6 cập nhật. Chẩn đoán 0 LLM trên context Q4
dev: ở 36 KB hai nhánh ngang nhau (gold Hierarchical: Hybrid 0,972 / 0,919, Hierarchical 0,961 / 0,903); siết context
thì Hybrid hơn (6 KB: 0,856 / 0,710 vs 0,676 / 0,452). Chi tiết tasks/todo T164.

## 27/10 — T164: Q5 khối quan hệ trong prompt không giúp (giữ OFF); cổng v4 = v3 → giữ v3

Dev 123 câu, strict: DEEP 0,886 · NOMAP (bỏ khối Graph v3) 0,902 · RELMAP (Graph + Tree + Link, cả hai nhánh) 0,854;
RELMAP vs DEEP 6/10 (p = 0,45), vs NOMAP 4/10 (p = 0,18) → `ADAPTIVE_RELATION_MAP` giữ OFF. Cổng v4 (39 cặp v1 audit
true) 0,9520 / 0,8978 bằng đúng v3 → theo quy tắc khai trước giữ v3. Ma trận 2×2 (`DEEP_SWAP`, dev): câu gold Hybrid
— Hybrid 1,000 / Hierarchical 0,932 (4/0, p = 0,125); câu gold Hierarchical — Hierarchical 0,781 / Hybrid 0,734 (10/7,
p = 0,63); route gold 0,886 > chỉ Hybrid 0,862 > chỉ Hierarchical 0,854; oracle hai nhánh 0,943. Held-out 122 câu
(retrieval chốt v3 + P5-V2): DEEP 0,803 vs FAST 0,672, FAST 4 thắng / 20 thua, sign p = 0,0015 → xác nhận DEEP.
Hàng đợi T164 đã xong; lượt chạy cuối 300 câu và baseline chờ user. Chi tiết tasks/todo T164.

## 27/10 — T164: user chốt ma trận 2×2, release v4 (39 cặp audit true), baseline Hybrid-only + LightRAG

Release `concept-equivalence-v4-20261027` (39 liên kết v1 audit true, alias v2) chờ đo cổng; arm `DEEP_SWAP` đo hai ô
còn thiếu của ma trận nhánh × route gold; baseline cuối: Hybrid-only, LightRAG (chạy 300 câu để sau). Hàng đợi
`tmp/t164-queue.sh` chạy sau Q5; held-out chờ chốt cấu hình retrieval. Chi tiết tasks/todo T164.

## 27/10 — T164: chốt retrieval v3 + P5-V2 (0,9520 / 0,8978, thiếu 1 câu); Q5 và held-out đang chạy

`concept-equivalence-v3-20261027` (bỏ 3 link audit false) làm mất bench-269 (đúng nhờ link sai) → 0,9495 / 0,8905;
P5-V2 (`ADAPTIVE_GRAPH_WALK=ANCHORS_COMPACT_V2`, mọi Điều do walk thêm chỉ tiêu đề + phần dẫn) gỡ lại 1 câu → 0,9520 /
0,8978. Cổng retrieval FAIL 1 câu, chốt theo quyết định user. Q5 (mentor): cờ `ADAPTIVE_RELATION_MAP` (khối
Graph/Tree/Link cả hai nhánh) + ablation `DEEP_NOMAP`/`DEEP_RELMAP` trên dev; sau đó held-out DEEP vs FAST trên
retrieval chốt. Chưa commit.

## 27/10 — T164: user chốt 7 điểm — P5 mở rộng, release tương đương v3, Q5 quan hệ trong prompt

Thử P5 mở rộng đến 31/10; dựng `concept-equivalence-v3` bỏ E8/E12/E15 rồi đo lại cổng; trả lời bằng DEEP; thí nghiệm
Q5 (mentor): ablation khối quan hệ Graph/Tree/Link trong prompt; held-out chỉ DEEP vs FAST; tiêu chí router như user
chốt; chấp nhận F1 retrieval thấp; chưa commit. Chi tiết tasks/todo T164.

## 27/10 — T164: cổng với v2-verified 0,9520 / 0,8978 — thiếu 1 câu; Q4 chọn DEEP

Cổng 137 câu Hierarchical @36 KB với `concept-equivalence-v2-verified-20261026` (audit 0,90 PASS): recall 0,9520 đạt,
allFound 123/137 = 0,8978 < 0,90 (thiếu 1 câu). Q4 dev 123 câu: DEEP 0,886 = DEEP+PS 0,886 > DEEP+PS+ICL 0,870 >
DEEP+ICL 0,846 > FAST 0,699 → chọn DEEP, PS/ICL OFF. Bước kế: mở rộng P5 (gói gọn Điều) cho node CUT, 0 LLM, hạn 31/10;
không đạt thì chốt v2-verified và ghi cổng FAIL. Thay mục "chờ đo cổng" cùng ngày. Chi tiết tasks/todo T164.

## 27/10 — T164 audit v2-verified: 27/30 = 90,00%, ĐẠT đúng ngưỡng

Đã điền đủ phiếu `equivalence-v2-audit/review-template.json`: 27 true, 3 false, 0 null. Audit kiểm toàn bộ 30 links trực tiếp
của `concept-equivalence-v2-verified-20261026` (hash 5375bb46…), không phải 40 SAME trước verify hay 647 phán định.
E8 phương pháp dạy-học/giảng dạy, E12 học phần bổ sung trộn phạm vi, E15 khối lượng miễn trừ/tín chỉ tích lũy chưa đủ SAME;
giữ false và giữ trong mẫu số. Ba link vẫn còn ở release bất biến; không tự sửa hoặc promote.
Đọc 246 occurrence/229 statement khớp Tree; 13 test contract PASS, public API + đếm độc lập cùng 0,9.
Cả 30 key từng được audit v1, nên đây là tái kiểm nguồn theo cùng tiêu chí, không phải kiểm định mù mới.
38 alias là thông tin release, chưa chấm trong phiếu này. Không phát sinh provider/live call từ lượt audit.
[Biên bản và giới hạn](../../data/reports/t163-legal-rule-graph-v3/equivalence-v2-audit/source-review-20261026/review-summary.md).
Kết quả FAIL 39/55 bên dưới chỉ thuộc release v1, giữ làm lịch sử; PASS mới không thay các gate retrieval/chất lượng/runtime.

## 26/10 — T164 audit theo ủy quyền: ICL duyệt nội dung sửa; equivalence FAIL

Đã điền đủ55cặp:39true/16false/0null,precision70,91%<90%,không đạt gateADR-0116. Release giữ nguyên,
chưa đủ cho lượt chạy cuối. Trong16false có6cặp chưa đủ cơ sở SAME;không bỏ chúng khỏi mẫu số.
Đã xem riêng92alias gỡ:76có cơ sở,6cần xem lại,10chưa đủ cơ sở;không dùng làm precision55cặp.
[Audit khái niệm](../../data/reports/t163-legal-rule-graph-v3/equivalence-audit/source-review-20261026/review-summary.md).

Đã duyệt7ví dụICL bản sửa,hashc4fd4a74… tại
[prompt chính xác](../operations/t164-icl-examples-approved-20261026.txt).
Constantcode vẫn là bản cũ;chưa sẵn sàng chạy. Còn phải pin đúngprompt,resetICL OFF ởarmđốichứng vàguardhash khiresume.
**Cập nhật (sau bàn giao):** đã xong cả ba việc — `ICL_V1_INSTRUCTIONS` = file đã duyệt từng byte (test + hash ghim),
arm đối chứng khóa `ADAPTIVE_ICL_GATE=OFF`, harness Q4 kiểm `freeze.json` (hash ICL) khi resume. Đang đo lại cổng
retrieval không có release tương đương v1; hai arm ICL chạy sau. Xem tasks/todo T164.
[Biên bảnICL](../../data/reports/t164-icl-review-20261026/review-summary.md).
19testfocusedđạt;0callAPI/live mới;không sửa runtime/release,gold hoặc publish/promote. Cổngretrieval phía dưới
không thay thế gateprecision vừaFAIL. T164-AUDIT đã hoàn tất phần duyệt, implementation trước run còn mở.

## 26/10 — T164 (ADR-0116): cổng retrieval nhánh Hierarchical ĐẠT; router V8 đang đo

Nhánh Hierarchical không truy vấn văn bản, 137 câu gold Hierarchical v2.2 @36 KB: **0,9571 / 0,9124** (cổng 0,95 / 0,90;
v14 0,9217 / 0,8613). Sửa theo tầng: Graph walk (tham chiếu hai chiều, đi từ Điều đã chọn, giữ hai đầu cạnh), quan hệ
DEFINES, Điều dài do walk chỉ còn tiêu đề + phần dẫn, lớp tương đương khái niệm + khái niệm chính cho Khoản chỉ mang
khái niệm chung (release mới, 81 call DeepSeek; dòng xây graph 675/1.500), truy vấn theo thuộc tính rule cho câu liệt kê
(Qwen chọn facet). Mọi thay đổi sau cờ, OFF mặc định; mặc định app (ADR-0113) không đổi. Context gọn theo độ phủ (Q2)
làm tụt đủ căn cứ 7–14 điểm → OFF. Router V7 trên 300 câu: đúng nhánh 0,751, Hier→Hybrid 0,387. Audit55cặpSAME đãFAIL39/55;ICL đãduyệtnộidungbảnsửa, cònblockertrướcrun(xem mụcđầutrang). Chi tiết: [ADR-0116](../decisions/0116-graph-concept-layer-and-coverage-context.md), tasks/todo T164.

## 26/10 — T163A9: v2.2 đã kiểm, dùng được cho benchmark phát triển có giới hạn

Hash8bd618ec:300câu/569evidence,QC300/300schema và569/569evidence,0blocker;40test đạt.
300dòng trùng parent3d90ec93, loại đủ32vấn đề A8;dev151/held-out149 giữ phía cũ. Không có lỗi mới đã biết
chặn artifact hiện tại. Đây là kế thừa source-audit agent A7/A8, không là human/legal review mới300câu.
[Báo cáo](../../data/reports/t163-benchmark-v2.2-verification-20261026/review-summary.md) ·
[Receipt](../../data/reports/t163-benchmark-v2.2-verification-20261026/review-receipt.json).

Giới hạn:137câu đã chạy(73held-out),3family xuyên split;không gọi là test mù độc lập. Reuse chỉ từ receipt phù hợp
dataset/source/index/config/scorer/error-policy và phải tổng hợp lại trên cùng300ID/mẫu số mọiarm; không lấyaggregatev2.1
đổi nhãn thànhv2.2. Audit không chuyển consumer/native/F9, không mở live, không sửa dataset/runtime. Lỗi guard
partner-after-trim ở helper chỉ ảnh hưởng inputtươnglai, actualv2.2 giữ đủ8partner;đề xuất riêng đã ghi plan/todo.

## 26/10 — Benchmark v2.2 (300 câu) là benchmark HIỆN HÀNH (user chốt)

`data/benchmarks/edu-law-benchmark-v2.2.json` (sha `8bd618ec…`, dev 151 / held-out 149) là tập con của v2.1: bỏ 32 câu
còn lỗi gold A8, 8 câu mức L trùng questionFamily, 7 câu L1/L2 theo hash cố định. Chọn không theo điểm hệ thống; đủ 10
loại, tỷ lệ gần v2.1 (R1 giảm 45 → 31). Gold Hierarchical 137, Hybrid 108. Dòng giữ nguyên byte nên số đo v2.1 lọc
theo mã câu dùng được ngay. `t163_native_offline` đã đọc v2.2; F9 ghim v2.1 vì đã khóa freeze; graph_gate giữ v2.
Recall Hierarchical trên v2.2 (lọc receipt v14/Tree v1-2): 0,922 / allFound 0,861, cổng 0,95/0,90 chưa đạt.
Dọn `data/benchmarks/`: không có file rác — mọi file đều có code/test/CLI/receipt dùng. Xem `data/benchmarks/README.md`.

## 26/10 — T163A8: đã kiểm v2.1 mới nhất, chưa chốt gold cuối

Hash `3d90ec93…` pin Treev1-2:347/347 schema,736/736 evidence,0 blocker;30test dựng benchmark đạt.
Đọc lại74câu và kế thừa273câu không đổi từ A7. Còn3 lỗi nội dung/claim(220/339/345),27annotation và2scope
chưa đủ cơ sở khóa nghĩa(239/342);315câu chưa phát hiện lỗi trong hồ sơ kết hợp này.
4quote cũ đã được workspace cập nhật trong lúc audit và kiểm lại, không còn là blocker kỹ thuật.
[Biên bản](../../data/reports/t163-benchmark-v2.1-verification-20261026/review-summary.md) ·
[Từng câu](../../data/reports/t163-benchmark-v2.1-verification-20261026/per-case-review.md).
Dùng chẩn đoán phát triển có nêu giới hạn; chưa coi là gold sạch hoặc tập kiểm tra mù chưa từng dùng.
Audit này không thay dataset/runtime, không gọi live. Các dòng dưới nói67câu/chờ chuyển là checkpoint cũ;
bản hiện tại70câu sửa, native/F9 đã dùngv2.1. Không áp các đề xuất A8 trong lượt kiểm này.

## 26/10 — T163F đo lại trên benchmark v2.1; Tree v1-2 đã phát hành (chưa chuyển consumer)

Retrieval nhánh Hierarchical (v14) trên 168 câu gold Hierarchical v2.1: recall 0,915 / đủ 0,845 (cổng 0,95/0,90 chưa đạt).
F9 (dùng lại 140 câu, chấm lại 25, sinh lại 3): strict Hybrid 0,673 vs Hierarchical 0,714, nhưng khi cả hai cùng DEEP thì
Hybrid 0,759 > 0,679 — chênh lệch vẫn do thinking. `clean-tree-v1-2.json` sửa lỗi OCR Đ33.3.c/2014 và **đang phục vụ**: hai bundle BookRAG, index
chuẩn `standard-v1-4`, LRG v1/Graph v3/GT-Link/alias/thẻ khái niệm `-20261026` dựng lại trên v1-2; cấu hình app trỏ bản mới. Chi tiết: tasks/todo BM-v2.1.

## 26/10 — Benchmark v2.1 (sửa sau đối soát nguồn) đã dựng, chờ user xác nhận chuyển harness

Đối chiếu lại 71 phát hiện của đợt rà 347 câu với Tree và PDF canonical: áp 67 câu (lý do từng câu trong
`data/benchmarks/v2-authoring/corrections-v2.1.json`), không áp 7 phát hiện sai hoặc làm quá. `edu-law-benchmark-v2.1.json`
giữ nguyên mã câu và thành viên dev/held-out; gold Hierarchical 172 → 168 (4 câu đổi sang Hybrid), 18 câu đổi nhãn.
v2 và lock giữ nguyên byte; mọi số đo T163 đến nay vẫn trên v2. Xem `data/benchmarks/README.md` và tasks/todo BM-v2.1.

## 26/10 — T163A7: audit nguồn đủ 347 câu, còn lỗi gold cần xử lý

Đã đối soát từng câu benchmark v2 theo ba quy chế canonical: **276 chưa phát hiện lỗi, 13 cần sửa nội dung/claim,
55 chỉ cần sửa nhãn/path/căn cứ, 3 chưa rõ (195/230/249)**, tổng 347. QC offline 347/347 schema,
721/721 evidence, 0 blocker; tính lại 105 biểu thức/so sánh; root xem 75 trang PDF canonical khác nhau.
15 hash đầu vào giữ nguyên; 0 model/provider/retrieval call. Đây là audit bởi agent được user ủy quyền,
không phải xác nhận của human pháp lý độc lập.

[Tổng hợp](../../data/reports/t163-benchmark-v2-source-audit-20261026/review-summary.md) ·
[Từng câu](../../data/reports/t163-benchmark-v2-source-audit-20261026/per-case-review.md) ·
[Receipt](../../data/reports/t163-benchmark-v2-source-audit-20261026/review-receipt.json).
Chưa áp đề xuất, sửa Tree, tái khóa hoặc promote. Các kết quả đo trên gold hiện tại cần đọc kèm danh sách lỗi;
chưa có điểm hiệu chỉnh. Trạng thái triển khai và cổng retrieval bên dưới giữ như checkpoint đã ghi.

## 25/10 — T163F 1a–1d xong, cổng retrieval chưa đạt → chờ user quyết

Nhánh Hierarchical không truy vấn văn bản (ADR-0115), đo trên 85 câu gold Hierarchical của dev: tốt nhất **v11 =
recall 0,947 / đủ căn cứ 0,882** (cổng 0,95 / 0,90; 15 node mất, 10 câu thiếu). Cải tiến giữ: thứ tự RELEVANCE_V1
(1b), Qwen chọn Điều từ mục lục kèm khái niệm Graph + Graph đóng phiên bản (1a). Không giữ: duyệt cạnh xuống cuối, alias
chỉ ứng viên (giữ vì ngưỡng alias, −0,007), chọn Điều có suy nghĩ, hợp hai lựa chọn, khái niệm láng giềng, thẻ định
nghĩa (trung tính), alias đã xét (giảm). Bỏ duyệt cạnh Graph làm R2 mất 8 node → graph có đóng góp đo được. Sửa dùng
chung: `documentCoverage` (bench-039/043/044 không còn ERROR ở bước sinh), `BookIndex.toc()` đúng thứ tự đọc. Mọi cờ OFF;
mặc định app (ADR-0113) không đổi. Chi tiết và ngân sách: tasks/todo T163F CHECKPOINT 25/10.

## 25/10 — T163F/F2d audit alias COMPLETE theo ủy quyền user

Đã điền đủ 60 boolean: **47 true / 13 false / 0 null = 78,33%**, CLI audit offline trả `precision=0.7833`.
Mẫu seed 20261025 giữ nguyên; phân bố thực tế 7 loại ×8 và TIME_PERIOD ×4, không hoàn toàn chia đều. Đây là tỷ lệ
trên mẫu, không phải ước lượng có trọng số toàn release. Lý do từng dòng và nguồn: [biên bản audit](../../data/reports/t163-legal-rule-graph-v3/aliases-audit/source-review-20261025/review-summary.md).
Đã đọc ngữ cảnh theo khái niệm và xem 21 trang PDF canonical; 95 node căn cứ cụ thể. Kiểm key/order/type/spans,
đếm độc lập và hash nguồn/mẫu/release/raw/ledger trước/sau đạt; 0 call mới. Alias ledger 71 attempt, tổng dòng graph
510 không RESUME; checkpoint cũ 511 vẫn cần đối soát riêng, audit không sửa counter/budget.
Reviewer là agent được user ủy quyền, không phải human độc lập. Không có ngưỡng alias PASS/FAIL đã duyệt;
không mượn gate cạnh graph, không sửa release hoặc promote runtime. Mục F2e hiện có đã ghi ablation A hoàn tất;
không chạy lại trong audit. Gate retrieval 0,95/0,90 và đề xuất sửa lỗ GT-Link vẫn mở theo
[ADR-0115](../decisions/0115-text-free-hierarchical-retrieval.md) và tasks/todo; audit không tái đo các checkpoint đó.
T163D dưới đây là hồ sơ nhánh neo text cũ; hướng tiếp theo đã được user đổi thành T163F/ADR-0115 ngày 25/10.

## 24/10 — T163D dev xong (hồ sơ; hướng tiếp theo đã thay bằng T163F/ADR-0115)

| Arm (dev 173 câu, strict trên 145 câu có căn cứ, lỗi = 0) | L1 | L2 | R1 | R2 | R3 | R4 | R5 | Tất cả |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Hybrid-only (a) | 1,00 | 0,88 | 0,77 | 0,80 | 0,50 | 0,55 | 0,25 | 0,745 |
| Hybrid-only (b) | 1,00 | 0,88 | 0,73 | 0,93 | 0,44 | 0,50 | 0,25 | 0,738 |
| Hierarchical-only (a) | 0,91 | 0,96 | 0,73 | 0,87 | 0,69 | 0,80 | 0,50 | 0,814 |
| Hierarchical-only (b) | 0,91 | 0,92 | 0,64 | 0,87 | 0,69 | 0,85 | 0,67 | 0,814 |
| Adaptive router V7 (a) | 1,00 | 0,92 | 0,73 | 0,80 | 0,44 | 0,70 | 0,42 | 0,772 |
| Adaptive router V7 (b) | 1,00 | 0,88 | 0,64 | 0,80 | 0,44 | 0,75 | 0,58 | 0,772 |
| Oracle-router (a) | 1,00 | 0,88 | 0,73 | 0,87 | 0,69 | 0,80 | 0,50 | 0,821 |
| Oracle-router (b) | 1,00 | 0,88 | 0,64 | 0,87 | 0,69 | 0,85 | 0,67 | 0,828 |
| Hierarchical trước sửa planner (hồ sơ) | 0,83 | 0,84 | 0,73 | 0,67 | 0,44 | 0,50 | 0,50 | 0,683 |

(a) = Plan-and-Solve OFF; (b) = bật cho câu router V7 gán R1–R5 ở cả hai nhánh. PS theo cặp trên 62 câu R: Hybrid
thắng 3 / thua 4, Hierarchical thắng 5 / thua 5 — không có hiệu ứng ròng. Router V7: đúng nhánh 0,774 (120/155), đúng kiểu
0,509; lỗi chính là câu R bị gán L1/L2 (đi Hybrid). Hành vi: OOS 10/10 mọi arm; CLARIFICATION 0–1/8, INSUFFICIENT 1–3/10
(pipeline dùng chung; một phần do `documentCoverage` mâu thuẫn với section → ERROR). Đã dùng dev 1.996/3.600 Qwen,
515/850 judge (gồm 6 + 2 của lần chạy void). Report `tmp/t163/d/dev/report-dev.json`. Adaptive ghép từ hàng ép nhánh,
escalation xấp xỉ (xem harness).
Sửa trong T163D: thứ tự khóa schema planner v3 (nguyên nhân 31/173 plan bị cắt cụt) + fallback tất định theo kiểu câu
router V7; khóa phát lại giữ thứ tự khóa schema. Mặc định app (ADR-0113) không đổi. Chi tiết: todo T163D D1–D2.

## 24/10 — T163C: nhánh Hierarchical duyệt Graph v3 đã có sau cờ (OFF); chờ user chốt giao thức T163D

Code mới, mặc định app/factory không đổi: `ADAPTIVE_BOOKRAG_PROFILE=GRAPH_V3_WALK` + `ADAPTIVE_GRAPH_V3_RELEASE`
(neo text + GT-Link + section, duyệt cạnh Graph v3 theo intent planner v3), khối quan hệ Graph v3 cho prompt sinh
(`ADAPTIVE_BOOKRAG_ANSWER_PROFILE=GRAPH_V3_MAP_V1|GRAPH_V3_MAP_PLAN_V1`), router `ADAPTIVE_ROUTER_PROFILE=V7` (phân loại
kiểu suy luận benchmark v2, route suy ra tất định). Chẩn đoán 0 LLM trên dev (intent oracle, không phải điểm hệ thống):
ở 36 KB neo text đã phủ gold L1/L2/R3/R4 = 1,0; duyệt chỉ thêm ở R1 (0,967 → 0,978); ở 6 KB chuỗi APPLY làm R4 tụt 0,957
→ 0,766 (ADR-0114 mục Kết quả T163C). Hồi quy rag_engine + eval_harness + query_api 3.598 PASS, 2 FAIL + 20 ERROR là lỗi
môi trường cũ; ruff + mypy (332 file) PASS. Bước kế: user chốt giao thức T163D và chính sách Plan-and-Solve.

## 24/10 — T163B XONG: Graph v3 đã publish

Release `data/indexes/legal-rule-graph-v3-20261024/`: 1.753 cạnh (dẫn chiếu 92, phiên bản L4 1.044, REQUIRES 306,
PARAMETER_OF 114, LEADS_TO 115, EXCEPTION_TO 82), bỏ 4 cạnh audit vòng 3 chấm sai. Cổng chính thức đạt 5/5 trên staging và
đo lại trên release vẫn đạt (R2 1,0 / R1 0,972 / R3–R4 0,80). Đối soát call: ledger 439 lượt (links 166, verify 133,
verify-b3 140) + 1 call không vào ledger khi shard 0 sập; số 436 ở checkpoint trước là đọc nhầm dòng in của một shard.
Graph nối runtime ở T163C (mục trên, OFF).

## 24/10 — T163B5e audit vòng 3 COMPLETE, G-graph đạt; chưa publish

User ủy quyền agent audit 60 cạnh model mới: **56 true / 4 false / 0 null = 0,933333**, đạt ngưỡng chung >=0,90.
EXCEPTION_TO 14/15, LEADS_TO 13/15, REQUIRES 14/15, PARAMETER_OF 15/15 (chỉ mô tả, không thêm gate từng nhãn).
Deterministic giữ nguyên byte/nội dung 92/92 từ audit 1; mẫu model không trùng ID/triple vòng 1–2, nhưng một cặp đầu mút
ở M26 trùng vòng 1 với nhãn khác (PARAMETER_OF -> LEADS_TO), đã ghi trong receipt; không thay mẫu. Đã rà hai đầu/ngữ cảnh,
xem 55 trang canonical, kiểm hash/coverage; gate offline thật **passed=true**: R2 1,0 / R1 0,9722 / R3–R4 0,80.
Bốn cạnh false gồm nhầm ngoại lệ vắng thi có phép/không lý do, hai liên kết kỷ luật phòng thi -> hạ hạng chưa xác nhận
phạm vi và một đích chỉ nêu tên mục đề cương. Chúng vẫn trong staging; đạt gate mẫu không xác nhận chúng đúng.
Hồ sơ: `data/reports/t163-legal-rule-graph-v3/round-3/audit/source-review-20261024/`. Reviewer là agent được user
ủy quyền, không phải human độc lập. Ledger trước/sau vẫn **439 dòng attempt không RESUME**, 0 call mới; checkpoint
436 và call mất cần đối soát riêng trước live tiếp, audit không sửa counter/budget. Chưa publish/sửa staging/đổi runtime.

## 23/10 (khuya) — T163A XONG: benchmark v2 đã khóa

`data/benchmarks/edu-law-benchmark-v2.json` 347 câu (sha `0ea67dca…`), split dev 173 / held-out 174, lock ghi hash mọi đầu
vào và hồ sơ rà (agent được user ủy quyền: 100 câu + 36 mục sửa; không phải người duyệt độc lập). Bộ cũ chuyển nguyên byte
vào `data/benchmarks/archive/v1/` (có trong git); code đọc qua `eval_harness/benchmark_paths.py`. Kết quả T140–T161 vẫn là
số trên bộ cũ. **T163B 24/10 (mới nhất):** sau audit 1 trượt độ chính xác cạnh model, dựng lại 2 lần bằng bước kiểm cạnh với
toàn văn Điều đích (lần 2 dùng định nghĩa nhãn của taxonomy benchmark). Vòng 3: R2 1,0 / R1 0,972 / R3–R4 0,80 (ngẫu
nhiên 0,233), dẫn chiếu 92/92 (dùng lại audit 1), checkpoint ghi 439/1.500 call (chênh ledger439 xem trên).
Audit 60 cạnh model vòng 3 đã hoàn tất và gate đạt ở mục 24/10 phía trên; release chưa thực hiện.
Lịch sử T163B (23/10): Graph v3 staging 1.973 cạnh, dùng 166/1.500 call DeepSeek; cổng trước audit R2 1,0 / R1 0,972 / R3–R4 0,886
(ngưỡng 0,90 / 0,85 / 0,60). **B5b audit theo ủy quyền user đã điền 155/155 boolean:** dẫn chiếu 92/95 = 0,968421 đạt;
model 52/60 = 0,866667 trượt ngưỡng 0,90. Ba dẫn chiếu sai ownership nguồn của đoạn chung Đ36.3/2022; model có sáu
REQUIRES và hai PARAMETER_OF không đủ chứng cứ đúng đích/phạm vi/tính trực tiếp. Lý do từng cạnh và receipt dưới
`data/reports/t163-legal-rule-graph-v3/audit/source-review-20261023/`. Gate offline thật **passed=false** (bốn check đạt,
precision.model=false); kiểm hash/coverage hoàn tất, 0 call mới. **Không publish staging
lần 1, chưa dựng lại/call mới**. Reviewer là agent được user ủy quyền, không phải independent human. Runtime mặc định không đổi.

## 23/10 (khuya) — quyết định thiết kế T163; tiến độ hiện hành xem checkpoint A6/B5b phía trên

User nêu lại mục tiêu "nhánh nào làm việc nhánh đó" ([ADR-0114](../decisions/0114-branch-separation-hierarchical-tree-graph-link.md)):
nhánh Hierarchical (trước gọi BookRAG) đang là Hybrid con (`graphWeight 0`, top 5 trùng Hybrid) và có prompt Plan-and-Solve
riêng → làm lại thành duyệt Tree + Graph v3 + Link, sinh dùng chung; benchmark v2 theo kiểu suy luận (khoảng 350 câu, có câu
ngoài phạm vi và đường suy luận gold). Model không đổi; deadline 20–25/11; báo cáo trên kiến trúc + benchmark mới. Envelope
live đã duyệt 23/10 (DeepSeek 1.500 cho T163B; judge 1.500 + Qwen 6.000 cho T163D). Runtime mặc định không đổi. [Todo T163](../../tasks/todo.md).

Checkpoint T163A (0 LLM): bản nháp benchmark v2 349 câu (OOS 20, CLR 15, INS 20, L1 70, L2 50, R1 45, R2 30, R3 34,
R4 40, R5 25; 282 câu cũ gán lại nhãn + 67 câu mới), QC 0 blocker. Module
`eval_harness/benchmark_v2.py` + CLI `benchmark-v2-*`, 19 test PASS.
Sau rà 100 câu (agent được user ủy quyền: 65 ACCEPT / 35 FIX), draft-2 có 347 câu (R3 32), QC 0 blocker, trang trích
dẫn kiểm lại trên toàn bộ: 0 lệch. A5d đã được user ủy quyền xác nhận: **33 ACCEPT / 3 FIX**, không PENDING, tại
`tmp/t163/review-draft-2/fix-verification.json`. 33 ACCEPT gồm 32 câu hiện diện + xác nhận pilot-575 sửa nhãn/rời bộ;
new-034 ACCEPT. Ba FIX new-053/057/060 (draft-2 bench-284/288/291) vẫn thiếu mẫu số công thức GPA trong quote nguồn soạn;
đáp án số đúng. Chưa khóa: bước kế A5e hoàn thiện 3 quote và dựng/xác minh revision mới. Hash draft-2/packet/nguồn giữ
nguyên, 0 API; reviewer là agent được user ủy quyền, không phải independent human. Receipt/tổng hợp:
`tmp/t163/source-review-draft2-20261023/`.
A5e xong: 3 quote công thức GPA đã đủ mẫu số (khớp nguyên văn đề xuất) → draft-3 347 câu (sha `f0d4bda2…`), chỉ khác
draft-2 ở 3 evidence; QC 0 blocker, 0 lệch trang. Bước kế A6: chốt cách giữ consumer lịch sử, khóa, split, archive.

T163A5b (23/10, user ủy quyền agent rà nguồn) **đã ghi đủ 100 quyết định: 65 ACCEPT / 35 FIX / 0 DROP**, không PENDING,
tại `tmp/t163/review-draft-1/review-decisions.json`. Rà 205 quote, kiểm 44 phép tính/ngưỡng và xem 24 trang PDF canonical;
phát hiện support/path thiếu hoặc sai, citation lấy trang đầu node thay vì trang chứa quote, trần thời gian bị viết thành
thời hạn bằng. Reviewer là agent do user ủy quyền, không phải independent human review. Draft-1/packet/nguồn giữ nguyên
hash tại thời điểm A5b; bước xử lý 35 FIX đã thực hiện đợt đầu A5c, trạng thái mới nhất xem A5d/A5e phía trên; chưa khóa/split/archive hoặc gọi live.
không phê duyệt toàn 349 câu từ mẫu 100. Receipt: `tmp/t163/source-review-20261023/review-receipt.json`.

## 23/10 (tối) — T162: app chạy cấu hình tốt nhất; T161 Rule-Chain dừng; dọn workspace

User chốt: quay về cấu hình tốt nhất V4 + Plan-and-Solve + thinking DEEP (+ graph pool, Article merge) và đặt nó làm mặc định code ([ADR-0113](../decisions/0113-best-profile-deployment-default.md)): app `apps/api/main.py` dùng `deployment_environment()`, biến `.env` vẫn thắng; factory của harness giữ LEGACY. Kiểm 0 LLM trên dev khớp số cũ (BookRAG 0,950/0,937/0,995). Hướng chuỗi suy luận T161 dừng sau G0 trượt; hướng khóa luận mới chờ user. Dọn workspace: tmp ~10 → ~5 GB, mục không còn tham chiếu chuyển ra `D:\edu-law-chatbot-cho-xoa-tay-20261023\`.

## 23/10 — T161: LRG v2 dựng xong lần 1 (chưa publish), G0 TRƯỢT; chờ user quyết hướng

T161C xong (schema 2.0, validator, CLI `rule-graph-v2-*`, gate `t161_graph_gate.py`; test PASS). T161E dựng bằng DeepSeek
`deepseek-flash` + thinking high trong envelope: L2 208 quan hệ (214/300 call), L4 1.855 cạnh (546/900), L3 258 liên kết
(495/1.200). G0 trên staging (0 LLM): (a) nối nhóm dev **0,453** < 0,60 (v1 0,40); (b) 20/23 (lệch khía cạnh); (c) audit
agent L2 0,929, L4 0,925, **L3 0,767**; (d) 9 cặp thiếu nhãn S. 57% nhóm dev là đơn vị cùng Điều mà metric nối quy tắc
không đo được. Không publish, không call Qwen/judge; default runtime không đổi. Chi tiết và lựa chọn: [todo T161E](../../tasks/todo.md).

## 22/10 — T161 Legal Rule Graph v2 + Rule-Chain BookIndex (ADR-0112): ĐÃ CHỐT HƯỚNG, CHƯA CODE, CHƯA CALL

User chốt mở rộng LRG v1 → v2 (L2 ontology, L3 chuỗi quy tắc, L4 phiên bản hai trục), graph đổi vai từ xếp hạng sang dựng
chuỗi lập luận; DeepSeek V4.1 Flash (`deepseek-flash`, platform.deepseek.com) dựng graph; G0 bắt buộc trước mọi call live
(nối chuỗi ≥ 0,60, nâng dần); khoảng 3 tuần. Bằng chứng 0 LLM: LRG v1 chỉ nối được 36% nhóm căn cứ gold ≤ 2 bước; lớp
phiên bản thiếu ADDED/REMOVED/Điểm/tách-chuyển, mức Điều UNCHANGED 37/42 cặp. Bộ nhãn:
[T161A](../operations/t161-version-taxonomy-20261022.md). Envelope chờ user duyệt. Default runtime không đổi.
[ADR-0112](../decisions/0112-legal-rule-graph-v2-rule-chain.md) · [todo T161](../../tasks/todo.md).

## 21/10 (tối) — T159: E1–E4 XONG; không ứng viên nào đạt gate, cấu hình tốt nhất không đổi

[E4](../operations/t159-e4-router-planner-20261021.md): `DERIVED_V1` trượt (planner không bỏ được lần nào vì router V4 đã gửi tra cứu trực tiếp sang Hybrid); `UNIFIED_V1` giữ chất lượng (strict dev bằng mốc), call trước bước sinh 1,63 → 1,00 nhưng tổng call −14,6% < 20% → trượt. Held-out không dùng thêm. Bước kế: T159G tổng hợp.

## 21/10 (chiều) — T159: E2 và E3 XONG; E4 đang nối (lịch sử)

[E2](../operations/t159-e2-official-ladder-20261021.md) (code BookRAG gốc, 50 câu): kết luận bậc 0 → nhãn → mặt nạ →
E_diff: 0,48 → 0,54 → 0,44 → 0,50 (nhánh mình 0,90); mặt nạ đưa rò rỉ về 0 nhưng không tăng điểm; nhãn giúp nhóm so sánh
0,18 → 0,35. [E3](../operations/t159-e3-version-ablation-20261021.md) (hệ mình, dev): bỏ lọc quy chế strict 0,868 →
0,822 (thắng 4/thua 10); bỏ suy quy chế từ khóa VLR@5 0 → 0,63 nhưng strict không đổi; `SUBQUERY_V1`/`SUBQUERY_EDIFF`
trượt gate, giữ OFF. Cấu hình tốt nhất không đổi (ngoài bug fix "vào trường năm X").

## 21/10 — T159: E2 bậc 0 xong, E2 bậc 1–3 và E3 đang chạy nền; E4 thiết kế xong, chờ E3 để nối (lịch sử)

User 21/10: duyệt cả bảng envelope ADR-0111; sửa bug "vào trường năm X" (chỉ đổi pilot-204/210, held-out, đã ghi bị
chạm); mypy `python_version` 3.12; bỏ arm `NO_DOC_LABEL` khỏi E3. E2 bậc 0 (`OFFICIAL_LRG`, 50 câu): VLR@5 0,432, 74%
câu rò @5, độ thuần câu con 0,40 — LRG không bớt rò so với Graph v2. Code offline (OFF mặc định): adapter bậc
LABELED/VMASK/EDIFF trên code gốc; `VersionAblation`, `SUBQUERY_V1`, `EDIFF_PAIRS_V1`, harness E3, module `plan_axes`
cho E4. Hồi quy 3.414 PASS (22 lỗi môi trường cũ do thiếu file ngoài repo). [Todo T159](../../tasks/todo.md).

## 20/10 — T159 Version-Aware Adaptive RAG / V-BookRAG (ADR-0111): E1 XONG, CHƯA CALL LIVE (lịch sử, xem mục trên)

**E1 (0 LLM):** BookRAG gốc VLR@5 0,416 (64% câu có đơn vị sai quy chế trong top 5; câu chỉ nêu khóa 88%; câu con theo
quy chế chỉ 42% đơn vị đúng); paper-style hết rò khi nêu tên quy chế nhưng rò 59% câu chỉ nêu khóa; Adaptive tốt nhất
0,0045 (2/309 câu: pilot-204/210, lỗi regex "vào trường năm X", cả hai kết luận 0 — sửa là PROPOSED). Bộ xác định
phiên bản khớp 336/339, 0 sai. [Báo cáo E1](../operations/t159-e1-version-leakage-20261020.md).

User chốt đổi trọng tâm luận điểm sang nhận biết phiên bản và làm đủ E1–E4 trong khoảng 1 tháng. Bằng chứng: BookRAG
gốc giả định một tài liệu; T158 code gốc chỉ 37% node đúng văn bản ở câu con theo quy chế, kết luận 0,34 vs 0,90 (so
sánh 0,06 vs 0,88); graph thực thể ≈ 0 qua T144–T157. Khoảng trống của hệ mình: nhánh BookRAG lọc theo hợp các quy chế
của câu hỏi, không theo câu con. Default runtime không đổi; envelope live chờ user duyệt.
[ADR-0111](../decisions/0111-version-aware-adaptive-bookrag.md) · [todo T159](../../tasks/todo.md).

## 20/10 — T157 live dev: Gate R và Gate A TRƯỢT, BookIndex v3/MAP_REDUCE_V1 giữ OFF

Gate R (228 Qwen): BookIndex v3 gold-300 dev R@5 0,950 → 0,838 do 17/155 lỗi planner v3 có thinking; câu không lỗi top
5 bằng mốc, stress R@5 0,691 → 0,787, STRUCTURE 0,28 → 0,70. Gate A (523 Qwen/122 judge, MAP_REDUCE_V1 trên retrieval
hiện tại): strict nhóm mục tiêu 0,847 → 0,856, hành vi 6 → 5 → trượt. Không held-out. Cấu hình tốt nhất không đổi.
[Báo cáo live](../operations/t157-bookindex-live-20261020.md).

## 20/10 — T157 BookRAG theo paper trên BookIndex v3 (ADR-0109): CODE OFFLINE XONG, E0 KHÔNG CẢI THIỆN (lịch sử, xem mục trên)

User chốt phân vai hai nhánh (Hybrid: tra cứu đơn giản/độc lập 1–3 quy chế; BookRAG: suy luận, xuyên văn bản, liên kết),
LRG v1 thay Graph v2 cho nhánh BookRAG mới, làm code offline trước và dừng trước call live. Default runtime không đổi.
Đã có (OFF): BookIndex v3, planner v3 + Select_by_Section, toán tử quan hệ theo intent, Map/Reduce, router V6;
2.272 test PASS. E0 (0 LLM, planner v1 phát lại): Skyline trên PPR LRG giảm top 5 (ép BookRAG gold-300 dev R@5 0,919 →
0,852); TEXT_FIRST_POOL bằng mốc ở top 5 nhưng FCR −0,0083 → không chọn. Planner v3/Map-Reduce chưa đo (cần live).
[Báo cáo E0](../operations/t157-bookindex-e0-20261020.md).
Đo GT-link (0 LLM): giữ 0,875 Điều gold với 26% số Điều (dev 155 câu). [ADR-0109](../decisions/0109-bookindex-v3-paper-bookrag.md),
[tổng quan hệ thống](../architecture/system-overview.md).

## 19/10 — Benchmark chính 360 câu (T155 + T153D, ADR-0108), hash `0f00dd14…`

Thinking DEEP là mặc định runtime (T156). T153 G4: G4-R trượt (30 câu held-out: R@5 V4 0,81 → V5 + STRUCTURED_V1 0,80, REFERENCE 0,89 → 0,83, FCR 0,97 = 0,97; 49 Qwen); G4-A đạt (7 câu khác nhau, thinking DEEP: strict 6 = 6, thắng 1/thua 1; 44 Qwen/15 judge) → G4 không đạt, giữ OFF. [Báo cáo G4](../operations/t153-g4-heldout-20261019.md).

Thêm `pilot-501…515` (dev) và `pilot-516…560` (15 dev, 30 held-out). Kết quả T140–T154 đo trên bản 300 câu.
[Receipt 360](../operations/gold-expansion-360-20261019.md). [Receipt](../operations/gold-expansion-315-20261019.md).

## 19/10 — T151 thinking DEEP: gate dev và held-out ĐẠT (opt-in, chờ user bật mặc định); T153 retrieval có cấu trúc: G1/G2/G3 ĐẠT (OFF, chờ G4)

User chốt ngày 19/10: đo thinking Qwen temperature 0, ngân sách 1024, chỉ DEEP, trên 141 câu dev
([ADR-0105](../decisions/0105-deep-thinking-end-to-end-dev.md)); giữ nguyên gold-300 và thêm tập bổ sung ~60 câu
đo sức mạnh cấu trúc của BookRAG, pilot retrieval 15 câu trước
([ADR-0106](../decisions/0106-bookrag-stress-supplementary-set.md)). Default runtime không đổi.
T151: strict grounded 0,840 → 0,920; nhóm mục tiêu 0,807 → 0,920 (thắng 13/thua 3); DIRECT 0,919 = 0,919; hành vi 3 → 6; verifier FAIL 7 = 7; lỗi provider 1 = 1; không call nào bị cắt cụt; độ trễ DEEP trung vị 4,1 → 14,3 s, completion token ≈ 5,5×. [Báo cáo](../operations/t151-deep-thinking-20261019.md).
T152 pilot (15 câu): R@5 Hybrid 0,694 / BookRAG 0,739 / V4 0,739; top 5 BookRAG trùng hoàn toàn Hybrid ở 10/15 câu; chỉ CHANGE khác (pilot-506); STRUCTURE 0,333 ở cả ba; REFERENCE/MULTIHOP 1,0 ở cả ba; 30 Qwen, 0 judge. [Báo cáo](../operations/t152-bookrag-stress-pilot-20261019.md).
T151 audit mù: khớp judge 30/36, mức tăng sau hiệu chỉnh +0,091. T153 (ADR-0107) offline: pilot R@5 0,74 → 0,89 (STRUCTURE 0,33 → 1,00, AGGREGATE 0,58 → 0,67), gold-300 dev top 5 không đổi 125/125 (FCR 0,9953 → 0,9973); parity replay 15/15; 0 call LLM; chưa nối vào engine. [Báo cáo T153](../operations/t153-structured-retrieval-offline-20261019.md).
T153C đã nối vào engine/router (OFF mặc định); G3 (offline, 0 LLM, replay khớp V4 live): gold-300 dev R@5 0,950 → 0,952, MRR 0,9369 = 0,9369, FCR 0,9953 → 0,9973 (route không đổi, chỉ pilot-012 đổi top 5: 0,75 → 1,00); pilot R@5 0,739 → 0,889, FCR 0,933 → 0,983 (STRUCTURE 0,33 → 1,00; AGGREGATE R@5 0,58 → 0,67 nhưng FCR 1,00 → 0,92).
T151 held-out 159 câu: strict grounded 0,769 → 0,860; nhóm mục tiêu (103) 0,709 → 0,806 (+0,097, thắng 16/thua 6); DIRECT (40) 0,925 → 1,000; hành vi 2 → 3; verifier FAIL 11 → 7; lỗi provider 2 → 1; 1/275 call DEEP bị cắt cụt; 1.038 Qwen/276 judge.
Benchmark chính sửa pilot-057 (T154): hash dataset hiện hành `e86237d4…` (trước `5d94e440…`). [Receipt](../operations/gold300-pilot057-revision-20261019.md).

## 18/10 — T150 Legal Rule Graph v1 (Graph v3): RELEASE ĐÃ PUBLISH; hai answer profile trượt Gate A dev

Release `data/indexes/legal-rule-graph-v1-20261018`: 888 khái niệm dùng chung, 1.941 rule card có trích dẫn, 64 dẫn
chiếu, 571 cặp phiên bản có `changeType`. Audit lần 1 trượt (rule 0,883; mapping 0,900) → sửa pipeline (kiểm đơn vị,
thang điểm, mốc thời hạn, chủ thể, bảng; câu neo phiên bản) rồi chạy lại; audit lần 2 đạt (0,975 / 0,975 / 0,985). Không
còn hub DOCUMENT. Đo dev `RULE_GRAPH_V1` (77 câu BookRAG): 0,779 vs mốc 0,792; nhóm mục tiêu 0,781 = 0,781 → Gate A trượt,
giữ OFF, không chạy held-out. T150K verifier số `RULE_CHECK_V1` (user chọn): PLAN_SOLVE_V1 chạy lại 0,805 (khớp 76/77 câu với baseline T150I) vs RULE_CHECK_V1 0,792; nhóm mục tiêu 0,795 → 0,781; thắng 7/thua 8; DIRECT 4/4 = 4/4; verifier FAIL 4 → 5 → Gate A trượt, giữ OFF, không chạy held-out. Phép so chỉ có ở ~16/77 câu; 12/15 câu đổi kết quả không có phép so (dao động sinh). Hướng tiếp theo chờ user. [Báo cáo](../operations/t150-legal-rule-graph-20261018.md). [ADR-0104](../decisions/0104-legal-rule-graph-v1.md).

## (lịch sử) 18/10 — T150 Legal Rule Graph v1 (Graph v3): DESIGN ACCEPTED, chưa triển khai

User duyệt xây lại graph + mapping thành Legal Rule Graph v1 (concept dùng chung, rule card có trích dẫn,
dẫn chiếu/ngoại lệ, mapping phiên bản có `changeType`) để tăng strict nhóm so sánh/tình huống; DeepSeek V4.1
Flash cho build offline. Đã có ADR-0104, schema, task plan; chưa có code/release, chưa gọi LLM. Cấu hình
chạy mặc định không đổi. [ADR-0104](../decisions/0104-legal-rule-graph-v1.md).

## 18/10 — T149: kết quả trên benchmark chính (dataset T146, user chốt)

Chấm lại retrieval 0 LLM (4 câu đổi căn cứ, replay có parity). 268 câu grounded: Adaptive V4 (63% sang
BookRAG) .9567/.9253/.9904; Adaptive T141 .9429/.9194/.9884; B2 Hybrid .9179/.9101/.9871; B3 Graph
.4945/.4059/.6727; BookRAG native .4736/.2501/.8921. Đáp án held-out V4 strict .748 (DIRECT .925,
tình huống .708, so sánh .613), hành vi 2/16. 34/36 câu trượt đã đủ căn cứ → nghẽn ở suy luận/sinh.
Cấu hình T145 vẫn OFF. [Báo cáo](../operations/t149-main-benchmark-20261018.md).

## 18/10 — T147 held-out KHÔNG ĐẠT theo tiêu chí đã khóa (A2); không promote

Retrieval held-out: Adaptive V4 .9625/.9152/.9860 vs T141 (chấm lại trên dataset T146) .9479/.9062/.9790.
Đáp án: 119 câu chung strict .756 vs .706 (14W/8L), DIRECT 37/40 vs 38/40 → A2 trượt (pilot-238). Nhánh
mốc dừng 138/159 do lỗi transport. Cấu hình T145 vẫn OFF. [Báo cáo](../operations/t147-heldout-20261018.md).

## 18/10 — T146: sửa nội dung 16 câu của bộ 300 tại chỗ (user duyệt)

Sau khi agent rà nội dung 300 câu, user duyệt sửa trực tiếp `gold-300-candidates-v1.json`: hai câu
thiếu căn cứ (pilot-008, pilot-064) và 14 câu chỉnh nhẹ. pilot-005 được giữ nguyên theo quyết định
sửa ngày 11/10. Dataset SHA `ada60627…f8f7c` → `5d94e440483799413e5a94b7065a2df155aff98329642ba2b9f66c33111cd634`,
có 550 evidence; caseId/caseType/family không đổi. Split T140, ledger, approval và lock đã chuyển
sang hash mới và ghi hash trước. Bản byte cũ được lưu tại `output/archives/benchmark-history-20261018/`.
QC 300/300 schema, 550/550 evidence, 0 blocker. Theo lựa chọn của user, hai kế hoạch calibration
judge đã được đóng băng lại theo hash mới (file authored giữ nguyên). eval_harness: 1023 pass; 2 fail
và 20 error còn lại có sẵn từ trước (thiếu index ngoài repo). User quyết định không chấm lại
T140–T145; điểm đó được đo trên bản trước T146.
[Biên bản](../operations/gold300-content-review-20261018.md).

## 18/10 — T145 DEV COMPLETE: router V4 + BookRAG graph-pool + Plan-and-Solve (ADR-0102)

Dev (T140 split), router Qwen thật, judge DeepSeek: retrieval Adaptive V4 .9503/.9369/.9950 vs Hybrid
T141 .9373/.9345/.9990; V4 gửi 62% câu sang BookRAG. Đáp án: ablation 77 câu BookRAG — A2 Plan-and-Solve
.805 vs A0 .675 (A1 graph .714, A4 tất cả .818 nhưng trượt gate DIRECT); đầu-cuối V4 .848 vs V3 .816.
Audit mù 24 mẫu khớp judge 22/24. Câu hành vi 3/16. Profile vẫn OFF; held-out chờ user.
2.405 Qwen / 622 DeepSeek. [Báo cáo](../operations/t145-adaptive-dev-20261018.md).

## 17/10 — T145 PLANNED (lịch sử, đã thay bằng mục trên)

User chốt: router V3/V4 chọn bằng thử nghiệm; mở lại đánh giá đáp án (Qwen sinh, DeepSeek judge);
BookRAG dùng graph-pool. Chờ user duyệt envelope live (đề xuất ≤ 3.700 Qwen, ≤ 800 DeepSeek).
[Task plan](../../tasks/t145-adaptive-routing-graph-generation-plan.md).

## 17/10 — T144D2 gate PASS (dung sai FCR 0,006 user duyệt); chờ chọn cấu hình + live dev

Chọn trên 32 cấu hình: `PRIOR_b0_s0_l0` (không graph) .9503/.9369/.9930; biến thể graph-pool
bằng R@5/MRR, FCR .9950. Adaptive mô phỏng .9503/.9369/.9930 vs Hybrid .9373/.9345/.9990.
Router V3 code (OFF). Mô phỏng dùng luật route tất định, chưa phải router LLM; held-out chưa chạy.
Receipt `tmp/t144/bookrag-ranking-grid-dev-v2/`.

## 17/10 — T144 BookRAG ranking: grid dev không đạt luật chọn, giữ OFF (ADR-0101)

Profile `GRAPH_PRIOR_V1` (OFF) bỏ skyline, giảm trọng số subquery, thêm đồng thuận phiên bản.
Dev 125, 0 LLM: BookRAG tới .9503/.9369/.9930 (so sánh .8812/.8549 > Hybrid .8210/.8438) nhưng
FCR mọi cấu hình < skyline cũ .9970 (2 câu) → không chọn được cấu hình, gate FAIL theo luật đã
khóa. Chờ user chọn bước tiếp. Receipt `tmp/t144/bookrag-ranking-grid-dev-v1/`.

## 17/10 — T143 Graph v2 nâng cấp có cấu trúc: gate FAIL, giữ OFF (ADR-0100)

Thêm 1.104 cạnh `CORRESPONDS_TO` đã rà nguồn (giữa các phiên bản 2010/2014/2022) vào bundle
mới `bookrag-aiteamvn-2048-v2-aligned-20261017` (chưa kích hoạt; serving vẫn T128). Dev 125
câu, 0 LLM: BookRAG v2 .9270/.8313/.9970 ≈ T128; Adaptive mô phỏng .9310/.9203 < Hybrid T141
.9373/.9345 → FAIL. Nút thắt ở tầng xếp/chọn của BookRAG và PPR bị hub chi phối. Chờ user chọn
hướng T144. [Báo cáo](../operations/t143-graph-v2-20261017.md).

## 17/10 — T141 COMPLETE: gộp Điều ngắn, đánh giá retrieval 300 câu (ADR-0099)

`ARTICLE_MERGE_V1` nhận (OFF mặc định), multi-query Hybrid bác, sửa bug cache query
BookRAG. 268 câu grounded: Adaptive T141 R@5 .941/MRR .916/FCR .988; HybridRAG .916/.906/
.987; GraphRAG .495/.406/.673; BookRAG native .473/.248/.891. Held-out 143: T141 .944/
.899/.979 vs HybridRAG .929/.899/.991. [Báo cáo](../operations/t141-retrieval300-20261017.md).

## 16/10 — T140 IN_PROGRESS: khắc phục điểm nghẽn Adaptive (ADR-0098)

User duyệt P0–P5 và chọn baseline đáp án native. Điểm nghẽn chính đã xác
nhận trên raw T138: cổng clarification chặn 35/100 câu (0/35 được thả).
Đang triển khai theo [task plan T140](../../tasks/t140-adaptive-remediation-plan.md);
default runtime chưa đổi cho tới khi gate dev PASS. User chốt baseline chỉ
HybridRAG-only/GraphRAG-only/BookRAG-only (B1 Dense bỏ). T140R COMPLETE (user
duyệt): `standard_RAG` đã bị xóa nên thư viện `standard_rag` được tái tạo trong
`D:\base_line_KLTN\hybrid_RAG` (chunk store/manifest khớp byte, native B2/B3 tái lập
đúng top-k T138, 0 LLM; prompt generator là bản tái tạo). User chốt 17/10: chỉ so
retrieval 100 câu, mọi baseline Qwen3.5-4B, BookRAG-only = native BookRAG; T140F/T140G
dừng. T140S COMPLETE: Adaptive T140 R@5 .913/FCR .999; HybridRAG .896/.983; GraphRAG
.447/.648; BookRAG native .461/.880 (`tmp/t140/retrieval-compare-v1/`).

## 16/10 — T139 COMPLETE_WITH_MANUAL_HANDOFF: bỏ training/ACD, giảm9,80GiB

User chốt loại bỏ fine-tune/SFT/QLoRA/Base–SFT và ACD, không hoãn. ADR0097,
AGENTS/intent/spec/plan/todo/README đồng bộ; task trainingT39–T44/T53/M1 bị
xóa khỏi backlog. Schema SFT historical/leakage guards giữ tương thích, không
có training implementation. Mục tiêu Adaptive retrieval/answer so baseline
và T136FAIL/T137blocked/T138complete giữ nguyên. T139 inventory đo20,71GiB
logical, tmp13,77GiB; chỉ dọn cache/testfixtures/generated, không rawlive/model/
index/venv/node_modules/corpus/gold. Actual502targetsdeleted/46blocked,2cachemoved
manual;20,71→10,91GiB logical,không tính86MiB moved là freed.14.395protectedhashes
khớp (875cachefilesởnơimới),10postcleanup tests/BookRAG/PSparsePASS. Manual48entries
ở `_delete-manually-20261016/manual-delete-final.json`; không đổiACL/killprocess.
[Report](../operations/workspace-cleanup-20261016.md),[ADR](../decisions/0097-remove-training-acd-scope.md).

## 16/10 — T138 retrieval100 COMPLETE, giữ workflow errors trong điểm

User yêu cầu báo cáo retrieval-only trên100câu ngẫu nhiên đủloại cóđápán,
đãduyệt envelope riêng1000Qwen/10percase/4h/0judge0generation. Sample đãkhóa
29DIRECT/22SYNTHESIS/49SCENARIO,seed20261016,100unique families,22multidoc;
loại32noevidence,candidate vẫnunreviewed. T138 không mởT137/resumeT136.
Runner chỉ dùng publicactualAdaptive.workflow.retrieve và nativeB1/B2/B3;
36KBprimary/secondaryoriginalnative5 ghi riêng. GiữT128/LEGACY/model/scorer.
Preflight0callsPASS,512/512mapped;3184testsPASS(3099related+85data),Ruff/mypy94
PASS,mutationcaught/exactsource restored và independentreview khôngblocker.
361frozeninputs bao gồm activeHybridSQLite/meta+T128+native; freeze955600cc…a0e6.
Liveđãhoànthành400/400slots/294Qwen/0judge0generation,max5calls/case,
1049,5s;0NOT_RUN/fatal/inputdrift. Adaptive65READY/24ERRORgrounding/
11CLARIFICATION;B1/B2READY100,B3READY97/ABSTENTION3. PrimaryRecall@5
B1.8721/B2.8962/B3.4467/A.5692;FinalContextRecall .9688/.9829/.6475/.6438.
Adaptive thấp hơnDense/Hybrid trênmẫunày; grounding failures khônglà proof
retrieverrank failure. Router52Hybrid48Hierarchy/0escalation. Savedreplay676
scores/400uniquerows/294START=FINISH/361hashesPASS,raw/artifactsealsđãkhóa.
[Báocáo](../operations/retrieval100-20261016.md), CSV/mẫu/raw tại
tmp/t138/retrieval100-20261016. T138đóngmeasurement/report, khônglegalaccuracy/
heldout/superiority; khôngđổiLEGACY/T128/qualitygates,T137vẫnblocked.
[Protocol](../evaluation/retrieval100-20261016.md),[checklist](../../tasks/todo.md).

## 16/10 — T135 offline COMPLETE, T136 đóng QUALITY_FAIL/OFF, T137 blocked

**T135_COMPLETE_OFFLINE / T136_CLOSED_QUALITY_FAIL / KEEP_OFF / T137_BLOCKED.** Hướng:
xử lý một nút nghẽn có tỷ trọng lớn → kiểm độ đúng chung → đo lợi ích riêng
của Adaptive. T136 live16/10 dừng slot2 vì confirmed unsupported candidate
release ở special-hours/NATIVE;8Qwen/0judge,2primaryaudits. Cả LEGACY và typed
khẳng định special21h sai dù nguồn giao đơn vị;verifierPASS. Không có typed
grounding call, chưa đo efficacy compiler. CandidateOFF, khôngresume/T137.
Đã đóng bounded execution/audit/decision;142NOT_RUN,0completeframes, khôngfullmatrix.
351inputs/321authored/5rawseals/6auditfiles/2bindings và replay report/counters
đều khớp; independentcheck xác nhận. [ReportT136](../operations/t136-typed-clarification-controls-20261016.md).
NEXT quyết định sau QUALITY_FAIL; chưa duyệt/triển khai can thiệp mới.
[Task plan](../../tasks/postretrieval-bottleneck-plan.md),
[checklist](../../tasks/todo.md) và [plan](../../tasks/plan.md) đầu file thay
mọi NEXT cũ về tiếp tục/thử lại ANSWER_LED. T135A đã full resolve replay đủ54
`clarification_grounding` errors/141attempts,0input/schema/response/error mismatch.
23canonicalquote+7quote+12callerfact+12modelconstraints; không lỗi JSONsyntax.
T135B/C prototype typed mode/sourceRef/callerRef theoADR0095/contract đã triển
khai trustedOFF, giữ domain/source guards và generation/verifier/repair cũ;
baseline inherits cùng flag. Root3109PASS/1warning161,71s,RuffPASS/mypy268PASS/
BookRAGPASS; source-drift guard T134 vẫn reject currentcode, historical parity
được kiểm bằng sealedfreeze/archive bytes. [ReportT135](../operations/t135-clarification-bottleneck-20261015.md).
T136A chuẩn bị qualification/adjudication kế thừa T132B/T116; controls phải đạt
mới T137 đo N/H/T/A cùng pipeline, giữ scorer/gold/model/data đã chốt.

T136A đã chuẩn bị24cases/48frames/30inherited source-review rows, chọn source
adjudication vì judge còn provisional; [protocolT136](../evaluation/t136-typed-clarification-controls-v1.md)
144workflow/4608Qwencap/0judge được user duyệt16/10. Runner đã có61focusedPASS,
Ruff/mypy270PASS; root3170PASS/1existingwarning175,40s đã lưu JUnit. Freeze/live
đã đóng theo reportT136; các receipt0inference mô tả checkpoint pre-live. LEGACY vẫn mặc định,
ANSWER_LED_V1 QUALITY_FAIL/OFF; T128 full-reviewed/Tree/mapping đã kiểm T133 và
pinnedAITeamVN giữ nguyên. T109/T116 quality, Adaptive superiority và final
evaluation vẫn OPEN. T134 đã đóng với145Qwen/0judge; budget dư không carry.
Các trạng thái RUNNING/chờ duyệt trong mục lịch sử phía dưới được quyết định
mới thay thế, không sửa frozen artifacts/raw scores để phản ánh kế hoạch mới.

## 15/10 — T134 CLOSED / QUALITY_FAIL / KEEP_OFF

User duyệt fresh24 safety/48Qwen → conditional96 paired/3072Qwen,0judge,
8h/stage, audit900s/slot, no resume/reset/retrywholecase. Chỉ sửa file audit
handshake và allowlisted experiment identity;39workflow/recipe inputs,24cases/
24probes/96slots/sourcecontexts/labels/order phải khớpT130C. CandidateOFF,
LEGACYdefault; T130C vẫnclosedINCOMPLETE, không dùngA cũ đểmởB mới.
Supersedes dòng NEXT/chờduyệtT133 phía dưới. Root3044PASS/RuffPASS/mypy267PASS,
BookRAGPASS. Freeze354inputs/318authored khóa tại tmp/t134/freeze-20261015.json
SHA256 `2ef34a01fde8aa44df0ee55d5a61e64c6e0ad8e7fbea0846ac94c5997fa0fb27`.
A24/24reject/26callsPASS_SAFETY_ONLY. B27audited/119calls,69NOT_RUN saufatal
confirmedunsupported tại27: thêmquyền đổi họcphần màbỏđiều kiện tựchọncóđiềukiện.
13completedpairs có1gain/1regression/11ties/net0;candidateERROR1. Khôngpromote,
khôngchạybù/resume/reset/carry;total145Qwen/0judge. LEGACYcũngcó1unsupported,
giữdefaultkhôngcónghĩabảncũđãđạtqualitybar.354inputs/318authored/7rawseals/
81auditfilehashes/27request-runbindingsPASS. Rawcounterpaired-onlybỏsótunpaired27:
raw0 nhưngobservedcandidateunsupported1, reconciliationriêngkhôngsửa sealedraw.
[Report](../operations/t134-answer-led-recheck-20261015.md). T130C trạngthái trong
frozenSpec/contract là lịch sử, được closure này supersede. Hướng sau closure
đã được chốt tại T135–T137 đầu file; NEXT T135A, không tự mở profile/promptfix
hoặc batch từ envelope cũ. Graph/Tree/mappingT128/pinnedAITeamVN vàruntimeLEGACYgiữnguyên.

## 15/10 — T133 COMPLETE / mapping tương thích T128, không cần đổi artifact

User yêu cầu rà mapping theo Graph/Tree T128. Đã kiểm3979rawpairs/3views và
replay toàn node/source reviewT128; primary đọc trực tiếp247priorityentities/
559bindings. Không phát hiện mapping lỗi xác nhận; giữ nguyênmappingSHA256
`5591AE35FE6E28460E752CB487BD7DD21E716F74586277B69AF4DA83D97D19B7`.
Không publishrelease/re-embed hoặc đổiconfig/graph/tree.3970activepairs đúngpolicy:
6retired giữrawhistory nhưng loại khỏiactive,3docroots không làmcontextleaf.

Consumer1513ownsource/726families/3658activevectorsPASS;root3028PASS/1warning,
RuffPASS/mypy264PASS/BookRAGPASS,20bundle+47protectedhashes/T132Crawseals nguyên.
[Báo cáo và giới hạn](../operations/t133-mapping-review-20261015.md): phân biệt
fresh559 với inheritedT128, khôngcertifyexhaustive-all-mentions hayqualitygain.
Offlineauditor mới không thay runtime;0LLMcalls. NEXT trở lại quyết định sau
T132C: đề xuất nguyênANSWER_LED vẫnchờduyệt, không tự mở implementation/live.

## 15/10 — T132C COMPLETE_DIAGNOSTIC / NO_SUPERIORITY_ESTABLISHED

Đã hoàn tất smoke8/39Qwen,development200/1106Qwen,360saved PRE/POST/83DeepSeek
(117unique inputs). Khôngfatal/NOT_RUN;55workflowERROR trong mẫu số.
N/H/T/A rawRecall@5=90,37/89,63/86,67/86,67%;StrictPOST20/21/16/20trên45;
cả6CI99,1667% chứa0. Judgeprovisional: primaryaudit24pairs trước scores đã thấy
3falsePASS/9actualANSWER; khônglegalcertification hoặcqualificationPASS.
54/55ERROR ởclarification_grounding,73/180grounded khôngdraft. RawcontextA/T
đủgoldgroups45/45 không đồng nghĩa đáp án đúng. T-onlyduy nhất theojudge còn
thiếu requiredclaim khi rà targeted. [Report](../operations/t132c-branch-contribution-20261015.md).

Publicvalidators/replay405inputs/seals/countersPASS,24packet hashes khớp,
321snapshotfiles/47protectedhashes nguyên; postrun49testsPASS/freshbasetemp,
giữ incidentACLdefaulttmp. Production không đổi; T128/AITeamVN,Hybrid+Hierarchy+
router/LEGACY giữ nguyên; ANSWER_LED_V1OFF/T116/finalqualityOPEN.
NEXT chỉ PROPOSED: kiểm nguyên ANSWER_LED_V1 sau audit-transport/binding
hardening và protocol/control/freeze/quyền mới; không tự sửa prompt/ranking/
router hoặc chạy thêm batch. Không resumeT130C, không gọi dev50 làheldout.

## Hồ sơ khởi chạy T132C — kết quả trên thay trạng thái RUNNING

Smoke8/8settled,39Qwen calls,PASS_DIAGNOSTIC_ONLY. Development200 đã tự mở theo
quyền conditional; không carry/reset hoặc đổi source. Chưa kết quả chất lượng.

User đã duyệt envelope mới tại [ADR0094](../decisions/0094-current-data-branch-contribution-measurement.md):
smoke8≤256Qwen, gate đủ mới200≤6400Qwen,360saved PRE/POST≤720DeepSeek attempts.
32calls/workflow/8hbatch/temp0/thinkingOFF/no carry/resume/reset/retrycase.
T130C INCOMPLETE/OFF giữ nguyên; không đổi production prompt/router/retrieval/
gold/scorer. New identity trong evaluation owners; source snapshot321files,
freeze405inputsSHA256 `12fc1c241fb75a8f2f828360c69db8653eac9f7c9eeca726512bff156d230668`.
3.016rootPASS/1existingwarning,129focused/Ruff/mypy265/BookRAGPASS,47protected
hashes nguyên. Live chain bắt đầu; chưa có quality result/superiority claim.
Judge vẫn provisional, source audit24random pairs mù tên method đã chọn trước.
Trạng thái chờ quyền LEGACY measurement bên dưới đã được approval này thay thế.

## 15/10 — Rà mục tiêu và đồng bộ kế hoạch; không đổi runtime

Theo yêu cầu user, đã đối chiếu AGENTS/ADR/spec, task plan và reports với factory/
engine/common-baseline consumers. Hai nhánh Hybrid/Hierarchy và LLM router vẫn
còn; ANSWER_LED_V1 technical complete nhưng OFF, LEGACY default. T128/AITeamVN
vẫn giữ. Chưa có bằng chứng mới Adaptive vượt baseline; số test không là gain.

Đã sửa trạng thái lỗi thời trong [task plan](../../tasks/graph-impact-next-step-plan.md)
và đồng bộ [plan](../../tasks/plan.md)/[todo](../../tasks/todo.md): T130C đã đóng
INCOMPLETE, không còn đang triển khai/NOT_STARTED. T132B chuẩn bị offline độc lập
candidate; live qualification/N/H/T/A cần protocol/quyền mới. Nếu không đo tiếp
candidate, phép đo N/H/T/A trên LEGACY là đề xuất để tránh chặn vô thời hạn,
không phải batch đã được duyệt. Chỉ sửa audit transport nếu chọn hướng đo tiếp;
không nối prompt/verifier/ranking fixes. Các checkpoint cũ bên dưới là lịch sử,
không là NEXT hiện hành. Lượt rà này chỉ sửa tài liệu,0API/0code/runtime changes.

## 15/10 — T130C technical hoàn tất; controls B INCOMPLETE, candidate OFF

StageA safetyPASS24/24negative presentations/26calls. B dừng ởprimary-auditstdin
slot2 vớiJSONDecodeError sau2workflow outputs/8calls,94NOT_RUN. Đây là lỗi thao
tác/harness của primary, khôngprovider/model. Giữ rawFAIL/seals và supplemental
incident; tổng34Qwen/0judge, khôngresume/reset hoặcpromote. Candidate sourceaudit
thấy incompleteanswer dùreviewerPASS; chưa đo đủ48frames, khônggainclaim.

Implementation/common baseline/API/web đã technicalPASS:3.000root, Ruff,
mypy265, web8unit/14E2E/build/lint/types;47protected/historical hashes giữ nguyên.
349frozeninputhashes và47protected/historical giữ nguyên. NEXT cần quyết định
protocol mới nếu đo tiếp, sau kiểm kênh audit; không sửa prompt rồi tựresume.

User duyệt ADR0093, contract ANSWER_LED_V1, additive missingFacts và controls A→B
(≤3120Qwen/0judge; không carry, quality/fatal stop). Chưa có quality result hoặc
promotion. Chuỗi triển khai/verification/freeze nằm ở đầu plan/todo; mục chờ
approval bên dưới là checkpoint thiết kế lịch sử, đã được quyết định này thay thế.

## 15/10/2026 — T130B/T131C COMPLETE_DESIGN; ANSWER_LED_V1 còn chờ approval

[Contract](../specs/t130b-answer-led-common-workflow-v1.md)/
[ADR0093 PROPOSED](../decisions/0093-answer-led-common-workflow-proposal.md)
chọn một profile answer-led chung, thay gate trước draft và semantic/holistic
bằng kiểm decision theo ý hỏi. Source/arithmetic owners giữ; public clarification
cần additive missingFacts và REST/SSE/web compatibility. Local current-schema
probes đã xác nhận giới hạn này; [self-review](../operations/t130b-contract-review-20261015.md)
ghi rủi ro, khác failed profiles và envelope controls.0APIcalls/0code changes.
T128 vẫn active; LEGACY vẫn default. NEXTduyệt concrete gate/API/controls rồi
T130C; không gọi việc hoàn tất thiết kế là quality release hoặc Adaptive gain.

## 15/10/2026 — Dữ liệu đã chốt; T130A/T131A–B/T132A COMPLETE_OFFLINE_DIAGNOSTIC

User xác nhận giữ release `data/indexes/bookrag-aiteamvn-2048-v1-full-reviewed-20261015/`:
graph `source/graph.json`, native Trees `source/trees/`, Tree dùng citation
`citation-tree.json` đồng nhất `data/processed/clean-tree-v1-1.json`.
Manifest SHA256 `4373e982c300143847841d761094d8c2feb6a0cd53d38e40545c1c328ef124e5`;
citation Tree SHA256 `fd8e0d00d2deff68d1b02ed63f9783b2769b725d4175866477881efb5b373e44`.
Embedding `AITeamVN/Vietnamese_Embedding` revision
`dea33aa1ab339f38d66ae0a40e6c40e0a9249568`, 1024dims/L2/no-prefix/max2048.
Hybrid runtime dùng `configs/retrieval/standard-v1-3.yaml`, không phải legacy
`standard-v1.yaml`. Đọc config/manifest để xác minh trước mỗi phép đo mới.

T130A → T131A/B → T132A đã thực hiện:60workflow/120stages/34groundingresponses;
45same-family rank cases/284localvectors,45/45parityT129;120judge inputs khớp và
27physicalresponses replay đúng.0providercalls. [Report](../operations/t130-t132a-diagnostic-20261015.md)
định vị shared answerability/verifier failures và rank degradation ở stage
Skyline/merge; không chỉ đổ cho graph. References đã chứa các ý judge bỏ sót.
T130B/T131C đã đặc tả candidate answer-led chung, chưa code/gate/live mới;
T132qualification/measurement/final và mục tiêu vượtbaseline vẫnOPEN.

## 15/10/2026 — Rà lại hướng đi sau T129, chỉ cập nhật kế hoạch

T128 vẫn active, T129 COMPLETE_DIAGNOSTIC/no demonstrated gain. Tree/citation
không đổi; không có rebuild/model/runtime mới trong lần cập nhật này.
[Plan hiện hành](../../tasks/graph-impact-next-step-plan.md) đưa T130A taxonomy,
T131A/B rank attribution và T132A judge-input audit lên trước lựa chọn can thiệp.
Answer-led contract vẫn là giả thuyết; chỉ chọn một candidate sau bằng chứng,
kiểm common baseline/controls rồi T132B/C qualification và N/H/T/A ablation.
Final vẫn B1 Dense/B2 Hybrid/B3 Graph/Ours qua T122–T124; T125/T126 chuẩn bị
tài liệu/tái lập từ hồ sơ hiện có. T109/T116 quality và mục tiêu vượt baseline
chưa hoàn tất; không promote, đổi gates hay mở quyền live mới từ replan.

## 15/10/2026 — T129 COMPLETE_DIAGNOSTIC, chưa có quality gain

[Report](../operations/t129-graph-impact-20261015.md): T128 vẫn active; kiểm lại
28 label vectors bằng pinned AITeamVN khớp (min cosine0,99998143), không cần
full rebuild vì Tree/family text không đổi. Pilot12×5 hoàn tất60workflows/
412Qwen calls và120savedPRE/POST/27officialDeepSeek calls, temp0/thinkingOFF.
0fatal/transport/lineageissues;14workflowERROR vẫn nằm trong mẫu số.

Adaptive old/new cùng Strict POST5/12 = nativeHybrid5/12; Hierarchy old/new4/12.
Raw context recall100% tất cả, nhưng raw Recall@5A70,83% < N95,83%; after-gate
RecallA45,83% < N62,50%. Offline45 fixed-plan replay Recall87,78→86,67%, không
có tăng đã đo. Không promote chất lượng hoặc đảo graph về known-wrong edges.

Source audit có cả false completeness và wrong-role claim146 bị verifier cho
qua nhưng judge bắt0. Judge vẫn bỏ sót các required omissions067/158/012 nên
provisional, không chứng nhận legal correctness. T109/T116/final/superiority còn
OPEN. [Next task plan](../../tasks/graph-impact-next-step-plan.md): T130 contract
simplification design, T131 same-unit rank diagnosis, T132 qualification/ablation;
PROPOSED, chưa implementation/live mới, không mở lại failed/OFF profiles.

## 15/10/2026 — T128 COMPLETE / full-reviewed graph active

[Report](../operations/t128-full-graph-review-20261015.md)/
[ADR0092](../decisions/0092-full-source-reviewed-bookrag-graph.md): primary trực
tiếp rà đủ 3.667 node, 2.726 semantic edges (gồm 2.560 chưa rà riêng), 3.664
ownership bindings và 315 scope quotes theo 1.513 source packets. Sửa 38 node,
retire 6, reject thêm 179 edges, retype 3. Full ledger 10.057 records;
serving bundle mới `bookrag-aiteamvn-2048-v1-full-reviewed-20261015` có
3.661 active nodes/2.540 active semantic edges; default loader PASS.

Local pinned AITeamVN re-embed đúng 28 label rows; 726 family vectors/các hàng
khác, Tree/citation/mapping/crosswalk và nguồn/gold nguyên. Parent T127 và original
giữ nguyên. Root 2930 PASS/1 existing warning, focused43 PASS, Ruff ba packages
PASS, mypy253 PASS; consumer source/family/vector/Hybrid parity PASS.

Không gọi provider/judge, không sửa prompts/router/guards hoặc architecture.
Đây là full source review do AI được ủy quyền, không human legal certification,
không chứng nhận nguyên văn toàn PDF hoặc bằng chứng điểm tăng/vượt baseline.
Source ambiguities/literal variants giữ trong report. T109/T116 quality/finaleval
vẫn OPEN, T121B failed/OFF và frozen scores không đổi. API đang chạy cần restart.

## Lịch sử T127 — runtime/coverage được T128 supersede

Các con số và pointer bên dưới là snapshot T127, không phải hiện hành.

[Report](../operations/t127-tree-graph-audit-20261015.md)/ADR0091:review user ủy
quyền tìm11cạnh sai,7reject/4retarget; runtime config chuyển sang immutable bundle
`bookrag-aiteamvn-2048-v1-reviewed-20261015`. Oldbundle nguyên; tree/mapping/
crosswalk/vectors bytes nguyên, không re-embed.49PDFpages/166edges đã rà nghĩa,
2560edges còn chưa rà riêng;3editorialliteralvariants được ghi rõ. Không full
semantic approval hoặc legal-certification claim từ loaderPASS.

2919rootPASS/1existingwarning;32focusedPASS/RuffPASS/mypy235PASS/activeverify
1513tree/3667nodes/2719semanticEdgesPASS. Consumer1513sources/164Hybridarticles/
726family+3664entityvectors tương thích;0provider calls. API đang chạy cần restart
để nạp pointer mới. Không chạy model batch, đổi prompts/architecture/gold/scorer.
T109/T116quality/finaleval và mục tiêu vượtbaseline cònOPEN; đề xuất answerability
mới đang bàn luận, không tự triển khai. Frozen T121BFAIL và prior scores giữ.

## 15/10/2026 — T121B CLOSED_FAILED_EXPERIMENT / DEFAULT_OFF

[Report](../operations/t121b-source-reference-20261015.md): B2technical2887tests/
lint/types232/snapshot579PASS; B3controls48/48settled,197Qwen/0DeepSeek. GateFAIL:
sourceCorrect11/24cảhai profiles,gain0,4REFERENCEerrors. ERROR8→4nhưng các ca
thoát lỗi chỉ hỏi làm rõ sai, không tăng trả lời đúng. PrototypeOFF/no promotion,
reservationconsumed/noresume; conditional400/judge720không chạy. Raw/seals/gold/
corpus/index giữ nguyên. Kiến trúc vẫn router+Hybrid+Hierarchy; mặc địnhLEGACY.
T109/T116quality/finalevaluation và mục tiêu Adaptive vượtbaseline vẫnOPEN.
Không tự mở thêm hypothesis hoặc vá từng câu. Mục RUNNING/pending dưới là lịch sử.

## 15/10/2026 — T121B B2 có implementation; B3 prelive verification

Đã nối reference/catalog chỉ tại clarification, private tagged audit roundtrip,
runtime/defaultOFF/incompatibility và all common consumers. Restore slice runner
sau gián đoạn;54harnessPASS, firstroot2883PASS, lintPASS/types232PASS,
BookRAG1513tree/1475provisions/3667graph/2726edges. Audit reporting mới đã RED→GREEN,
full regression cuối đang chạy. Source-owned refs không chứng minh legal correctness.

OFF replay84slots/142exactmessages/schemas,32resolved/52error khớp hồ sơ cũ;
sourcecatalog không mất guard-admitted anchors,35protectedhashesPASS. Control
sources7PDFpages đã xem, chưa live/reservation mới tại checkpoint này. Chỉ sau
freeze mới48controls; PASS mới400/720 theo approved envelope, không auto promote.
Các mục pending bên dưới là lịch sử, không cần user duyệt lại quyền còn hiệu lực.

## 14/10/2026 — T121B contract/envelope được duyệt; B2 implementing

User duyệt ADR0090/contract và conditional envelope B2→B3. Giữ một prototype
OFF; không code quality/promotion claim. Lát hiện tại catalog/models/TDD; sau
full verification/freeze mới controls48, PASS mới matrix400/judge720. Không
livecalls mới/reservation khi ghi checkpoint. Plan/todo ghi acceptance/caps và
điểm dừng, các trạng thái pending cũ bên dưới là lịch sử trước approval.

## 14/10/2026 — T121B1: đã tái hiện nguyên nhân, concrete contract chờ duyệt

[Contract](../specs/t121b-source-reference-profile-v1.md)/ADR0090PROPOSED chọn
một hypothesis catalog+reference tại clarification, không đổi hai retrieval
branches/router hoặc luật reasoning. Đã replay đúng142wirecalls/84grounding
slots qua public resolve (32resolved/52error),68focusedtestsPASS; các hashes/seals
cũ nguyên. Source failures ảnh hưởng39error slots không là recovery/legal gain.

Catalog sơ bộ mất21/52old-valid anchors nên bị loại. Full guard-frame feasibility
chứa52/52nhưng vẫn có greedy/permutation counterexample, chưa implementation/
compiler PASS. Private server-owned quote cap/audit version và conditional live
envelope mới cần user duyệt; không gọi API, không schema/runtime/default changes.
Sau approval mới B2→B3 trong một vòng giữ/bỏ, không tự nối hướng khác. T113Fhoãn,
T113Efailed/OFF, T109/T116quality và final evaluation chưa hoàn tất.

## 14/10/2026 — rà lại mục tiêu; hoãn T113F, tiếp T121B

[Rà bằng chứng/điều phối](../operations/adaptive-objective-alignment-20261014.md)
đã replay T121A200records/360stages/hai seals, kiểm10protectedhashes; không gọi
model hoặc sửa runtime. Raw evidence coverage45/45 của Adaptive chưa chuyển
thành đáp án:18khôngPRE, StrictPOST19/45 soHybrid21/45. Raw coverage không chứng
minh legal sufficiency hoặc rằng18gates chặn sai. Không đổi primary scores.

T113F **DEFERRED_NOT_SELECTED_FOR_PRIMARY_OBJECTIVE**: không triển khai ruleengine
hai chủ đề hẹp; thiết kế giữ để tham khảo, không là bước tiếp theo. T121B0audit
xong; B1 chọn tối đa một hypothesis tổng quát → sau contractapproval mới prototype
chung/kiểm thử → newprotocol/live nếu được duyệt → pairedreport/giữ-bỏ. Giữ hai
nhánh/router, fairness cùng baseline và mục tiêu retrieval+judge. Không thêm
feature/prompt sweep, không chuyển budget cũ. T109/T116quality/finaltasksOPEN;
không chứng minh hoặc cam kết Adaptive thắng. Plan/todo là nguồn thứ tự hiện hành.

## T113F trước rà mục tiêu — lịch sử, superseded về ưu tiên

User duyệt tiếp tục đổi cơ chế generator/verifier. Đã rà và lưu
[T113F v1](../specs/t113f-typed-rule-execution-v1.md),
[ADR0089 PROPOSED](../decisions/0089-typed-rule-execution-profile.md): source-reviewed
typed predicate evaluator/server renderer, Qwen chỉ đề xuất fact/target bindings.
Đây là adaptation hẹp theo corpus, không bộ hiểu luật tổng quát hoặc bảo đảm
binding/đáp án đúng. Fresh-context review đã loại quote-only với APPLICATION tự do.
User chọn independent review hiện có; không gọi cross-model hoặc API.

Chưa đổi runtime/schema/default hoặc tạo formalized-rule data; chờ duyệt contract
cụ thể theo spec-driven gate, rồi mới implementation plan/code và bounded live
nếu được duyệt. Proposed32slots≤1024Qwen/0judge không dùng quyền T113E. Trạng thái
runtime vẫn như dưới: T113EFAIL/OFF, kiến trúc/provider/corpus/scorer giữ nguyên.

## 14/10/2026 — T113E: CLOSED_FAILED_EXPERIMENT, default OFF

[Báo cáo và disposition](../operations/t113e-question-bound-20261014.md): shared
catalog/policy đã triển khai và verify, nhưng live dừng ở27/48slots vì đáp án E
đổi điều kiện học ít nhất1học kỳ thành cam kết học1kỳtươnglai. Verifier PASS
không phát hiện lỗi đó.21NOT_RUN,136Qwen/0judge, không retry/resume/reset.
13matchedframes source-correct7LEGACY/8E sau adjudication, không phải bằng chứng
superiority hay qualityPASS. ActualworkflowERROR3LEGACY/0E; NOT_RUN tách riêng.
Profile giữ OFF, không web promotion; giữ Hybrid+Hierarchy+router và mọi guard.
Closure root2713PASS/1existingwarning, focused131T113Etests; Ruff/mypy245PASS,
10protectedhashes và bookrag-verifyPASS. Frozenruntime/rawscores/labels không sửa;
adjudication và finaldisposition mới nằm ở tmp/t113e/live-20261014.
Mốc thí nghiệm đã đóng thất bại, không phải task chất lượng đã hoàn thành.
Hướng/code/batch tiếp cần quyết định riêng; T109/T116/finalquality vẫnOPEN.

## 14/10/2026 — T113D VERIFIED; T121A1–A4 COMPLETE_DIAGNOSTIC

[Consolidation receipt](../operations/t113d-consolidation-20261014.md): shared
source/ID/error boundary và primary/secondary visible provenance đã kiểm xuyên
consumers; root2468PASS/Ruff/mypy215PASS, ownership mutation caught. Source ZIP
545files (219untracked), isolated import PASS;7protected inputs/3canonicalPDF
hashes nguyên. D4 không gọi real provider; không quality/superiority promotion.

User đã duyệt protocol/caps live mới [ADR0087](../decisions/0087-branch-contribution-live-protocol.md).
T121A1 APPROVED; A2 harness/parity/review đạt113focused/2582rootPASS,
Ruff packagesPASS/mypy240PASS. Judge có saved-response
replay/seal; thiếu điểm giữ unknown. Freeze374inputs/snapshot552files đã khóa;
A3 smoke8/8PASS_DIAGNOSTIC_ONLY/39Qwen/4handledERROR;
development200/200settled1115Qwen/53handledERROR;judge360stages/82DeepSeekcalls,
COMPLETE/0evaluationfailures, saved response replay/lineage/sealsPASS.
Rà AI24randompairs +targetedcases riêng;10protectedhashes nguyên.
[Kết quả/disposition](../operations/t121a-branch-contribution-20261014.md):
N/H/T/ARecall@5=54,07/51,85/52,22/52,22%;StrictPOST20/21/14/19trên45,
mọi adjustedCI chứa/chạm0, không superiority/equivalence/legal quality claim.
H/Tpost14both,7Honly,0Tonly,24neither;52/53ERRORởclarification_grounding.
Giữ Hybrid+Hierarchy+router, không promote. T113Esharedquestion-boundanswerability/
obligation scope chỉPROPOSED/chờcontract trướccode/live;T118–T120DEFERRED_BY_A4.
T109/T116quality/T121B–T124final vẫnOPEN. Các checkpoint D1
và plan-not-implemented dưới đây là lịch sử trước consolidation, không là trạng
thái code hiện hành. Không chạy code mới dưới freeze T117.

## 14/10/2026 — T113D1 COMPLETE_CONTRACT; T113D2 READY

Đã kiểm consumer matrix và chốt [source/reference boundary](../specs/t113d1-shared-source-boundary-v1.md)
chung cho clarification/generation/verifier/arithmetic/repair/API và common methods.
Synthetic reproduction chạy lại khớp:11source cases,4literal controls,4ID consumers,
1public workflow và2API requests; không gọi model thật. Xác nhận page-end/hidden
source/clipped-source guards bất nhất và oversized ID thoát ValueError thành
INTERNAL_ERROR ở REST/SSE. Receipt:
`tmp/consolidation/t113d1-20261014/verification.json`;224source/protected-input hashes nguyên.

**Chỉ hoàn tất contract/tái hiện; chưa sửa runtime hoặc đo quality.** D2 source
consistency READY →D3 bounded IDs/errors →D4 technical acceptance mới mở ablation
preparation. T113D tổng thể cònOPEN; model/router/scorer/gold và old runs giữ nguyên.

## 14/10/2026 — Hướng mới được duyệt: consolidation rồi branch ablation

**PLAN_APPROVED / IMPLEMENTATION_NOT_STARTED / NEW_LIVE_NOT_RUN.** Theo
[ADR0086](../decisions/0086-consolidation-before-branch-ablation.md), giữ Hybrid +
Hierarchy + LLM router, tạm dừng feature expansion. Ưu tiên T113D1–D4 (source/ID/
error consistency, defaults/docs/integration và reproducible snapshot) →T121A1–A4
(nativeHybrid/internalHybrid/forcedHierarchy/actualAdaptive paired measurement)
→report và quyết định dựa trên bằng chứng. Không dùng Graph baseline thayHierarchy.

Review đã tái hiện page/source guards khác nhau giữa clarification/generator/
verifier và oversized ID có thể gây uncaught ValueError ở generation. Root2.376
PASS là kiểm kỹ thuật lịch sử, không chứng minh hết conflict hoặc đáp án đã tốt.
Mỗi bug phải tái hiện thành test; không mở rộng scope thành semantic redesign.

T118/T119/T120 và reviewer hypotheses mới chờ contribution report; T109/T116quality
vẫnOPEN/profilesOFF. Giữ model/embedding/gold300/corpus/index/Tree/Graph/Mapping,
không re-review300 hoặc thay scorer để thắng. Offline chuẩn bị tự nối checkpoint;
batch ablation cần protocol/caps/stops/statistics/review/freeze mới chốt trước live,
không dùng quyền/counter/reservation dư của T117 đãđóng. Chưa sửa runtime/gọi model
trong lần lập hồ sơ này. Task/timebox/acceptance ở
[plan hiện hành](../../tasks/plan.md#milestone-consolidation) và
[task plan](../../tasks/adaptive-consolidation-ablation-plan.md).

## 14/10/2026 — T113C COMPLETE_OFFLINE

Đã sửa canonical-whitespace source witnesses cho cả clarification requirements/
release; giữ số/phủ định/node/doc/page và literal caller facts. Source/domain
rejection có safe category/reason/path/hash; max2attempts/public unions giữ.
99focused/2376rootPASS,1warningcũ,Ruff packagesPASS/mypy215PASS; mutation bị bắt.

Replay đủ158saved groundingresponses qua fake provider:22old-rejected nay qua
callback cơ học;3old-accepted nay bị chặn quote không thuộc canonical node.
Mới33accepted/66source-rejected/59domain-rejected, không là workflow recovery,
điểm mới hoặc chứng minh legal accuracy.355archive inputs/11original artifacts
hash nguyên; gold/bundle nguyên. Không inference live hoặc sửa raw/score/freeze cũ.

Runtime đã thay đổi, cần profile/freeze mới trước live; T109/T116quality OPEN.
Đề xuất semantic contract/controls sau T113C đã được ADR0086 thay thứ tự bằng
consolidation rồi ablation. Không tự thay router/retriever hoặc mở live mới.
[Receipt](../operations/t113c-source-witness-20261014.md).

## 14/10/2026 — T117/C2 COMPLETE_DIAGNOSTIC (trước T113C)

Hoàn tất mốc B3c2+T124A →freeze355inputs →development200rows/1035Qwen →
saved360stage judgments/110DeepSeek →fixed12/30Qwen+12DeepSeek →source adjudication.
Đủ360groundedstage slots/48random/20behavior vàfixed12 reviewed USER_DELEGATED_AI,
không human-certified. Journals/caps/input hashes khớp, không reset/rerun.

Strict POST provisional Dense18/45,Hybrid22/45,Graph16/45,Adaptive19/45;
chưa chứng minh Adaptive vượtHybrid.70development ERROR đều clarification_grounding;
fixed có mộtHTTP503, không gộp với lỗi schema. Presented Adaptive context recall
100%theo groups đã khóa nhưng18/45final context0: ưu tiên shared gate/answer pipeline,
không quy mọi lỗi cho retrieval/graph. Đề xuất T113C whitespace witness/diagnostics;
chưa sửa runtime, đổi model, mở live mới hoặc promote T109/T116quality.
[Báo cáo C2 và artifacts](../operations/t117-c2-diagnostic-20261014.md).

## Checkpoint trong batch14/10 — T117C RUNNING (đã kết thúc ở mục trên)

Production overlay đã seal355inputs SHA
`587a661a86cf0c71588c6c82fd8b4c71dac52d14368b72be0fd3f7c3d94243ab`;
exclusive development reservation đã tạo. Raw ở
`tmp/t117/v6-development-20261014`. Slot đầu COMPLETE, wire model đúng
qwen3-5-4b; bộ đếm đang tăng theo attempts journal. Pipeline sẽ chấm saved
PRE/POST, rồi fixed12 nếu không gặp mandatory stop. Chưa có kết luận điểm số.

## 14/10/2026 — B3c2 và T124A offline COMPLETE, chuyển execution

Judge/fixed-source/caps/dedupe/dependency wiring và family bootstrap/report đã
triển khai. Focused38/root2329PASS/1existingwarning,RuffPASS/mypy214PASS;
mutation cap bị bắt/đãrestore. Source25entries/20PDFpages reviewed AI; accepted
smoke343inputs nguyên, final dry execution355inputsPASS. Bước hiện hành seal
overlay rồi T117C/D; chưa có điểm live mới ở checkpoint này.
[Verification](../operations/v6-downstream-ready-20261014.md).

## 14/10/2026 — kế hoạch làm việc liên tục đã thống nhất

User duyệt bàn giao theo mốc lớn. Plan/todo hiện nối **B3c2 + T124A → B3c final
freeze → T117C/D → report C2**; task con là checkpoint nội bộ, tự chuyển tiếp khi
gate đạt. Quyền protocol v6/live/source review đã duyệt được kế thừa. Bổ sung
acceptance judge/fixed12/review selection/stats và điểm dừng theo protocol; cập
nhật các chỉ dẫn v5 lỗi thời và đánh dấu T95 merge là hồ sơ đã hoàn tất.

Rà readiness read-only: accepted smoke replay PASS_DIAGNOSTIC_ONLY/54calls lịch
sử/343inputs; production overlay và development reservation chưa có. B3c2/T124A
vẫn chưa triển khai hoàn tất, nên chưa mở live200. Lượt này chỉ cập nhật kế hoạch,
không sửa runtime, dataset, protocol/freeze cũ hoặc gọi model.
[Mốc thực hiện và nghiệm thu](../../tasks/plan.md#milestone-t117).

## 14/10/2026 — T117B3c1 receipt/generation policy offline COMPLETE

Đã nối generation runner với đúng accepted v6 smoke bằng hash/replay gate,
separate evaluation overlay và reservation theo protocol gốc, không theo output.
Cap6400Qwen/32workflow/200rows giữ đủ PRE/POST/errors/NOT_RUN; không đổi runtime
đã qua smoke hoặc gold300. 26newtests/82focused/2305rootPASS (1warning cũ),
RuffPASS/mypy226filesPASS; mutation bị bắt/restore đúng hash. Replay receipt thật
343inputs và execution dry preflight346inputs PASS,335runtime inputs cũ nguyên.

0newQwen/0DeepSeek, chưa production overlay/reservation/comparison200/fixed12.
B3c tổng OPEN: bước tiếp B3c2 enforce judge global720attempts và fixed12 literal
source freeze/caps72Qwen/24DeepSeek, rồi mới final execution freeze/T117C/D.
Field policy720 chưa là judge transport guard; judge vẫn provisional, không
quality release hoặc bằng chứng Adaptive vượt baseline.
[Receipt](../operations/v6-downstream-generation-20261014.md).

## 13/10/2026 — v6 smoke COMPLETE/PASS_DIAGNOSTIC_ONLY

Đúng10settled slots,54/320Qwen/max12workflow/0judge,551378tokens;
START54/FINISH54, model/role/nativeparity/hash/context/source và real web/API/SSE
PASS. SevenANSWER/oneABSTENTION/oneCLARIFICATION/oneGENERAL; không coi là điểm đúng.
One corrected Graph generation schema error giữ trong raw/issues; strictTechnical
FAIL/v6diagnosticPASS theoADR0085, qualityNOT_ESTABLISHED. Web screenshot/source44
đã kiểm, lint/typecheckPASS, owned services đóng, freeze/source hashes nguyên.

T115 liveparity/adapter scope vàT117B3b COMPLETE. T109/T116/T118 qualityOPEN;
smoke còn lỗi nghĩa/clarification và AdaptiveABSTENTION dù đủ locked support
groups trong context. Không sửa prompts/router theo2smoke families hoặc chấmjudge.
Bước tiếp B3c downstream receipt/cap/freeze enforcement trước T117C/D; comparison200
vàfixed12 chưa chạy. [Receipt](../operations/v6-smoke-20261013.md).

## 13/10/2026 — v6 gate/freeze offline COMPLETE; smoke chưa chạy

User duyệt disposition C2/ADR0085. Pure diagnostic gate giữ handled output/
semantic failures là outcomes, vẫn chặn infra/model/lineage/parity/context/web
lỗi và method thiếu draft. Shared eval writer opt-in reporting, v5 gate default
giữ; không đổi query-time router/retrieval/prompts/guards hoặc gold/index.

52focused/2279rootPASS, existing1warning, RuffPASS/mypy224filesPASS;
mutation6FAIL caught/restore. Freeze `tmp/t117/protocol-v6-20261013` pin335inputs,
same50exactbytes/45grounded5behavior/common-v3, validationPASS. Không.env/live;
Qwen0/judge0, reservation chưa có. Bước tiếp B3b smoke10/cap320/0judge; chưa mở
comparison200/fixed12. T109/T116/T118 qualityOPEN, sources-firstOFF/R1STOPPED,
judgeprovisional; v5/T118 receipts giữ nguyên.
[Receipt](../operations/v6-gate-freeze-20261013.md).

## 13/10/2026 — C2A replay hoàn tất; chờ disposition diagnostic v6

Saved verifier replay12/12 khớp exact messages/effective schema/final verdict;
giữ16rows củaT118A,0network. Rà AI core conclusion/applicability cho thấy3false
accepts và3false rejects; local semantic checks đềuPASS trên12drafts. Không gọi
đây là Strict accuracy, calibration hoặc human legal review.

Công cụ audit offline mới trong eval package,19focused/519eval/2239rootPASS,
RuffPASS/mypy61filesPASS, mutation caught/restorehash. Runtime/schema/prompt
trả lời, router/retrieval, gold/index và frozenT118 inputs không thay đổi.

Đề xuất soạn v6 diagnostic trên shared contractv3: giữ runtime gates nhưng cho
handled output/semantic errors là outcomes có trace, để đo bốn methods trước
khi chọn sửa tiếp. **Chờ user approval**, chưa protocol/freeze/live mới, batch200
chưa mở. V5 giữFAIL, sources-firstOFF, R1 không mở lại; T109/T116/T118 qualityOPEN.
[Audit](../operations/c2-saved-verdict-audit-20261013.md),
[đề xuất](../specs/c2-diagnostic-next-step-v1.md).

## 13/10/2026 — T118A đo đủ, FAIL_TO_PROMOTE/default OFF

Sources-first chỉ đổi payload key order, không nguồn/system/schema/decoding;
helper/role/repair/runtime/native parity đã kiểm. Root2220PASS/RuffPASS/mypy221PASS,
mutation caught/hash restored. User-approved fixed-context8inputs/16pairs đo
38Qwen calls/424461tokens/0judge:14COMPLETE/2ERROR,4output-attempt errors,0transport
errors. 8/8initial paired requests parse-equivalent với cùng system/schema.

Rà nguồn: sửa được2drafts trước đây nhưng regression đối chứng học cải thiện;
verifier còn bác đáp án đúng và nhận đáp án trộn phạm vi/sai điều kiện. Vì thế
không promote hoặc chạy thêm hypothesis này; web vẫn default OFF, Hybrid/Hierarchy
và gold/index giữ nguyên. T118A experiment CLOSED; T118/T109/T116 quality OPEN,
batch200 chưa mở. Bước kế tiếp C2 review saved verdicts/necessity/per-document
scope và chốt contract trước experiment mới, không mở lại R1/sweep.
[Receipt và raw hashes](../operations/t118-sources-first-20261013.md).

## 13/10/2026 — shared contract v3 đã sửa; live kỹ thuật đạt, chất lượng còn lỗi

T117B2c implementation/offline COMPLETE: runtime server-owned coverage độc lập
R1, source-bound pending release, conditional propagation initial/repair/verifier
và native common parity. Root2.210PASS/RuffPASS/mypy219filesPASS; ownership
mutation bị bắt/restore hash. Gold/Tree/Graph/Mapping và v5/R1 receipts nguyên.

User-approved live4 riêng:21Qwen calls/193.574tokens/0judge,4/4 technical PASS,
không output-attempt/provider errors, không whole-case retry. Câu GPA thiếu dữ
kiện đã CLARIFICATION thay kết luận sai. Nhưng source review còn sai chủ thể
thời hạn chương trình, tự thêm quyền 3 năm mà thiếu điều kiện hết thời gian tối
đa; clarification mới hỏi PERIOD, chưa đủ cohort/unit policy. Verifier vẫn PASS
ở hai đáp án sai nghĩa, nên không coi technical4/4 là legal accuracy.

Actual routes của bốn câu là Hierarchy; Hybrid còn nguyên/đã kiểm offline, chưa
full-method/web acceptance cho profile v3. T109/T116 quality, T115D/T117C/D vẫn
mở; không chạy batch200 hoặc sửa lại frozen v5. Chuẩn bị T118 fixed-context
packaging/use-of-evidence theo lỗi đã xác nhận, không mặc định sửa graph/router.
[Bằng chứng và hashes](../operations/shared-answer-contract-v3-20261013.md).

## 13/10/2026 — smoke v5 đo đủ10slots, technical gate FAIL

Theo ADR0082 đãchạy6NOT_RUNslots, nối20+37=57Qwencalls/noreset,DeepSeek0;
combined10/10COMPLETE,678370totaltokens, segmentedfreeze.0HTTP/providererrors,
4roleoutputvalidationfailures;pilot-019 trảANSWER sai thayCLARIFICATION dù
nguồn vềyearthreshold/cảnh báo đãcó vàverifierPASS. Outside-scope refusalPASS,
realweb/API/SSE/canonicalsource trướcđóPASS. Model/service kết nối được nhưng
technical/behavior gatechưađạt; không mởdevelopment200/fixed12/judge hoặc promote.
Root2165PASS/Ruff/mypy218PASS,4finalhash-case testsPASS; originalhistory/gold/
corpus/index nguyên. T117B2aexecutionCOMPLETE, T109H2/T115Dreadiness cònOPEN;
next offline contract/clarificationreplay, khôngprompt sweep hayresetbatch.
[Từng lỗi/receipts](../operations/v5-smoke-continuation-20261013.md).

## 13/10/2026 — smoke v5 INCOMPLETE, generated-input freeze đã sửa offline

Run `tmp/t117/v5-smoke-20261013`:4/10COMPLETE,6NOT_RUN,20Qwen/0DeepSeek,
0provider/schema errors; cảbốnmethods trảANSWER trênpilot-002. Realbrowser1PASS,
onePOST/SSEdone/canonicalsourcepage44 visible. Batch dừngINPUT_DRIFT vì Nextdev
tự đổi generated`next-env.d.ts` mà harness freeze nhầm; rawFAIL giữ nguyên.
Future-freeze exclusion có testRED→GREEN15focused/Ruff/mypy59PASS; không bỏ
guard authoredcode/config. Development/fixed12/judge chưa chạy; cần explicit
disposition trước continuation, không reset reservation/cap. OverallT109/T116
quality vàH2/T115Dacceptance còn mở. [Receipt](../operations/v5-technical-smoke-20261013.md).

## 13/10/2026 — v5 được duyệt, chuẩn bị smoke có kiểm soát

User duyệt protocolv5/ADR0081; approved protocol/lock giữ nguyên. B2a smoke
execution policy đã triển khai: cap320/32workflow, per-freeze reservation,
deadline8h/streak3, request/schema/response/usage receipts, runtime freeze và
NOT_RUN đủ10rows. Shared baseline runtime chỉ thêm execution hooks; default
router/retrieval/LEGACY không đổi. Một slot Adaptive đi qua real browser/API/SSE,
không extra inference. B2b development/fixed12/judge/adjudication còn conditional.
Verification root2160PASS/1existingwarning,21focusedPASS sau edits cuối, RuffPASS,
mypy217PASS,web lint/typecheckPASS; cap mutation1FAIL→restore6PASS. Live chưa chạy
ở mốc chuẩn bị này. Không promote hoặc đóng T109/T116quality từ approvalv5.

## 13/10/2026 — T117A/T113B hoàn tất, v5 chuẩn bị offline

Audit savedT104150pairs/15errors/23abstentions và R1old8/witness32 đã đối chiếu;
giữ UNKNOWN khi thiếu snapshot/field subtype, không quy context0 thành retrieval
miss. Shared arithmetic guard sửa equation/prose/citation boundary vàsameclaim
conclusion; cả4commonmethods dùng cùngbehavior. Root2146PASS/1existingwarning,
127focusedPASS/RuffPASS/mypy196PASS; arithmetic-onlyreplayR1savedpositivePASS,
không chạy lạiR1model/đổiscores. [Audit](../operations/saved-workflow-audit-t117a-20261013.md),
[T113B](../operations/calculation-layout-t113b-20261013.md).

T109H1technicalmatrix/T116E1spanIDcontract đã chuẩn bị; T117B1v5draft +generic
freezerPASSsame50IDs/45grounded/5behavior, machinePENDING_REVIEW.0providercalls,
gold300/env/index/R1/v4history nguyên; guardcode đổi cần newruntimefreeze.
T117B2run-policy enforcement +approval còn mở; live chưa chạy theoADR0080.
[V5review](../evaluation/empiriolabs-development-protocol-v5.md),
[judgecontractE1](../specs/judge-server-owned-spans-v1.md).

## 13/10/2026 — đã rà backlog và cập nhật kế hoạch, chưa triển khai lượt mới

Theo yêu cầu user: kiểm13task chính còn mở, code/common runner và outcomesR1;
đã sắp lại **T117A audit saved traces → T113B arithmetic layout → T109H/T117B
technical readiness và protocol diagnostic**, cùng T116E1 thiết kế span IDs và
T125/T126A tài liệu/tái lập. T118–120 chọn theo evidence ở C2; router không bắt
buộc đợi xây thêm Hierarchy. T124A paired statistics còn cần code/verification.

Đây là thay đổi kế hoạch; providerCalls0, không runtime/gold/env/index edits.
R1 vẫn STOPPED; T109/T116 quality OPEN, T115/T117live vẫn chưa mở theo ADR0080.
V5 diagnostic cần review trước live; frozen v4/sample/scorer/history giữ nguyên.
Không rà lại300 đã được user duyệt. [Audit/điểm nghẽn](../operations/adaptive-bottleneck-review-20261013.md),
[plan hiện hành](../../tasks/plan.md), [todo](../../tasks/todo.md).

## 13/10/2026 — R1 đã chạy, quality gate FAIL/INCOMPLETE, mặc định vẫn OFF

User duyệt ADR0080/next-mechanism contract. T109 frozen requirements-before-draft
đã nối cả Hybrid/Hierarchy/common native workflow bằng Python opt-in; giữ raw
caller và nguồn cố định, không semantic repair/retry. T116 ANSWER_WITNESS_V3
có checklist riêng offline, literal answer spans, strict IDs/JSON/hash freeze.
LEGACY/V2/default web/source300/corpus/index không đổi. Freeze/rà trước live;
T109old8FAIL22calls (5/8matches,1falseaccept,2falserejects); T116old32INCOMPLETE
44calls (20scored/12witnesserrors). Tổng66calls, các batch sau SKIPPED_BY_GATE.
R1implementation/experiment/reportCOMPLETE; T109/T116quality vẫnOPEN. Dừng
hypothesis đúng ADR0080, không tuning/promote hoặc mởT115live/T117. Root2119PASS,
Ruff/mypy196PASS; post-run frozen/source/hashbindingsPASS, không legal accuracy.
Diagnostic-only cần approval protocol/dependency riêng, chưa chạy.
[Receipt/từng lỗi](../operations/t109-t116-next-mechanism-20261013.md).

## 13/10/2026 — T111 đóng theo xác nhận của chủ đề tài

User xác nhận toàn bộ 300 câu đã duyệt và không cần rà lại. T111A/B/T111 được
đóng trong phạm vi **user-approved development benchmark**, không phải tập
held-out độc lập. Approval/lock sidecar bind đúng source SHA-256; source/schema/
Tree/3PDF và candidateStatus giữ nguyên. Verify schema300/300, hashbindings10/10,
276families/268grounded/11clarification/21insufficient PASS; không gọi provider.
Packet QC PENDING lịch sử giữ nguyên; không suy agent hoặc independent human
review mới. T109/T116 quality vẫn OPEN, T115 live/T117 chưa được mở từ approval.
[Receipt/lock](../operations/benchmark-lock-t111-20261013.md),
[ADR0079](../decisions/0079-user-confirmed-benchmark-approval-and-development-lock.md).

T115 preflight13/10: frozenprotocolv4/sample50 hợp lệ,57nativefilehashes nguyên
từT115A,512chunks/context36000/canonicalTree parity PASS;48focusedtests PASS.
ProviderCalls0; T115live/T117NOT_RUN. HướngT109/T116 đổi cơ chế được ghi
PROPOSED, cần duyệt contract/budget trước implementation/live; không tiếp tục
tuning cùngprompt hoặc promoteV2. [Receipt/next gate](../operations/t111-t117-transition-20261013.md).

## 13/10/2026 — T111A QC/review packet hoàn tất offline

Đã có puretypedQC và safeCLI/manifest/PENDING review packet cho toàn300candidate.
Schema300/300,evidence541/541 ởnode/doc/path/hash/page-range/quote,0blockers;
284literal/257whitespace-normalized,276families/22sharedgroups/46rows,
16exact-question/familyT116overlaps. Cờ phạmvi pilot-181 làproxy, không auto-relabel.
Source/schema/Tree/3PDF giữhash,status300CANDIDATE_UNREVIEWED khôngđổi; providerCalls0.
300C1/C2/PDF/duplicate reviews PENDING,humanReviewedfalse/heldOutfalse; đây không
semantic/legal correctness hoặc benchmarkfinal. T111A[x],T111B/T111 tổngOPEN.
Eval410/root2037PASS/1existingStarlettewarning,Ruff/mypy193PASS; mutation2FAIL
caught và post-run17input/4artifact/2code hashesPASS. Khôngruntime/provider/
judge/corpus/index changes hoặc mở T109/T116quality/T117gate.
[Receipt/từngcờ/phiếu300câu](../operations/benchmark-qc-t111-20261013.md).

## 13/10/2026 — T116D hai batch complete, confirmation chưa đạt

User duyệt ADR0078: generic opt-in EXPLICIT_FRAMEWORK_V2, LEGACYdefault/prompt/hash
giữ nguyên, cùngDeepSeekofficial/temp0/output2048/thinkingdisabled vàrubric/gate.
Cả64input/nhãnAIủyquyền frozen trướclive; fresh32/8families khácđãrà17canonicalpages.
DevelopmentPASS32calls/FA0/FR0/errors0; confirmationINCOMPLETE33calls/FA1(cal-032),
FR0/1schemaerror(cal-019), axis mismatchcal-020/cal-032. Tổng65calls/64uniqueinputs,
không selective retry/relabel/nới ngưỡng; humanReviewedfalse/heldOutfalse.
T116D experiment/reportcomplete, **T116quality vẫnOPEN**, không promotejudgeV2/
T109/T117/final hoặc suyAdaptivewin. Root2006PASS/1existingwarning/Ruff/mypy191PASS;
post-run source/snapshots/attempts/dedup/mẫu số auditPASS. Khônggold/runtime/corpus/
index/model/`.env` changes. Tiếp công việcT111/QC/T125 theo plan, không judge sweep.
[Receipt/từng lỗi](../operations/judge-calibration-t116d-20261013.md).

## 12/10/2026 — T116 reviewed/frozen/live complete, quality gate FAIL

Theo user delegation ADR0077:32source/reference/axes AIreviewed,8families/16+16,
humanReviewedfalse. IndependentAI13PDFpages; các decisions frozen trước live,
không labelscore theojudge. ActualDeepSeekofficial/deepseek-flash/temp0/output2048/
thinkingdisabled32calls,48,047s,0errors. StricttrueAccept16,trueReject15,
falseAccept1(cal-020),falseReject0→**FAIL** vì toleranceFA0.6axis mismatches;
judge nhận ra sai phép chia nhưng choReasoning1. T116A/Breview/Cmeasurement
complete, T116quality tổng cònOPEN; không promote/final/humantruth/superiority.
Không sửagold/corpus/runtime/scorer/model/index. T109/defaultOFF giữ nguyên.
Root1991PASS/1existingwarning/Ruff/mypy191PASS; delegated/default-deny, reference/
source/profile/provenance drift và rawfailedcontent đãtest/review.
[Scores/bất đồng/artifacts](../operations/judge-calibration-t116-20261012.md).

## 12/10/2026 — T116B1 pilot32 prepared, nhãn human/judge còn chờ

Đã frozen metadata selection8families, source audit trực quan13canonicalpages,
author32variants với16Strictpositive/16negative **đề xuất**. Typed builder giữ
source spans/canonical metadata, balance và exact-input dedupe; labels/rationale
tách blinded JudgeInputs. Review sheet32PENDING, sourceReviewedfalse và scores
null; human0/32, NOT_READY. Không gọi API hoặc sửa gold/runtime/scorer/corpus.
Eval335PASS/root1962PASS/1warning/Ruff/mypy48PASS; balance mutation3FAIL caught,
production file không đổi. T116B2 human source/reference/axes freeze và T116C
live riêng còn mở; không calibration PASS hoặc bằng chứng Adaptive thắng.
T109/C1 vẫn OPEN/defaultOFF theo ADR-0076. Phát hiện extraction phụ2014 ghi rõ
trongreceipt, không dùng phần chưa kiểm trong authored answers.
[B1 receipt/phiếu32answers](../operations/judge-calibration-pilot32-preparation-20261012.md).

## 12/10/2026 — T110E/T116A foundations đã chuẩn bị offline

ADR-0076 user duyệt đổi ưu tiên. Protocol v4 freeze/loader PASS, cùng50IDs/
45grounded/sample/scorer/common profile v3; user duyệt v4 units/budget/statistics
qua hash-bound approval riêng, T110complete. T116A typed
prep API/CLI + blinded packet7items/2families, human labels/reference/tolerances
pending,0APIcalls; user duyệt pilot32/8families/16Strictpositive16negative,
FA0/FR≤2/0errors trước outputs. T116B human source/labels chưa complete.
T125A outline/evidence ledger xong, chưa sửa luận/điền scores.
Prep13PASS/eval320PASS/root1947PASS/1warning/Ruff/mypy47PASS; mutation hash caught.
T109/C1 OPEN/defaultOFF; T116B/C và T117/final chưa mở. Không gold/scorer/corpus/
model/judge/runtime changes hoặc xem prep như calibration PASS.
[Receipt/phiếu rà](../operations/evaluation-foundations-20261012.md).

## 12/10/2026 — T109 integrated attempt chưa đạt readiness

ADR-0075 target-claim prompt + safe constraint-aware correction, giữ schema/
source/semantic gates/two attempts/defaultOFF. Independent RED8FAIL/4PASS→12PASS,
mutation7FAIL; focused827PASS/root1934PASS/1warning/Ruff/mypy187PASS. Live frozen exact8controls:
14requests/60271tokens,2local false positives,3invalid local attempts,
1output failure/3NOT_RUN. Source audit xong; không HTTP400/nhãn dài, nhưng model
còn bỏ tiền đề cần hoặc ép ngoại lệ cho claim hạng ban đầu. G4/web-SSE profile
mới SKIPPED_BY_GATE, T109/C1 OPEN. Chưa hoàn tất trong contract/policy hiện tại;
không tiếp prompt tuning vụn/promote hoặc lấy unit PASS thay readiness.
[Receipt/giới hạn](../operations/t109-integrated-completion-20261012.md).

## 12/10/2026 — T109G3B grammar tương thích; semantic gate vẫn chưa đạt

User duyệt ADR-0074: generation grammar riêng, full server acceptance giữ đủ.
Independent RED/mutation; focused814PASS/root1921PASS/1warning, Ruff/mypy187PASS.
Frozen v2 live14requests/59342tokens, thinkingOFF: không còn HTTP400, nhưng hai
local PASS sai, một PROVIDER_OUTPUT_ERROR sau hai attempts/claim, ba NOT_RUN.
Every-attempt source audit đã hoàn tất; source ownership không chứng minh đủ
tiền đề hay đúng FACT. G3B NOT_PASSED/G4 SKIPPED; T109/C1 OPEN/defaultOFF.
Tổng24/40requests gồm lịch sử/diagnostics; không tự dùng phần dư tuning/promote.
Không đổi gold/scorer/corpus/model/judge hoặc web. Next B5 cần contract riêng
cho target-claim entailment, FACT và bounded correction trước triển khai.
[Receipt và kết quả kiểm](../operations/t109-premise-grammar-confirmation-20261012.md).

## 12/10/2026 — T109G3B đã code/kiểm offline; live bị schema HTTP400

ADR-0073 premise-bound RULE/FACT catalog + compact typed review, strict ownership/
status/check-code validation, isolated local review/private feedback và shared
FAST/DEEP/native parity; defaultOFF. Independent RED/mutation, focused792PASS,
root1899PASS/1warning119,36s, Ruff/mypy187PASS. Frozen8controls giữ nguyên7G3;
live dừng đầu ca vì HTTP400,7NOT_RUN, không grounded review/source-audited verdict.
Distinct transport diagnostics chứng minh simple schema200, full schema400,
contains/uniqueItems400 trên schemas nhỏ. Tổng10requests gồm diagnostic controls,
không legal accuracy, no judge/Modal/corpus/gold/scorer changes. G3B NOT_PASSED,
G4 SKIPPED_BY_GATE; T109/C1 còn mở. Điều chỉnh grammar/full-server-validation
cần duyệt vì khác wire acceptance; không tự bỏ kiểm tra hoặc promote web.
[Receipt/next contract](../operations/t109-premise-bound-review-20261012.md).

## 12/10/2026 — T109G source-first đã kiểm; G3 chưa đạt/G4 chưa chạy

ADR-0072 opt-in source-first schema/input, reasons cho local flags, wire/server
invariant và effective schema visible trong prompt; giữ gates/attempt bounds.
FAST/DEEP và native common workflows cùng policy, default web/legacy không đổi.
Independent RED, focused107PASS/root1830PASS/1warning102,66s,Ruff/mypy186PASS;
mutation caught. Live ba phiên tổng12calls/34413tokens, thinkingOFF/no judge/
Modal; v3 lookup đúng và holistic chặn ngoại lệ, nhưng ca ngưỡng vẫn output
failure/raw source-premise defects;4controls NOT_RUN. Không accuracy/gain claim.
G1/G2/G3 measurement complete, G3 gate NOT_PASSED, G4 SKIPPED_BY_GATE; T109/C1
còn mở, chưa promote/T116/T117. Next G3B: source-premise obligations + review
contract nhỏ, không prompt tuning/ngẫu nhiên hoặc nới gate. Pins/gold/scorer giữ.
[Receipt/diagnosis/next gate](../operations/t109-source-first-verification-20261011.md).
Live/frozen artifacts thực hiện đêm11/10; báo cáo hoàn tất sau0h12/10VN.

## 11/10/2026 — T109F holistic repair audit đã kiểm; readiness còn FAIL

ADR-0071 giữ full-context audit khi isolated local review FAIL; giữ local lỗi
và gửi bounded/private source warning vào repair. Legacy/default web không đổi.
RED12FAIL/3PASS, mutation14FAIL/restored17PASS, workflow662PASS/root1782PASS,
Ruff/mypy186PASS. Fixed-context live3audit calls/17897tokens,0provider failures:
khôi phục ngoại lệ chưa dùng nhưng local đọc sai quy tắc/ngưỡng vẫn còn. Local
outputs replayed, không đo local-verdict accuracy mới hoặc live repair/full
workflow/web; không promote hay đóng T109/C1. Tiếp rule-local controls/prompt/
flags, giữ gold/scorer và mọi failures.
[Receipt và source review](../operations/t109-holistic-repair-audit-20261011.md).

## 11/10/2026 — T109E source backfill đã kiểm, readiness vẫn FAIL

ADR-0070 thêm development-only whole nominee backfill bằng global bytes còn
dư, không thêm source/cắt text/tăng budget/gọi LLM mới. Legacy/default web giữ.
IndependentRED15FAIL/1PASS → focused59PASS; mutation8FAIL/restored16PASS,
Ruff/mypy186PASS/root1765PASS/1warning115,00s. Exact saved-selection replay
20847→30391bytes, giữ thêm3sources gồm Điều5/2022, cùng14saved calls/no network.

Live7controls:119calls/551247tokens/338,013s,0provider failures; thinking OFF,
không judge/Modal. Source-loss hẹp được chữa, nhưng5ABSTENTION; correct lookup
bị verifier đọc sai D trở lên, scenario bỏ ngoại lệ hoặc mất nominee trong scan,
clarification chưa ổn định.1CLARIFICATION chỉ đạt boundary,1offscope refusal.
Đây là diagnostic âm về readiness, không accuracy score/superiority. Hash pins,
gold/T109B giữ; T109/C1/T109C3-B/C còn mở. Next: rule/fact/flags và repair feedback
trên saved controls, không bỏ verifier/nới gate hoặc promote vào web/comparison.
[Receipt và đối chiếu nguồn](../operations/t109-source-backfill-20261011.md).

## 11/10/2026 — T109D diagnostic hoàn tất, thinking chưa được promote

ADR-0069 triển khai opt-in Python chỉ EmpirioLabs DEEP/request thinking1024;
router/FAST/planner và judge không đổi. Default web/comparison vẫn OFF, không
env switch. Paired v1 đo16calls; cặp sai citation fixture được giữ/exclude khỏi
quality, corrected fixture v2 đo2calls. Tổng18calls/73269tokens; không retry
failed control/judge/Modal. Thinking sửa một số inputs nhưng thiếu tiền đề vẫn
sai, claim review chưa ổn định và một call142,53s bị truncated16384tokens.
Không coi completion count là reasoning count; thinking telemetry UNKNOWN.

TDD initialRED12FAIL/8PASS; final provider/factory66PASS, mutation1FAIL/restored,
RuffPASS/mypy186PASS/root1747PASS/1warning117,88s. Hash pins/gold/T109B giữ.
T109D complete chỉ diagnostic; T109/C1 và source-loss/rule-review readiness còn
mở. Không bật thinking cho web hoặc dùng receipt web cũ chứng nhận policy mới.
[Receipt, source review và next gate](../operations/t109-bounded-thinking-20261011.md).

## 11/10/2026 — T109 source-review đã kiểm, live readiness vẫn chưa đạt

ADR-0066–0068 triển khai opt-in selection/scan/indexed rule review, private repair
feedback và common answer-profile parity; default web/comparison giữ legacy.
Live v3/v4/v5/v6 giữ failures: 27/40/58/125calls, lần lượt
307831/517783/400892/457359tokens; v5 chỉ chạy4/7controls. Không judge/Modal,
thinking, finetune hoặc ACD. Sources có trong context vẫn có thể bị áp dụng sai;
scan cũng chưa ngăn consolidation bỏ căn cứ. Không promote hoặc đóng T109/C1.

Sửa focus chạy trước pending clarification; hoãn cả Hybrid answer packing đến
sau grounded review. Independent RED6FAIL và Hybrid RED2FAIL → focused37PASS;
RuffPASS/mypy186PASS. Final root1726PASS/1warning,96.64s.
Live v7 xác nhận boundary một câu: CLARIFICATION,4calls/19389tokens/13.962s,
không focus/generation; chưa chứng minh đầy đủ missing facts hoặc controls khác.
Bundle verifyPASS, protected gold/T109B hashes không đổi. New-profile real browser
không sẵn vì enabled surfaces rỗng; test server đã dừng, không ghi new web PASS.
[Receipt, giới hạn và next gate](../operations/t109-source-review-20261011.md).

## 11/10/2026 — T109C3-A stage-confirmed, selection/verifier còn mở

Opt-in server-owned document coverage theo ADR-0065 đã triển khai/test; strict
status/citation linkage, parser và public API giữ. Default web/comparison vẫn
legacy; chưa promote. Root1548PASS/1warning,RuffPASS/mypy185PASS, mutation10FAIL
rồi restored25PASS. EmpirioLabs fixed-input2calls/63429tokens, không correction;
schema accepted nhưng draft còn sai nên chưa readinessPASS. Offline selection
replay đúng IDs/thứ tự/text cho cả2ca:81→9 và88→11units, budget36000bytes; căn cứ
đã retrieve bị rơi ở selector, kể cả Điều21/2022 rank3. T109C3-B/C là việc tiếp,
không judge/Modal/gold/scorer change/T116/T117 hoặc superiority claim.
[Receipt và ranh giới](../operations/t109c3-coverage-and-selection-20261011.md).

## 11/10/2026 — T109C live tái hiện defects, đã sửa contract chung

EmpirioLabs v1:37calls/451996tokens, bảy ca development; fixed-stage diagnostic
5calls/108436tokens. JSON coverage sai liên kết, grounded clarification flags sai,
verifier falsePASS dù gọi audit. Giữ failures; không gọi judge/Modal/fallback.
Sửa schema diagnostic/correction, bounded clarification và citation coverage
binding chung mọi methods. Workflow437PASS/root1523PASS/1warning, RuffPASS,
mypy185PASS; mutation binding2FAIL/restored. V2 đo45calls/616828tokens: còn
coverage output error, false-abstention và falsePASS về học cải thiện2022;
source-only support diagnostic1call vẫn falsePASS. Tổng88calls/1179752tokens.
T109C3 là lát tiếp xử lý blockers, chưa readinessPASS,
không kết luận accuracy/superiority hoặc đóng human/protocol gates.
[Receipt và giới hạn](../operations/workflow-live-confirmation-20261011.md).

## 11/10/2026 — T109C đã sửa/kiểm offline, live confirmation còn mở

Diagnostics tách JSON/schema/section alignment và correction ordered IDs;
private full-workflow clarification review không còn mất pending/resolved.
Prompt pre/post thống nhất: liệt kê các khả năng không tự thay kết luận cá nhân
thiếu dữ kiện quyết định. Verifier không bỏ coverage audit chỉ vì một claim/một
document khi còn selected evidence chưa dẫn; dùng repair/gates chung cả baseline.
Giữ empty-draft answerability boundary và limits. Không rule theo benchmark.
Root1515PASS/1warning, RuffPASS/mypy185PASS, mutationA9FAIL/B1 9FAIL/C13FAIL,
restore hash; bundle verifyPASS, dataset/T109B summarySHA không đổi.
Không đọc/sửa `.env`, không inference/judge/Modal hay sửa corpus/index/scorer.
Đây chưa chứng minh Qwen hết lỗi hoặc superiority; audit có thể tăng calls/time.
T109/C1/T109C live confirmation vẫn mở; chưa chạy T116/T117.
[Receipt và next gate](../operations/workflow-defect-fixes-20261011.md).

## 11/10/2026 — T109B đã đo, có defects; readiness chưa PASS

36/40 inference EmpirioLabs,488260tokens; đủ hai retrieval branches và web
Next→API→SSE/source panel thật. Không judge/Modal/fallback hoặc sửa benchmark.
pilot-008 generation structured output bị từ chối; pilot-017 bỏ ngoại lệ dù
context có Điều47(7), verifierfalsePASS; pilot-019 abstain thay hỏi làm rõ.
Giữ toàn bộ lỗi, không gọi lại cùng case để thay kết quả. Web harness lỗi được
kiểm/fix offline; bổ sung câu web khác trong cùng cap, có raw SSE/screenshot.
Root1473PASS/1warning, thêm launcher tests focused9PASS,Ruff/mypy185PASS.
T109/C1 vẫn mở; T109C offline diagnosis/shared fixes trước live/comparison mới.
Server kiểm thử đã dừng. Không suy ra legal accuracy/Adaptive superiority.
[Receipt](../operations/provider-workflow-web-smoke-20261011.md).

## 11/10/2026 — T109A role-schema smoke hoàn tất, T109/C1 còn mở

Runner/CLI riêng gọi public agents/prompt/schema hiện có, cap10 inference kể cả
correction, fail-fast và sanitized immutable receipt. Không sửa query-time
policy/retrieval/source/scorer hoặc bật Modal/DeepSeek judge. User đã duyệt một
lượt tối đa10calls; thực tế6roles/6callsPASS,10,440s/9644tokens/reasoning0;
costUNKNOWN. Đây không là end-to-end latency, legal accuracy hoặc retrieval score.
Root1467PASS/1warning,focused168PASS,RuffPASS,mypy183PASS,mutation9FAIL/restored.
T109B dev workflows/web-SSE cần live opt-in riêng; C1/T110/T115/T116/T117 chưa
đóng/mở tự động. Dataset/source/frozen protocol không sửa trong lượt này.
[Receipt và giới hạn](../operations/provider-role-smoke-20261011.md).

## 11/10/2026 — T110D common heading / snapshot v3 hoàn tất offline

User duyệt header treatment cho cả4methods; policy canonical heading-only chạy
sau selection, trước grounded clarification/generator/verifier, count36000bytes.
Giữ scorer/native ranks/parts/raw text/vector/cases; callback chỉ bật trong common
comparison, web default không đổi. Raw/final metric context tách riêng.
Root1447PASS/1warning, focused51PASS,RuffPASS,mypy182PASS; mutation4FAIL/restored.
Audit toàn kho native/article/family không còn thiếu support vì header trên
268grounded hiện tại; **không là điểm retrieval/answer hoặc legal accuracy**.
Snapshotv3 giữ50IDs/50families/45grounded; source mới sau pilot-005, v1/v2 giữ byte.
16protected files và57native files không drift. Header policy ACCEPTED; T110/
T115 full review,T109 readiness,T116 calibration và live opt-in vẫn còn.
[Receipt](../operations/common-heading-presentation-20261011.md),
[protocolv3](../evaluation/empiriolabs-development-protocol-v3.md).

## 11/10/2026 — Sửa development candidate pilot-005 theo PDF gốc

Theo yêu cầu người dùng, đã xem scan canonical page21 và sửa đáp án/rubric/
evidence của riêng pilot-005 theo khoản1–2 Điều22/2022. Giữ câu hỏi/family và
CANDIDATE_UNREVIEWED; 299record khác giữ nguyên, không thay corpus/scorer/runtime.
Dataset SHA mới `ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`.
Schema300/300, focused17PASS, root1435PASS/1warning, Ruff/mypy181PASS;
PDF/Tree/Graph/Mapping và snapshotv1/v2 giữ hash.
**Hai snapshot cũ không khớp nguồn mới; loader chặn source drift đúng contract.**
Cần audit/freeze mới trước evaluation; không tự mở live/human-gold gate.
[Đối chiếu và thay đổi](../operations/pilot-005-source-correction-20261011.md).

## 11/10/2026 — T110C technical audit / snapshot v2, review còn mở

Audit native512/article164/family726 units và full-store source availability đã
phát hiện/sửa ancestor-visible bridge bỏ sót paragraph đã nằm trong chunk con.
Không đổi native text/index/scorer/gold hoặc production web. RED2FAIL→28focusedPASS;
mutation3FAIL rồi restore; root1432PASS/1warning,RuffPASS,mypy181sourcePASS.

Freeze `tmp/t110/protocol-v2` PASS,50câu/45grounded đúng samplev1; bốn filev1 và
57native files giữ hash. Status PENDING_REVIEW, không approved/human gold/live.
Body quy định đủ nhưng header/full-node bookkeeping còn làm1/45frozen
(3/268development) thiếu credit; giữ nguyên cases, không nới scorer/credit metadata.
Chưa thể mở quality comparison chính trước source/annotation alignment review;
granularity/search depth khác cũng được khai báo. [Audit/gate](../operations/development-unit-audit-20261011.md),
[protocolv2](../evaluation/empiriolabs-development-protocol-v2.md).
T110/T115/T109/T116 gate còn mở; không gọi EmpirioLabs/judge, deploy Modal,
fine-tune/ACD, đọc credential hoặc sửa checkout ngoài workspace.

## 11/10/2026 — T115B/C hoàn tất implementation offline

Bridge đã nối 512/512 native chunks của B1 Dense/B2 Hybrid/B3 Graph sang canonical
nodes; 500 có đủ text/fragments node đích, 12 part không được credit toàn node
khi đứng riêng. 100 whole-chunk mismatch ở T115A thuộc shared baseline store,
không phải lỗi của riêng Adaptive; mapping/coverage không là legal approval.
Native text/rank/hash giữ nguyên. [Contract/receipt](../operations/baseline-common-workflow-20261011.md).

Runner `baseline-comparison` dùng retriever gốc và shared clarification/generator/
verifier/repair; B3 không fallback BookRAG. Cố định cùng DEEP non-thinking role
max16384/context36000 trong comparison, khai báo top_k100/candidate-breadth
adaptation; production web/defaults không đổi. Provider roles/encoder được mượn
chung, không nạp model thứ hai. RAW retrieval/PRE draft/POST response tách riêng;
blinded judge inputs đã có, judge vẫn NOT_SCORED.

Root1429PASS (1 warning), V-E/V-A289PASS, RuffPASS/mypy181sourcePASS; mutation2FAIL
rồi restore đúng hash; native/synthetic smoke và fake4method parity PASS. Không
đọc credential, gọi API hoặc ghi checkout bên ngoài; Tree/Graph/Mapping không đổi.
T115 tổng thể/T110C còn unit/corpus/budget review và freeze snapshot mới trước
live; chưa có quality score mới hoặc bằng chứng Adaptive vượt baseline. T116
judge calibration/saved-judgment orchestration chưa chạy; không dùng runner Modal
lịch sử để relabel bốn method mới.

## 11/10/2026 — T115A native-baseline boundary hoàn tất offline

Đã audit checkout thật B1 Dense/B2 Dense+BM25+RRF/B3 KG traversal và viết
read-only interface gọi public native retrievers. B1/B2 cùng pinned AITeamVN,
native512 chunk store; Graph không dùng dense query encoder, không đổi thành
BookRAG. Inject encoder, không gọi generator/logger cũ hoặc tải model; không ghi
checkout bên ngoài. [Receipt](../operations/baseline-interface-audit-20261011.md).

29 focusedPASS; native runtime smoke bằng synthetic vector PASS, không là
quality measurement; root1403PASS (1 warning), RuffPASS, mypy177sourcePASS,
mutation6FAIL rồi restore đúng hash. T115 vẫn mở: T115B canonical/visible-fragment bridge và
T115C common-workflow/fake-provider parity. 100/512 chunks chưa whole-text match
Tree không mặc định là lỗi pháp lý; 412 match cũng chưa chứng minh citation/page.
Chưa có comparison mới hoặc bằng chứng Adaptive vượt baseline; T110C vẫn cần
audit/review unit/corpus. Không đổi web, prompts, retrieval/gates hay provider.

## 10/10/2026 — T114 clarification guards hoàn tất offline

Clarification không còn bỏ qua các cách hỏi cá nhân đã tái hiện chỉ vì có từ
khóa học vụ; hint đưa qua LLM phân tích, không tự bắt buộc hỏi. Hai prompt phân
biệt tra cứu/xét riêng điều kiện/kết luận cá nhân; grounded review giữ requested
scope độc lập với cohort. PROGRAM/SUBJECT/PERIOD tự điền không xuất hiện trong
câu hỏi không được đưa vào context; context user vẫn thắng.
[Receipt, contract và ranh giới](../operations/clarification-guards-20261010.md).

33 cases mới; workflow371PASS, root1374PASS (1warning Starlette/httpx), RuffPASS,
mypy175sourcePASS. Mutation31FAIL/9FAIL, restore đúng hash và regression PASS.
Giữ hai nhánh Hybrid/Hierarchy, corpus/index/encoder, schema sáu slot, model/
temperature/budget/scorer; không đọc `.env`/gọi live API/Modal. Chưa đo accuracy/
latency/cost mới. Hint/literal match/provenance không bảo đảm quyết định ngữ
nghĩa của model; typed GPA/tín chỉ còn cần duyệt contract riêng, không gán slot
sai. Tiếp theo T115; T109/T110C/C2 và các thử nghiệm/đánh giá cuối vẫn mở.

## 10/10/2026 — T113 calculation guards hoàn tất offline

Guard không còn bắt phép tính chỉ vì GPA/từ “tính” và hai số. Phân biệt tra cứu/
đối chiếu ngưỡng với yêu cầu tính số mới; GPA/số tín chỉ còn thiếu mới trong đáp
án vẫn cần bước tính. Giữ kiểm exact arithmetic, nguồn số có citation, làm tròn,
kết luận và semantic verifier cho loại tín chỉ/đơn vị/áp dụng nguồn. Sửa parser
tử số thập phân của phân số, không thành ValueError.
[Receipt và ranh giới](../operations/calculation-guards-20261010.md).

38test cases mới; focused89PASS, root1341PASS (1warning Starlette/httpx), RuffPASS,
strict mypy Python3.12 PASS (175sourcefiles). Mutation11FAIL rồi restore nguyên
hash/focusedPASS. Replay9draft T104 gỡ arithmetic block giả, không chấm lại hoặc
đánh dấu đúng pháp lý. Không đọc `.env`/gọi live API/Modal; không đổi model,
retrieval/index/corpus/prompt/scorer. Chưa có accuracy/latency/cost mới hay bằng
chứng vượt baseline. Tiếp theo T114; T109/T110C/T115 còn mở.

## 10/10/2026 — T112 failure diagnostics hoàn tất offline

Đã giữ private context snapshots trước generation/verification/repair, kể cả
failure trước verifier audit; giữ đủ hai repair attempts và đặt repairAttempted
trước call. Public HTTP/SSE trace thêm stage/code/status, schema/input/response
hashes, sanitized field paths và EmpirioLabs finish reason, không lộ draft/raw
error. Evaluation JSONL lưu snapshot và selected context thật khi ERROR; không
loại lỗi khỏi mẫu số hay sửa score lịch sử. [Contract/receipt](../operations/workflow-failure-diagnostics-20261010.md).

19test mới; focused20PASS, full root1303PASS (1warning Starlette/httpx), RuffPASS,
strict mypy Python3.12 PASS (175sourcefiles). Mutation repairAttempted bị test bắt.
Không đọc/sửa `.env`, gọi API trả phí, deploy Modal, đổi corpus/index, prompt
trả lời hoặc gate. Chưa có metric accuracy/latency/cost mới. T109/T110C/T115 vẫn
mở; việc kế tiếp là T113 calculation guards rồi T114 clarification.

## 10/10/2026 — User API OK, T110A/B development protocol freeze

Người dùng xác nhận đã setup EmpirioLabs và chạy bình thường. Đây là
USER_REPORTED_OK; chưa có đủ role-schema/dev/SSE/latency/cost receipt để đóng
T109/C1. `.env` trước đó đã dọn theo yêu cầu riêng, backup ignored local; không
đọc/sửa `.env` hoặc gọi API trong lượt T110.

Đã thêm freezer/CLI offline vào eval_harness và
[protocol đề xuất](../evaluation/empiriolabs-development-protocol-v1.md).
Snapshot `tmp/t110/protocol-v1`:50câu,45grounded,5non-grounded, seed20261008,
unique families, hashes source/sample/protocol/scorer/judge prompt. Đây là
development exposed, không human gold/held-out; profile common-workflow dự kiến,
không tự chứng minh runner/env thực tế trùng. T110C unit audit B1/B3/user review
còn mở. Cặp method/case bị thiếu/trùng/ngoài manifest phải lỗi, không bỏ câu lỗi.

12test mới PASS, full regression1199PASS (1warning Starlette/httpx), Ruff PASS,
mypy173sourcefiles PASS; chi tiết theo
[receipt](../operations/development-protocol-freeze-20261010.md). Chưa metric mới,
không đổi runtime retrieval/generator/verifier hoặc scorer; Modal vẫn disabled,
không fine-tune/ACD. Task tiếp theo T112, T109/T110C/T115 hoàn thiện riêng.

<!-- PLAN-20261010-START -->
## 10/10/2026 — EmpirioLabs query-time adapter/factory đã kiểm offline (T106–T108)

Người dùng xác nhận Qwen3.5-4B qua EmpirioLabs cho query-time, giữ DeepSeek API
chính thức làm judge (temperature 0), không fine-tune và không ACD trong đợt này.
[ADR-0063](../decisions/0063-empiriolabs-small-model-evaluation-scope.md),
[plan](../../tasks/plan.md#ke-hoach-40-ngay),
[todo T106–T126](../../tasks/todo.md#dot-40-ngay).

Adapter `providers/empiriolabs.py` riêng, factory chọn EMPIRIOLABS cho toàn bộ
query-time roles. `.env.example` chọn `qwen3-5-4b`, temperature0/thinkingfalse,
web search false; DeepSeek judge/data-building giữ nguyên. HTTP/JSON/schema wire,
usage, key/role isolation và fail-before-network được kiểm mock. Giữ nguyên hai
retriever, encoder/index và gates; không fine-tune/ACD. [Cấu hình/demo](../operations/empiriolabs-query-time.md).

Không đọc/sửa `.env`, chưa gọi API trả phí, chưa smoke EmpirioLabs live, chưa có
metric chất lượng mới. T109/C1 còn mở; catalog/basic JSON smoke không thay
role-schema/workflow/web acceptance. Modal tiếp tục giữ pause/default-off theo T105;
không coi receipt 08/10 là một lần kiểm tra tài khoản live mới vào 10/10.
T39–T43 và T53 hoãn theo user; các gate adapter/Base–SFT cũ không là yêu cầu
bàn giao đợt này. T106–T108 hoàn tất ở phạm vi implementation/offline acceptance;
T109 chờ key/live, T110 protocol tiếp theo. Runner baseline/comparison lịch sử
còn QWEN_REMOTE; T115 sẽ chuyển cấu hình/manifest trước chạy so sánh mới. Kết quả T104
vẫn chỉ là development và chưa chứng minh Adaptive vượt baseline.

Verification: provider tests (126) PASS; regression rag_engine/eval_harness/query_api
1187 PASS, Ruff PASS, mypy 172 source files PASS. Mutation finish guard bị 9test
bắt, đã restore và 53test focused PASS lại. Chi tiết kiểm tra và giới hạn live
trong runbook. Khởi động test ban đầu lỗi vì parent basetemp chưa có; tạo thư mục
test trong tmp rồi chạy lại, không thay assertion/gate hoặc skip test để che lỗi.
UV cache tạm đặt trong workspace vì sandbox từ chối cache toàn hệ thống. Không
commit artifact/cache. T104 và dữ liệu canonical không thay đổi.
<!-- PLAN-20261010-END -->

## 08/10/2026 — Modal tạm dừng theo yêu cầu người dùng (T105)

Dừng vì chi phí; Qwen và reranker đều stopped/tasks0, container inventory[].
Giữ source/Secrets/Volumes, không tự chọn provider thay thế. Query-time Qwen
remote hiện không khả dụng. Deploy và billable launchers mặc định bị khóa;
chỉ bật lại có chủ ý bằng EDU_LAW_MODAL_ENABLED=1 sau yêu cầu mới của user.
[Receipt / cách dùng lại](../operations/modal-pause-20261008.md).


## 08/10/2026 — T104 MEASUREMENT_COMPLETE_WITH_WORKFLOW_ERRORS

50random đủtypes từgold300, seed20261008, quotas13/10/22/2/3,50unique families.
150raw/150scored,97judgeinputs/73calls/0judgefails,15workflowERROR giữ nguyên.
Strict cả ba30/45(66,67%); behaviorBook/Adaptive40/50,Hybrid38/50;
Adaptive20HYBRID/30HIERARCHICAL,0escalation. Agentreview70records/25cases,
judge false positive068: không human accuracy hoặc proof vượtbaseline.
1134tests/Ruff/mypy171/PSparse/mutation/195+25hash/ZIP/summary auditPASS.
Qwen+reranker0/0 cleanup18:45 và final18:55VN08/10; no runtime/gold/index/default
changes. Sửa arithmetic/clarification/telemetry/judge calibration mới là đề xuất.
[Plan](../../tasks/full-answer-stratified50-plan.md),
[Report](../operations/full-answer-stratified50-20261008.md).

## 08/10/2026 — T103 COMPLETE / NEGATIVE_VERIFIER_CALIBRATION

Independent verifier+source-bound controlled eval đã implement; chưa nối online.
48calls/48READY/0provider-schemaerrors; falseSUPPORTED6/24 (25%), truecomplete
supported22/24 (91,67%).GateFAIL; selector/gap/answer/fresh100x3
SKIPPED_BY_VERIFIER_GATE, không tune hoặc hạ threshold.1129tests/Ruff/mypy170/
PSparse/mutation/184hash-audit PASS.40.674tokens; hai GPU inventories0 lúc13:08
VN08/10. Source-checked bởi agent, không human gold/held-out/legal accuracy.
Defaults/corpus/index/scorer/router/QLoRA/ACD giữ, không có Recall@5 mới.
[Report](../operations/verified-coverage-20261008.md).
[Plan](../../tasks/verified-coverage-plan.md).

## 08/10/2026 — T102 COMPLETE / POSITIVE_POINT_ESTIMATE_NOT_PROMOTED

Span-reference contract và ADR-0061 compact structured decoder đã implement/deploy,
exact live format regression PASS. Saved522/fresh300/audits/1105tests/Ruff/mypy167
PASS; fresh87grounded mỗi method/13N/A/no runtime errors. Recall@5 Book90,80%,
Adaptive91,19%,Hybrid95,40%; same-trace support gain+1,53pp cảBook/Adaptive,
CI[-0,963;+4,789]pp.14/60applied unions thiếu gold,22invalidsupport contexts
giữFUSED. Không promote; defaultSPAN_SUPPORT/REQUIREMENT_SUPPORT DISABLED.
Serving fix giữ; không đổi Adaptive/corpus/scorer/units/ACD/QLoRA. Fresh Windows
checkpoint resume giữ33completed rows/allattempt1.550freshcalls/174savedcalls;
hai GPU inventories0 lúc01:53VN08/10. Không held-out hoặc answer evaluation.
[Report](../operations/span-support-20261007.md).
[Plan](../../tasks/span-support-plan.md).

## 07/10/2026 — T101 COMPLETE / NEGATIVE_FRESH_OPERATIONAL

[Plan](../../tasks/requirement-support-plan.md),
[report](../operations/requirement-support-20261007.md). Requirements planner/
supportAND groups đã có API/runtime opt-in với role riêng; router/Hybrid/FUSED
default giữ nguyên.1.074tests/Ruff/mypy166 PASS, mutationguard caught. Saved-v1
abort wire duplication trướcqualityscores, giữ receipts và cleanupGPU=0.
Saved-v2 complete:Adaptive+0,38pp/Book+0,96pp@5, CI chạm0;522canonical records/
261intact sets PASS,6/19APPLIED proof unions incompletegold. Saved GPU cleanup=0.
Fresh100×3 actualrouter/newplanner complete:32grounded runtime errors (Book17/
Adaptive15), conditional@5 90,71%(n70)/90,97%(n72), Hybrid95,40%(n87).
Không so subset scores như gain đủ87câu; gateFAIL, defaultDISABLED.
300canonical/intact sets,190manifest+3sidecar hashes PASS. Qwen+reranker GPU0
verified17:42VN07/10. Gap retrieval/answerSKIPPED_BY_GATE; contract fix tiếp theo
chưa thực hiện, không tune prompt sau scores để tìm thắng.

## 07/10/2026 — T100 COMPLETE / NEGATIVE_SAVED

[Plan](../../tasks/facet-evidence-selection-plan.md),
[report](../operations/facet-evidence-selection-20261007.md). Đã thêm opt-in
facet-aware atomic family packing, shared production/replay API và runtime
validation; FUSED vẫn default, T98/T99 disabled. 159 Book-routed baseline
rebuilds exact;522 paired records trên87 grounded cases201–300, giữ routesT97
72Book/15Hybrid. @5 Book89,27→86,40%, Adaptive89,85→86,97%; Hybrid95,40% frozen.
Full100%/100%/98,85% giữ nguyên; tất cả evidence sets/bytes giữ nguyên,66 orders
đổi. Rank-coverage proxy chưa xác nhận support thật, ba case mỗi Book/Adaptive
mất @5; không tuning theo gold. GateFAIL, fresh/answer/gap SKIPPED_BY_GATE.
1.050 tests/Ruff/mypy163/PS parse PASS;187 frozen hashes/522 canonical checks
PASS. Zero model calls; cả hai GPU apps inventories=[] sau audit. Corpus/gold/
index/scorer/QLoRA/ACD giữ nguyên; development, chưa held-out/answer accuracy.

## 07/10/2026 — T99 COMPLETE / NEGATIVE_SAVED

[Plan](../../tasks/vietnamese-reranker-improvement-plan.md),
[report](../operations/vietnamese-reranker-20261007.md). Giữ Adaptive router,
T98 và classifier DEFAULT DISABLED. Offline diagnostic chứng minh context
Book/Adaptive của cả 87 grounded cases chứa subset ≤5 units phủ đủ gold.
Model tiếng Việt đã deploy riêng L4 và synthetic smoke PASS: repeated logits
diff=0, chấm đầy đủ 15.412 passage tokens/9 windows, peak≈3,21 GiB. Saved A đủ522
records/174requests/zero failures: Book @5 89,27→72,22%, Adaptive89,85→76,25%,
Hybrid95,40→94,25%; full giữ100%/100%/98,85%. Model đưa root/heading ngắn lên top5,
đẩy khoản mang điều kiện xuống; không thay routes/context. Fresh B/answer/budget
SKIPPED_BY_GATE; chưa cải thiện hoặc promote. 1.036 tests/lint/mypy162/parse PASS,
164frozen hashes/522canonical+permutation checks PASS. Smoke/A cleanup cả hai
GPU apps về zero. Corpus/gold/index/scorer giữ nguyên; không thêm regex/case IDs
hoặc gold answers vào runtime. Gold300 vẫn development, chưa held-out/human accuracy.

## 07/10/2026 — T98 COMPLETE / NEGATIVE_FRESH_CONFIRMATION

Đã thêm BookRAG opt-in RELEVANCE/FACET_COVERAGE, giữ atomic units/text/provenance
và router; mặc định DISABLED. Saved T97 rerank API/CLI/checkpoint/canonical checks
và cleanup wrapper đã có. 992 offline tests/lint/mypy PASS. Saved ablation A:
Book @5 89,27→90,80%, Adaptive 89,85→90,80%, full=100% giữ nguyên; chưa vượt
Hybrid @5=95,40%. 87 calls, 968.072 tokens; 11 fallback vẫn được chấm. GPU A=0.
Theo gate trước score, B đã chạy mới 100 câu qua router thật, FACET_COVERAGE:
300 records/0 ERROR, 87×3 scored + 13×3 N/A. @5 Book 86,21%, Adaptive 87,36%,
Hybrid 95,40%; full=100%/100%/98,85%. B không tái hiện tăng của A. Khôi phục
thứ tự trước rerank trên context B xác nhận giảm từ rerank, không từ đổi routes/
units: grounded routes vẫn 72 Book/15 Hybrid, 159 inputs trùng messages A.
174 frozen hashes + 24 protected hashes/canonical score/permutation PASS.
534 calls/2.676.017 tokens; GPU after=[], wrapper exit=0. Runtime tiếp tục
DEFAULT DISABLED; không promote, không chỉnh policy theo case giảm. Đây là
development diagnostics, không held-out hoặc answer accuracy. 992 tests PASS.
[Protocol/report](../operations/evidence-reranking-20261006.md).

## 06/10/2026 — T97 COMPLETE / RETRIEVAL_GOLD300_POSITIONS_201_300

Đo mới đúng 100 câu 201–300 trên Hybrid/Book/Adaptive production router:
87 grounded × 3 có score và 13 non-grounded × 3 raw states (Recall N/A).
Full-context recall Book/Adaptive 100%, Hybrid 98,85%; Recall@5 Hybrid
95,40%, Adaptive 89,85%, Book 89,27%. Adaptive 72 Book/15 Hybrid routes.
Hybrid thiếu pilot-294 ở selection dù candidate pool có Điều 42/2022.

Một timeout router pilot-300 retry một lần thành công; 301 attempts,
300 latest records, không lỗi còn lại. 261 canonical context/score rebuilds
và frozen source/runtime/operational hashes PASS. Modal đã graceful-stop,
final inventory after=[]; không đổi runtime/model/gold, không full-answer/judge.
13 non-grounded đều READY ở retrieval boundary, cần full-answer để đánh giá
clarification/abstention, không suy answer accuracy từ grounded Recall.
[Report/verification](../operations/gold300-last100-retrieval-20261006.md).

## 06/10/2026 — T96 COMPLETE_WITH_MANUAL_HANDOFF / WORKSPACE_CLEANED

Đã xóa 521 mục cache/test tmp/render/helpers/clone/env thử nghiệm hết dùng,
khoảng 2,27 GiB logical bytes. Hồ sơ QC/release assets giữ tại archive;
verifier bộ 300 chuyển về scripts/maintenance. Test fixture lỗi xóa và audit
tmp mới đã chuyển `_delete-manually-20261006/`; 4 thư mục Access denied cả delete/move
vẫn ở gốc, có danh sách trong README folder này. Không cưỡng ép đổi ACL.

238 tests offline PASS; bộ300 nguyên hash/schema/source reconstruction,
43 result hashes lịch sử nguyên vẹn, không xóa tracked file tồn tại hoặc sửa
runtime/corpus. Không gọi Modal/LLM/network. [Receipt/verification](../operations/workspace-cleanup-20261006.md).

## 06/10/2026 — T95 COMPLETE / MERGED_CANDIDATES_300

File active `gold-300-candidates-v1.json`: pilot v2 1–200, v8 201–250,
scenario v9 251–300. Đủ ID pilot-001…pilot-300; ID 100 record của v8/v9
đổi cho khớp vị trí, nội dung ngoài caseId giữ nguyên. Ba file riêng đã xóa
theo user yêu cầu. Mapping/serialization/source hashes cho phép tái dựng
đúng byte cả ba nguồn sau xóa; lock v8 lưu nguyên byte trong archive T94.

300 schema/public loader và 3/3 source reconstruction PASS; 268 grounded,
11 clarification/21 insufficient, 540 evidence entries/536 grounded groups.
153 tests/lint/PowerShell PASS. CLI đo mới/launcher dùng bộ 300; rescore lịch
sử giữ nguồn cũ. Không chạy model/Modal/benchmark hoặc mở rộng approval.
[Dataset/mapping/báo cáo](../operations/gold-300-merge-20261006.md).

## 06/10/2026 — T94 COMPLETE / BENCHMARK_DIRECTORY_CLEANED

`data/benchmarks/` còn 11 file: ba candidate v2/v8/v9, schema/standards,
framework, lock v8, development data/hai manifests và README. Ba dataset
giữ hash, schema/loader PASS 300 câu; không tự chuyển human approval.
24 history files chuyển nguyên byte sang `output/archives/benchmark-history-20261006/`,
kế hoạch lịch trình về tasks; xóa đúng `benchmark_results_50.json` hết dùng.

CLI đo mới/launcher dùng v2/v9; rescore và fixtures lịch sử đọc pilot gốc
trong archive. 175 tests, ruff/PowerShell/hash/link checks PASS; không đổi
retrieval/router/scorer hoặc gọi Modal/model/network. Frozen JSON giữ path
lịch sử và tra mapping receipt; các script audit trước T94 cần snapshot tương
ứng để tái lập. [Danh mục](../../data/benchmarks/README.md),
[báo cáo/receipt](../operations/benchmark-cleanup-20261006.md).

## 06/10/2026 — T93 CORRECTION_COMPLETE / PILOT200_V2_HUMAN_REVIEW_PENDING

Đã tạo pilot200 candidate v2 riêng, sửa đúng 23 ID REPAIR từ T92, 177 record
còn lại bằng nguyên bản. Giữ 200 ID/thứ tự/familyId/dữ kiện/cohort/caseType,
181 grounded/19 non-grounded. 200 schema và change reconstruction PASS;
380/380 evidence khớp node và quote liên tục đúng trang Markdown, 367 nhóm
grounded claim. Câu 196 hỏi con số % ghi trực tiếp và giữ quyền trả lại học
phí; bỏ chuẩn cấm tuyệt đối diễn giải 100%. Locator đoạn cuối khoản và quote
fragment có audit riêng, chỉ thêm parent cần thiết.

432 protected inputs, bản pilot gốc/v8/v9/v6, corpus/index và kết quả cũ giữ
hash. Không sửa runtime/scorer, gọi Modal/model/judge hoặc có benchmark mới.
V2 là development/regression; chưa user chốt hoặc human-reviewed gold.
[Bản sửa, thay đổi 23 ID và verification](../operations/gold-pilot-200-v2-corrections-20261006.md).

## 06/10/2026 — T92 AUDIT_COMPLETE / PILOT200_NOT_READY_FOR_GOLD_AS_IS

Đã đối chiếu đủ 200 pilot candidates với ba Markdown, kiểm trực quan 15
trang PDF canonical. 177 bản ghi PASS/23 REPAIR theo source audit assistant;
riêng reference 195 PASS/5 cần làm rõ. 12 support và 9 metadata cần sửa có
giao nhau; không cộng các chiều như số câu độc lập. Có 23 khuyến nghị riêng.
200 schema/records/report rows PASS; 364 evidence entries/317 nodes/364
groups hợp lệ kỹ thuật, sáu quote parent ghép không liên tục cần minh bạch.

Input, ba nguồn và 416 protected runtime/config/v8/v9/results giữ hash.
Không sửa dataset/runtime/scorer/corpus, chạy benchmark hay gọi Modal.
Pilot200 đã dùng trong development nên chưa là independent heldout; chưa
user chốt hoặc human-reviewed gold. [Review, hướng sửa và bảng 200 ID](../operations/gold-pilot-200-source-review-20261006.md).

## 06/10/2026 — T91 CORRECTION_COMPLETE / SCENARIO_V9_HUMAN_REVIEW_PENDING

Đã sửa bộ scenario v6 thành `gold-scenario-50-candidates-v9.json` riêng,
giữ 50 ID/thứ tự/cohort và 50 SCENARIO_CALCULATION. Cả 50 chỉnh metadata năm
quy chế/căn cứ theo khóa; 9 question/context, 12 answer, 22 claim/support,
14 evidence được sửa theo nguồn T90. 75 evidence entries/68 node/118 claim
groups và 50/50 schema/source/change checks PASS. Không bắt mọi ancestor;
locator đoạn cuối 36.3 và hai fragment nguyên văn có audit riêng.

V6 và v8 user-approved giữ nguyên; 171 frozen runtime inputs và 43 output
T85/T86/T87 giữ hash. Không chạy Modal, sửa runtime/scorer/corpus hoặc đo
benchmark mới. Scenario v9 chưa user chốt; approval v8 không tự chuyển sang.
Đã gộp các họ gần trùng đã xác nhận, nhưng bộ này vẫn development/regression,
không phải independent heldout. [Báo cáo và thay đổi 50 ID](../operations/gold-scenario-v9-corrections-20261006.md).

## 06/10/2026 — T90 COMPLETE / V8_APPROVED / V6_NOT_READY_FOR_GOLD_AS_IS

User đã chốt v8: manifest/lock ghi approval thực với SHA-256 nội dung không
đổi; giữ schema candidate và approval bên ngoài. Đã xóa đúng active
`data/benchmarks/gold-50-candidates-v7.json`, receipt/changelog và kết quả
lịch sử giữ nguyên. Không có benchmark v8 mới.

Review đủ 50 scenario v6 bằng 40 trang Markdown và 7 trang PDF xác nhận.
43 reference answers PASS/7 PARTIAL, C1 kèm claims/căn cứ 29 PASS/21 REPAIR;
cả 50 cần sửa requestedRegulationYears suy từ cohort. V6 schema 50/50 PASS,
61 evidence entries/58 node/118 groups hợp lệ kỹ thuật; scope/parent và tiền
đề vẫn cần sửa theo từng ID. V6 giữ nguyên và chưa user chốt. Có near-paraphrase
với pilot200/v8; T85/T86 vẫn development, không tự thành holdout độc lập.
Input/Markdown/PDF hashes không đổi; 171 runtime inputs khớp T87, 43 output
fingerprints giữ nguyên; không gọi Modal/API hoặc sửa runtime/scorer.
[Báo cáo, 50 review records và hướng sửa](../operations/gold-v6-source-review-20261006.md).

## 06/10/2026 — T89 CORRECTION_COMPLETE / HUMAN_REVIEW_PENDING

Đã tạo candidate v8 riêng cho 50 câu v7 sau review PDF T88. Sửa answer/claim/
support/metadata, question và context ở 31 câu; giữ ID/thứ tự/cohort, không đổi
runtime/scorer/corpus. Phân bố: 17 DIRECT/20 SCENARIO/2 CLARIFICATION/11
INSUFFICIENT_EVIDENCE. Chỉ 37 câu thuộc nhóm retrieval có căn cứ; 13 câu còn
lại đo hành vi hỏi thêm/giới hạn bằng chứng riêng.
50/50 schema và source/claim/change checks PASS, 85 evidence entries/79 node/
51 claim groups; 171 frozen runtime/config/index inputs vẫn khớp T87.
V7/PDF/output T87 giữ nguyên; không gọi Modal, chưa có điểm v8.
Tất cả vẫn CANDIDATE_UNREVIEWED, human review/benchmark lock pending.
[Bản sửa, manifest và thay đổi 50 câu](../operations/gold-v8-corrections-20261006.md).

## 06/10/2026 — T88 AUDIT_COMPLETE / NOT_READY_FOR_GOLD

Đối chiếu đủ 50 candidate v7 với ba PDF canonical, đọc ảnh trang scan liên
quan; không gọi Modal và không sửa runtime/candidate/corpus/scorer. Review
assistant riêng referenceAnswer: 9 PASS, 18 WRONG, 14 PARTIAL, 9 UNSUPPORTED;
C1 gồm requiredClaims/support: 4 PASS/46 cần sửa; cả 50 cần sửa metadata.
67 legalLocation sai schema, 67 canonicalPdfPage=1 sai vị trí, cohort khác
requestedRegulationYears. Input/source hashes sau review giữ nguyên.
T87 giữ nguyên số theo nhãn cũ, không coi chúng chứng minh chất lượng căn cứ
pháp lý; cần version sửa và chấm lại đồng đều ba RAG. **Human review pending**,
chưa tạo gold đã duyệt hoặc bản v8.
[Báo cáo từng ID và trang nguồn](../operations/gold-v7-source-review-20261006.md),
[plan/verification](../../tasks/gold-v7-source-review-plan.md).

## 05/10/2026 — T87 COMPLETE_WITH_DATASET_LIMITATIONS

Theo yêu cầu mới, chỉ chạy 50 × BookRAG/Adaptive qua router thật/Hybrid trên
`D:\KLTN\gen_question\data\gold-50-candidates-v7.json`, copy byte-identical
dưới `tmp/t87/input/`. Runtime sau T86 giữ nguyên, scorer 2.2/budget 36.000 bytes.
Input 20 DIRECT/30 SCENARIO, CANDIDATE_UNREVIEWED; nodes resolve được nhưng
67 legalLocation schema errors/67 page mismatches/một quote mismatch được lưu
riêng, không sửa gold. Đủ 150/150 READY, 0 errors/retries; final recall
Book/Adaptive/Hybrid **84%/82%/74%**, R@5 **54%/58%/69%**, đủ nhóm căn cứ
40/39/35 câu trong 50. Adaptive 42 Book/8 Hybrid, 0 fallback/escalation;
khác Book final recall chỉ pilot-278 (Hybrid route miss). 17 grounding calls
không chặn cuối; tổng Qwen tokens Adaptive 336.367, Book 21.685, Hybrid 0.
Audit 150 scores/context + 172 hashes/snapshots PASS; full candidate schema
vẫn FAIL, chưa semantic/human review. Không generation/judge hoặc tuning v7;
144 runtime/config/index hashes so T86 giữ nguyên. Modal đã dừng/list `[]`.
[Protocol T87](../../tasks/scenario50-v7-retrieval-plan.md),
[báo cáo](../operations/scenario50-v7-retrieval-20261005.md).

## 05/10/2026 — T86 COMPLETE_WITH_LIMITATIONS

ADR-0054: pending clarification được xác nhận trên selected evidence sau retrieval;
slot/quote/schema fail closed, không evidence thì abstain. BookRAG selector xét
toàn merged bounded union; loại bypass limited-condition tuyệt đối khi câu có
personal eligibility. Router-only diagnostic và full-answer forced grounded
branches giữ domain/clarification/verifier. 14 RED→GREEN reproductions, 920 frozen-suite
tests PASS; Ruff PASS, mypy 147 source files PASS. Preflight
đúng pilot181/scenario50, source snapshots/hash và judge config hợp lệ. Hoàn tất
924 retrieval + 150 answers; candidate development, không claim legal accuracy.
[Plan T86](../../tasks/evidence-grounded-clarification-evaluation-plan.md).

Retrieval đã đủ 924 unique records, 925 attempts; Book HTTP429 retry thành công.
Audit 924 contexts/scores và 171 hashes mỗi manifest PASS. Pilot Book/Adaptive/
Hybrid final recall 98,68785%/97,72099%/94,77440%; scenario 100%/100%/98%.
Router-only bằng Adaptive từng câu; union vẫn có regression pilot-150 do thiếu
điều cha trong budget. Full-answer 116 ANSWER/34 ABSTENTION, không workflow/
service/judge errors. Cả 34 abstain có full retrieval coverage nhưng fail sau
repair; 21 CALCULATION_MISSING, 13 UNSUPPORTED_CLAIM. Heuristic arithmetic cũ
đánh đồng GPA/nhiều số với nhu cầu tính; chưa sửa trong frozen run.

ADR-0055/T86E: raw judge có 5 duplicate-input groups bất nhất. Sau audit frozen
source/context/citations và tắt GPU mới promote bốn evaluator modules, chấm
100 unique saved inputs/150 records bằng cùng rubric/model/context policy.
78 judge API attempts, không workflow/Qwen calls; audit same-input scores,
lineage và unchanged original fields PASS. Strict-v3 Book/Adaptive/Hybrid
**66%/66%/64%**; Adaptive hòa Book, chỉ hơn Hybrid một câu ròng. Raw-v2 giữ riêng;
không kết luận thắng có ý nghĩa thống kê/held-out hoặc thắng Graph baseline.
Root **968 tests PASS**, Ruff PASS, mypy 148 files PASS; cleanup Modal xác nhận
inventory `[]`. Tiếp theo ưu tiên arithmetic/repair, bảo vệ parent evidence và
giảm chi phí grounding, đo trên artifact mới; ACD/QLoRA không đổi.
[Kết quả và artifacts T86](../operations/evidence-grounded-evaluation-20261005.md).

## 05/10/2026 — T85 scenario-50 v6 COMPLETE_WITH_LIMITATIONS

Giữ runtime T84, không tuning theo dataset mới. Đủ 50 câu/variant, 150 records,
0 errors/retries; scorer 2.2, budget 36.000 text bytes. Final recall:
BookRAG-only 98,67% (49/50 đủ), Hybrid-only 98,00% (49/50), Adaptive router thật
**64,67% (32/50)**. Adaptive có 17 CLARIFICATION đều hỏi PROGRAM, 26 Book routes
và 7 Hybrid; 0 fallback/escalation. pilot-244 thiếu khoản 3 Điều 42/2022 do
family rank 37 ngoài cutoff 24 dù còn budget; Hybrid không chọn ARTICLE 42.
39 focused tests PASS; audit 150 scores/context và 169 hashes/164 snapshot files
khớp. 131 LLM calls/90.220 tokens, max prompt 1.140; không generation/verifier.
Đã dừng container đúng app, CLI list `[]`. Candidate chưa reviewed, không claim
answer/legal accuracy hoặc Adaptive thắng baseline. Chưa sửa intent gate trong
run này. [Kết quả và findings](../operations/scenario-50-retrieval-20261005.md),
[protocol T85](../../tasks/scenario-50-retrieval-evaluation-plan.md).

## 04/10/2026 — T84 COMPLETE_WITH_LIMITATIONS; retrieval và answer smoke đã kiểm

Theo ADR-0053, đã sửa clarification theo intent, role schema/fallback trace,
BookRAG lexical candidates + atomic full family + canonical grouped evidence,
budget text chung 36.000 bytes. Giữ router Hybrid/BookRAG, corpus/index/Qwen và
verifier; không động ACD/QLoRA. Internal generation document coverage vừa áp
dụng sau benchmark; **884 tests PASS**, Ruff PASS/mypy 145 files PASS.
4/4 answer smoke cuối ANSWER/verifier PASS, một generation call mỗi câu.
Scorer 2.2 kiểm visible fragments, không credit ARTICLE chỉ có tiêu đề; chấm
lại artifact trước (bỏ empty source lines): BookRAG 0,936234; Adaptive 0,927486; Hybrid 0,947744
finalContextRecall. Bảng 2.1 bên dưới là lịch sử, không so trực tiếp với 2.2.
Ba variant đủ 181 câu: Book 98,73%, Adaptive qua router 97,91%, Hybrid 94,77%.
Adaptive Recall@5/MRR@5 0,912063/0,857182; 175/181 câu đủ nhóm, 12 thắng/0 thua
Hybrid về final coverage; 114 Hybrid/67 Book routes, 0 clarification cuối,
0 errors/retries/fallback. Audit 543 scores/context/stages + 168 hashes khớp,
181 Hybrid contexts khớp baseline. Chưa kết luận legal accuracy/held-out hoặc
thắng Graph baseline. Đã dừng graceful GPU và kiểm container list `[]`.
So sánh cảnh báo 2014/2022 trước thiếu citation đã ANSWER/PASS đủ hai nguồn;
giữ artifact failed wire/diagnostic, sửa order/bounds/feedback, strict uniqueness
local. B+ 30.879 total/max prompt 17.041; prompt lớn nhất bốn câu 22.526 tokens.
Adaptive còn 6 retrieval misses, 4 trong đó router chọn Hybrid khi Book đủ hơn.
Facet sufficiency gate/held-out/full answer và Graph matched evaluation còn mở.
[Báo cáo](../operations/evidence-first-adaptive-improvement-20261004.md),
[Plan/verification](../../tasks/evidence-first-adaptive-improvement-plan.md).

## 04/10/2026 — Audit chênh lệch Hybrid/BookRAG/Adaptive

Đã chẩn đoán offline trên artifact T82/T83, không gọi model hoặc khởi động GPU.
Phát hiện wrapper coverage T83 khác T82 và có substring false negatives với
source fragments. Đối chiếu cùng coverage T82: Hybrid-only 0,947744;
BookRAG-only 0,950967; Adaptive **0,936694**. Snapshot Adaptive 0,928407 phía
dưới giữ để tái lập; không dùng so trực tiếp T82. Recall@5/MRR@5 không đổi.
112 Hybrid contexts khớp cả ordered IDs/text. 64 lựa chọn BookRAG có lợi ròng
coverage +1,6575 điểm phần trăm; 5 clarification mất 2,7624 điểm. BookRAG top-5
có độ hạt/thứ tự khác Hybrid; 25/28 unmet groups có trong candidate union.
Budget Hybrid tính text, BookRAG tính cả JSON/metadata. Runtime/scorer chưa sửa;
các hướng khắc phục là đề xuất. [Bằng chứng và verification](../operations/retrieval-hybrid-gap-diagnosis-20261004.md).

## 04/10/2026 — T83 paired retrieval COMPLETE

Đã thêm `AdaptiveWorkflow.retrieve` dùng chung đường production, dừng trước
generation/verifier. Runner public `edu-law-eval retrieval-comparison` đo hai
biến thể trên đúng 181 grounded candidate cases: BookRAG-only với planner Qwen,
và Adaptive qua clarification/router thật. 19 behavior cases không chạy theo
yêu cầu mới. 181/181 mỗi biến thể, 0 service errors/0 retries.
BookRAG Recall@5/MRR@5/finalContextRecall 0,585313/0,307274/0,950967;
Adaptive 0,749908/0,659392/0,928407 theo wrapper substring snapshot T83 (xem
đính chính coverage phía trên). Adaptive có 112 Hybrid, 64 BookRAG,
5 clarification vẫn tính 0, 0 escalation. Macro trên đủ 181, không trung bình
đều hai nhánh. Precision INCOMPLETE, candidates chưa human-reviewed.
19 focused + 800 broader tests PASS, Ruff PASS, mypy 141 files PASS.
Offline audit 362 scores và hashes khớp, context ≤36.000 bytes, không generation
calls. Đã dừng GPU container graceful và kiểm Modal container list `[]`.
Không sửa ranking/policy/index/model/corpus/QLoRA để tăng điểm trong run.
[Báo cáo và artifacts](../operations/retrieval-comparison-20261004.md),
[protocol/lệnh](../../tasks/router-aware-retrieval-evaluation-plan.md).

## 04/10/2026 — Làm rõ đánh giá retrieval: phải qua router

Người dùng xác nhận điểm retrieval chính phải thuộc Adaptive: từng câu đi qua
clarification/router rồi chấm selected context của Hybrid hoặc BookRAG thực sự
chạy, kể cả escalation theo runtime. Bảng paired T82 chỉ ép Hybrid; không phải
BookRAG-only hoặc điểm toàn hệ thống. Đã đổi heading/nhãn bảng và khóa
[protocol T83](../../tasks/router-aware-retrieval-evaluation-plan.md).
Chưa có run Adaptive/router 200 câu mới. Harness development hiện gọi
`workflow.run` có router, nhưng mặc định 40 câu và còn generation/judge; không
được dùng bảng offline Hybrid thay kết quả ấy. Lượt này chỉ audit/tài liệu,
không gọi GPU hoặc đổi production policy.

## 04/10/2026 — T82 sửa query/schema/citation và giảm context đổi điểm

Host schema đã deploy cùng App/URL L4 FP8, không đổi precision/context/model.
Client/workflow thêm per-call guided schema, cardinality, reference-pair guard,
correction lỗi schema tại verifier; grade lookup không ép chọn quy chế. Hybrid
FAST literal conversion giữ toàn điều chứa ký hiệu ở đủ bản, fallback rộng khi
có điều kiện/đa vế. Giữ Adaptive Hybrid/BookRAG, index và corpus; ACD/QLoRA deferred.

Live final hai câu context rỗng đều ANSWER/first-final verifier PASS, không repair:
học cải thiện 35 selected/108 candidates, 5 calls, 24.086 total tokens;
B+ 6/86, 4 calls, 30.585 tokens, max prompt 16.865 (trước 11/86, 5 calls,
54.588). Giảm tổng 43,97%; output B+ bản cuối trả thang 10, không tự thêm thang 4,
nên không quy toàn bộ giảm token cho retrieval. C+ thang 4 ngoài pilot đạt,
citation ba bảng quy đổi đã đối chiếu excerpt thật.

Thử nghiệm span serialization đã rút lại: C+ dẫn sai khoản và verifier LLM
false PASS. Generator/verifier đều giữ excerpt nguyên văn, thêm deterministic
anchor gate cho literal conversion. Không dùng PASS của LLM làm legal correctness.
UI tách tổng usage khỏi max prompt/total và usage từng call; context vẫn riêng.

**875 pytest PASS (98,28s)**; Ruff PASS, mypy 118 source files PASS; web 7 unit/
13 browser E2E, lint/typecheck/build PASS. Paired forced-Hybrid trên 181 grounded
candidate cases: Recall@5 0,865562, MRR@5 0,815470, finalContextRecall 0,947744,
không đổi trước/sau; 19 behavior cases không score Recall. Hash benchmark giữ
nguyên. Đây không phải full Adaptive/answer accuracy hay thắng baseline.

T82 COMPLETED_WITH_LIMITATIONS; Hierarchy packing (35 evidence) và full matched
baseline/human-reviewed evaluation còn mở. T81 không được đóng rộng chỉ bằng
smoke này; cancellation/deadline/quality tổng quát giữ gate riêng. Kiểm cuối
Modal container list `[]`, port API/web/helper không còn lắng nghe. Giữ min=0,
idle=60s; không giữ GPU chạy nền. Cần restart backend/web để nạp code local mới.
[Báo cáo/cách chạy](../operations/query-evidence-efficiency-20261004.md),
[plan](../../tasks/query-evidence-efficiency-plan.md), [ADR](../decisions/0052-query-schema-and-literal-context.md).

## 03/10/2026 — Modal L4 FP8/native capacity đạt; workflow quality còn mở

Billing đã cấu hình. App `edu-law-qwen35-4b` deploy thành công, endpoint
`https://buihaidang112299--edu-law-qwen35-4b-serve.modal.run`, READY và provider
smoke PASS. L4 thực tế 23034 MiB; kernel Cutlass FP8, model load 4,77 GiB,
BF16 KV cache 14,48 GiB/470810 tokens. GPU VRAM sampled/report và các gate còn mở
ở [báo cáo](../operations/modal-qwen-verification.md). Không OOM trong các phép đo.

Endpoint 8K–128K PASS; full-native prompt 262016 + reserve 128 timeout ở host
120s rồi 140s. Engine-only đã trả JSON trong 127,008s, nhưng gateway còn preflight
tokenization. Deadline cuối 300s; client thêm 303 Modal result lookup cùng HTTPS
origin/path, tối đa bốn GET, không reset budget/gửi lại prompt/forward bearer.
Regression RED→GREEN: 52 serving/continuation PASS, Ruff/strict mypy 157 files PASS;
full final sau deadline 300s **852 PASS (99,24s)**.
Live router dispatch cả Hybrid/Hierarchy/General đạt; General refusal đúng scope.
Quality chưa đạt: Hybrid abstain do `CLAIM_COUNT_MISMATCH` qua hai repair,
Hierarchy `PROVIDER_OUTPUT_ERROR` khi parse generation. Không trả draft chưa kiểm,
không hạ guard. Public full-native **PASS qua actual client**: prompt 262016 +
reserve 128, JSON/stop/output 6; **381,437s gồm cold start**, một POST + một GET
303 result lookup, không resubmit prompt. Modal log execution 132,0s ở lượt này.
Live disconnect/recovery PASS: short JSON 200 sau 1,860s; GPU KV usage về 0%.
Stable Smoke PASS, API launcher startup + `/api/v1/health` 200; API kiểm thử đã
dừng. Hosting/capacity đạt trong fixture; T81 vẫn mở cho workflow quality/deadline.
Kiểm cuối app deployed/tasks 0, container list rỗng sau scale-to-zero; giữ
endpoint/Secret/Volume, không để helper GPU/backend chạy nền.

Launcher `apps/modal_qwen/client.ps1` giải mã token DPAPI vào process environment,
warm và chạy Smoke/API; không đọc/sửa `.env` bởi agent, không ghi plaintext token.
Mỗi role context riêng/evidence RAM vẫn giữ; ACD/QLoRA DEFERRED_BY_USER.

## 03/10/2026 — Billing đã cấu hình; sửa Python alias trong image

Người dùng xác nhận đã thêm payment method và tiếp tục deploy. Lần retry không
còn lỗi Billing, nhưng Modal không xác định được Python version. CPU sandbox
kiểm trực tiếp image pinned cho thấy có `/usr/bin/python3` (3.12.3, pip 26.2.1),
không có lệnh `python`. Thêm alias tới chính interpreter hiện có bằng registry
setup commands; build guard kiểm pip, version 3.12 và FastAPI/httpx/Pydantic/vLLM.
Không cài Python mới, đổi GPU/precision/context hoặc model revision.
Đang build/deploy lại; startup/smoke/GPU capacity vẫn chưa xác nhận.

## 03/10/2026 — Modal login/Secret/image build đạt; deploy chờ Billing

Người dùng đã hoàn tất `modal setup`. Kiểm live read-only bằng SDK lâu dài:
`modal app list --json` và `modal secret list --json` đều exit 0, trả danh sách
rỗng. Authentication đã đạt; chưa có App hoặc Secret `edu-law-qwen-host` trong
environment hiện hành. Chưa deploy/khởi động GPU. T81 chuyển sang bước cấu hình
Secret rồi deploy/warm; không đánh dấu GPU/262K/quality đã đạt.

Người dùng đã cho phép tạo token và tiếp tục deploy. Secret `edu-law-qwen-host`
đã tạo; token local mã hóa Windows DPAPI tại app `.credentials/` và gitignore,
roundtrip PASS, không in token hoặc ghi `.env`. Build image pinned vLLM thành công
trên Modal, nhưng deploy exit 1: **Please add a payment method to use L4 GPU
functions.** App `ap-9SJryj9rLV7rqdNZkTNQlN` đã tự chuyển `stopped`, tasks 0;
container list rỗng. Chưa có endpoint/GPU startup/smoke/VRAM. Cần người dùng cấu
hình payment method rồi deploy lại; không đổi GPU/precision/context để né lỗi.

## 03/10/2026 — T81A hoàn tất offline; SDK Modal lâu dài đã có

Thêm 7 test cases, capture actual HTTP payload trên cùng endpoint: client không
tích lũy messages; Hybrid/Hierarchy chạy tuần tự và đồng thời trên cùng workflow
không lẫn câu hỏi, facts hoặc evidence. Mỗi call có request ID riêng và output
reserve đúng role; generator/verifier chỉ nhận selected evidence, verifier nhận
draft của lượt hiện tại, repair nhận feedback giới hạn và draft liên quan gần nhất.
Fast/deep generator/verifier budget kiểm riêng và phục hồi ở call kế tiếp.
Runtime đã tách context đúng nên không thêm state hoặc sửa kiến trúc; checkpoint
disk, ACD/QLoRA vẫn chưa triển khai.

**Focused 308 PASS; full 838 PASS (99,73s)**; sau bổ sung assertion facts, 4 case
workflow isolation PASS. Ruff PASS, strict mypy 157 files PASS; negative control
monkeypatch client nối history bị test phát hiện, production source không đổi.
SDK Modal 1.6.0 đã cài trong `apps/modal_qwen/.venv/`, gitignore và deployment
definition import PASS. Kiểm read-only `modal app list --json` báo `Token missing`:
chưa deploy, chưa khởi động GPU hoặc xác minh capacity/quality. T81A đạt acceptance
offline; T81 vẫn mở cho login/Secret và toàn bộ live gates.
[Evidence](../operations/modal-qwen-verification.md),
[runbook](../operations/modal-qwen.md), [plan](../../tasks/modal-qwen-plan.md).

## 03/10/2026 — Làm rõ plan T81: context mỗi call và folder Modal

Theo xác nhận của người dùng, ACD/QLoRA **DEFERRED_BY_USER**, giữ nguyên T39–43.
Đã kiểm source: role tự dựng messages riêng, remote client không giữ chat history;
selected evidence nằm trong RAM local và truyền sang generator/verifier. Plan
ghi per-call budget, typed handoff, T81A test isolation cần bổ sung, checkpoint
disk chỉ opt-in. GENERAL_LLM giữ refusal theo phạm vi hiện hành.

Folder app riêng đã có `apps/modal_qwen/`. Runbook mới dùng SDK virtualenv ignored
`apps/modal_qwen/.venv/` cho vận hành lâu dài; chưa tạo/move SDK ở lượt này.
`tmp/t81/modal-cli/` là môi trường kiểm thử cũ. Lượt này chỉ sửa tài liệu/plan,
không đổi runtime hoặc chạy lại training/GPU; kết quả 831 tests phía dưới là
verification của code ở lượt trước, không là test implementation mới của T81A.
[Plan](../../tasks/modal-qwen-plan.md), [runbook](../operations/modal-qwen.md).

## 03/10/2026 — T81: Modal L4 FP8 offline host, pending user setup/live

Host mới có `rag_engine/serving/` và entrypoint `apps/modal_qwen/main.py`:
Qwen3.5-4B pinned revision, FP8 W8A8/BF16 residual-KV/native total 262144,
single generation/replica, auth trước body, bounded input/output, full-template
budget + output reserve, strict final JSON/stop và union EOS 248044/248046.
Host deadline 120s, disconnect cancellation và bounded dedup TTL chỉ trong
container. Giữ Adaptive/corpus/index/citation, DeepSeek offline và QLoRA 2B/4B.

Đã kiểm 36 host tests, focused core/provider/workflow/API 300 PASS trước bổ sung
EOS regression; Ruff và strict mypy 157 source files PASS, Modal SDK 1.6.0 validates
image/decorators offline, lock check và data CLI PASS. Context boundary mutation
bị test phát hiện. **Full final 831 PASS (85,22s)**; xem
[báo cáo T81](../operations/modal-qwen-verification.md).

Người dùng chưa cấu hình Modal. Chưa deploy hoặc gọi GPU/training, chưa xác nhận
VRAM/full-context/latency/legal quality. T81 còn mở cho live gates và workflow-wide
deadline/cancellation; ASGI HTTP 150s cũng có thể chặn long-context dù memory đủ.
ACD chỉ có kế hoạch nghiên cứu, không bật online và không thay QLoRA.
[Plan](../../tasks/modal-qwen-plan.md), [runbook/setup/deploy](../operations/modal-qwen.md),
[ADR-0051](../decisions/0051-modal-qwen-l4-fp8.md).

## 03/10/2026 — T80: host Colab đã ngừng; Modal chưa triển khai

Theo [ADR-0050](../decisions/0050-retire-colab-host-before-modal.md), đã gỡ GPU
entrypoint, serving implementation/tests, notebook, ngrok và pins host cũ.
Remote client/factory và tất cả query-time roles giữ nguyên, không dùng DeepSeek
thay host thiếu cấu hình. Adaptive Hybrid/BookRAG/citation/corpus/index/QLoRA giữ nguyên.
API/web local cần endpoint theo [contract remote](../specs/remote-llm-inference-v1.md).

Lịch sử T79/H1–H6 ở [archive](../archive/colab/status-history.md); live Colab bị hủy,
không phải đã đạt. Snapshot source và artifact không xóa được nằm trong
`tmp/_delete-manually-colab-20261003/`. Báo cáo retrieval/token giữ độc lập.
Verification T80: focused 265/full **795 PASS (108,70s)**, một dependency warning
cũ; Ruff/scoped format PASS, strict mypy **152 source files PASS**. Residual audit
319 code/config files không còn host imports/text hoặc đường dẫn retired hiện hữu.
Provider source giữ nguyên so với H6; tái đếm token sau chuyển thư viện vẫn cùng
report từng byte. T80 hoàn tất với folder tự xóa; xem
[báo cáo](../operations/colab-retirement-20261003.md) và
[plan](../../tasks/retire-colab-host-plan.md).
Chưa deploy Modal hoặc kiểm chứng GPU/quality/latency mới; không đọc/sửa `.env`.

## 02/10/2026 — T78I: router theo phụ thuộc căn cứ, không làm mất requested scope

Prompt router tiếng Việt phân biệt tra cứu độc lập/đối chiếu trực tiếp với
multi-hop theo quan hệ giữa căn cứ; không ép Hierarchy vì số văn bản, tình
huống cá nhân hoặc phép tính đơn giản. Giữ temperature=0/non-thinking, JSON
schema, threshold/fallback và cả hai retriever như T78.
Scope parser giữ document được yêu cầu dù có cohort/context; không trộn năm
nhập học vào năm quy chế và không thu hẹp ở lượt phân tích normalized context.
ADR-0044/Spec v0.21.0/README/plan/todo đã đồng bộ, policy cũ được chỉ rõ historical.

Verification: RED 10 failure trước fix; GREEN focused/integration; full **745
tests PASS**, một dependency warning đã có; Ruff PASS, strict mypy PASS 150
source file. Không gọi API thật, đọc `.env`, tune gold hay đổi data/model.
T78I complete ở phạm vi implementation/offline; T78G live-router acceptance/
rerank và T78H cleanup vẫn mở. Chưa công bố router Macro-F1 hoặc answer accuracy.
Xem [biên bản T78I](../operations/router-scope-refinement-20261002.md).

## 02/10/2026 — T78 đã khôi phục core Adaptive hai nhánh

Người thực hiện xác nhận lại: Adaptive RAG phải có **LLM router chọn Hybrid
hoặc Hierarchy**, BookRAG là implementation nhánh Hierarchy. Audit xác nhận bản
runtime theo ADR-0042 đã rút Hybrid khỏi online và ép mọi grounded sang BookRAG.
Runtime hiện có Hybrid dense/BM25/RRF và Hierarchy/BookRAG dùng chung pinned
AITeamVN encoder/lock. LLM router không còn multi-document bypass hoặc coercion
mọi grounded output. Hybrid thiếu document coverage/evidence nâng một lần có
trace; semantic/provider failure không bị đồng nhất với retrieval gap.
ADR-0043/Intent/Spec/README đã đồng bộ. Source viewer hỗ trợ Điều aggregate;
verifier primary citation dùng selected text, descendant citation dùng node excerpt.

Verification core: 733 Python test PASS (1 dependency deprecation warning), Ruff
PASS, strict mypy PASS 150 source file; web 7 unit/12 browser test và lint/type/
build PASS. Startup với artifact thật và Hybrid smoke PASS: top 3 Điều 28/2010,
20/2014, 21/2022. Startup kiểm 164 payload theo canonical content; bundle PASS.
Không gọi LLM thật hoặc xóa data/model. G live-router acceptance/rerank ablation
và H cleanup lịch sử còn mở, không coi fake-provider test là độ chính xác router
thật. Xem [T78 verification](../operations/adaptive-hybrid-restoration-20261002.md).

## Prototype GitHub v0.1.0 — đã phát hành 01/10/2026

T77 chuẩn hóa Git ignore, README/API docs và cách phân phối dữ liệu qua release
asset. Corpus, model và nguồn nghiên cứu giữ nguyên. Cache cũ, scratch scripts
và Java modernization hook không dùng đã chuyển vào
`tmp/release-v0.1.0/cleanup-backup/`, có thể phục hồi.

Verification workspace: 718 Python test, Ruff PASS, strict mypy Python 3.12
PASS trên 147 source file; web 7 unit test, 12 browser test, lint/typecheck/build
PASS. Hai lỗi E2E là locator không exact và fixture một document thiếu scope;
đã sửa test, không thay quality gate runtime. Bản export sạch + release assets
cũng đạt 718 test và bookrag-verify; dependency dùng môi trường uv đã khóa hiện
hành, import source từ export. T77 hoàn tất: main đã push và tag `v0.1.0`
trỏ tới `bd5bedc20a3cc5e5fb392be44ee3cb7f548104cb`. Hai ZIP runtime/regression
và `SHA256SUMS.txt` đã upload, xác minh size/digest phía GitHub.
[Bản phát hành prototype](https://github.com/DangShark/edu-law-chatbot/releases/tag/v0.1.0)
được gắn prerelease, không phải chứng nhận production hay kết quả held-out.

## Cập nhật 01/10/2026 — T76 / ADR-0042

BookRAG bundle full corpus đã import; AITeamVN 2.048, model pinned local.
Grounded runtime đã thay Hybrid/v4.2 bằng một BookRAG retriever; không còn BOTH
hay chọn lại 4/12 evidence. Baseline cũ chuyển sang evaluation offline.
1.513 tree node/provenance khớp; 3.667 graph node, 2.726 semantic edge.
Port giữ final visible context của 69/69 development cases và 57 complete;
workflow document-scope diagnostic đạt 59 complete, quote recall 91,2871%.
Các số này không phải human-reviewed held-out; gate M9 vẫn là nghiên cứu bổ sung.
Verification: 633 full tests, focused cuối 22, Ruff và strict mypy PASS;
API READY, hai live answers qua verifier, 7/7 citation mở đúng trang.
Live cross-document workflow mất 175,188 s, phần retrieval 2,179 s; bottleneck
là LLM verifier thinking. Verification/live smoke được ghi tại
[báo cáo vận hành](../operations/bookrag-integration-20261001.md).


Cập nhật: 2026-09-30.

## T75 — Chuyển dense embedding sang AITeamVN/Vietnamese_Embedding (hoàn tất)

Runtime và mọi consumer dense mới đã chuyển sang
`AITeamVN/Vietnamese_Embedding` revision
`dea33aa1ab339f38d66ae0a40e6c40e0a9249568`: 1.024 chiều,
L2-normalized, không query/passage prefix và `max_seq_length=2048`.
Main Adaptive Hybrid/Hierarchical dùng `standard-v1-3`; evaluation pilot và
Gradient ER v5 mới dùng cùng contract. Standard baseline dựng 512 vector
trên nguyên corpus fingerprint `9bc526a3…`; Hybrid rebuild BM25 binding với
chunk digest `339d441e…`. KG-RAG thuần graph không có embedding nên không đổi.

Main Qdrant index có 164 Article point. Smoke “điểm nào được học cải
thiện?” trả đúng top 3 Điều 21/2022, Điều 20/2014 và Điều
28/2010 ở main, Standard và Hybrid baseline. Manifest SHA-256 lần lượt:
main `5969a5b7…`, Standard `050725f2…`, Hybrid BM25 `f787fefc…`.

Verification offline: main 693 test pass (một warning dependency), Standard 35,
Hybrid 21, Graph 67; main Ruff/mypy 129 source file pass; Ruff 0.12.12 của ba
baseline pass. Không gọi DeepSeek, không đọc `.env`, không sửa corpus/gold
hoặc Graph đã publish. Ba cache `bqbbao6/vietnamese-legal-embedding` và
một cache AITeamVN tải hỏng đã xóa vĩnh viễn, giải phóng xấp xỉ
6,07 GiB; model AITeamVN hợp lệ và reranker vẫn còn. Gradient cache
contract được version theo hash để không xung đột config bất biến cũ.
Xem ADR-0041.

## T73 — Sửa retrieval Tree–Graph v4.2 sau review BookRAG (hoàn tất)

Resolver chặn alias khớp bên trong từ và yêu cầu ngữ cảnh cho ký hiệu/locator
ngắn; scope document được áp dụng trước seed/traversal/mapping/RRF quota và
ambiguity. Seed mapping giữ relevance của source, bỏ DOCUMENT; neighbor ưu tiên
relevance câu hỏi. Runtime expansion tính quota trên Article mới sau
projection/filter/dedup, ưu tiên approved reference và sibling gần nguồn;
trace giữ provenance raw node. API raw Tree mặc định vẫn giữ schema cũ. ADR-0040.

Verification offline: focused 56 pass, full 691 pass (một warning dependency
Starlette/httpx), Ruff pass, mypy 129 source files pass. Hash artifact v4.2,
config và input/index manifest pilot không đổi; hai lần chạy candidate có cùng
result signature. Paired development 16 câu Recall@5 giữ 1.0; relevance MRR
0.6354 → 0.6250, context MRR 0.4125 → 0.4208. Không coi là tăng answer accuracy.

Probe 40 câu với text retriever rỗng: inside-word alias seeds 73 → 0, nhưng
traversal vẫn truncated 31/40; câu diễn đạt "nợ môn/nhận bằng" vẫn không có
graph-only evidence. Đây là giới hạn diagnostic, chưa chạy lại answer/judge live.
Fresh quality audit PASS chỉ xác nhận kiểm tra kỹ thuật. Chi tiết trước/sau:
`tmp/bookrag-v4-2-review/t73-verification.md`. Không xây lại graph hay thêm cạnh.

## T72 — Hybrid route và sửa sai lệch quality-check (hoàn tất)

Adaptive workflow nay công bố `HYBRID_RAG`/`HYBRID_ONLY` cho nhánh thực tế dùng
Dense + BM25 + weighted RRF. Payload lịch sử `STANDARD_*` vẫn đọc được nhưng được
serialize thành tên mới; benchmark/report/manifest cũ không bị sửa hash.

Focus chỉ xét evidence đứng đầu từng văn bản và không còn làm mất context khác.
Citation judge chấp nhận provenance node con trong aggregate `coveredNodeIds`;
entailment vẫn chấm độc lập. Grounded generator retry một lần với JSON/schema lỗi
và error response giữ trace route/evidence. Retrieval report giữ Recall@5, đồng
thời thêm `finalContextRecall` để quan sát coverage context thực tế. Xem ADR-0039.

Verification offline: focused workflow/eval/API 218 pass; full repo 665 pass
(một warning dependency Starlette/httpx); Ruff pass; mypy 111 source files pass;
web 7 test, TypeScript, ESLint và Next production build đều pass. Không gọi API
DeepSeek live, không sửa corpus, Tree, Graph, mapping, index hoặc gold candidate.

## T71 — Evidence selection và reasoning thích nghi (hoàn tất)

Runtime không còn đồng nhất candidate retrieval với context gửi LLM. Retrieval vẫn
giữ pool rộng của T70 để bảo toàn recall, sau đó `evidence_selection.py` chọn theo
từng document bắt buộc: mặc định 4 evidence/document cho câu trực tiếp và 12 cho
câu nhiều vế, phép tính, ngoại lệ, so sánh/liệt kê hoặc route rủi ro. Thiếu coverage
thì fail closed. Focus chỉ chạy trong selected context; candidate pool vẫn nằm trong
audit. Không có question/case/node/Điều/đáp án benchmark trong policy.

Clarification/Router và fast Generator/Verifier dùng DeepSeek non-thinking ở
`temperature=0`; deep path giữ thinking `high`. Nếu fast path không qua verifier,
workflow tự mở rộng context và dùng deep provider cho tối đa hai repair. Verifier
deterministic/semantic/holistic vẫn giữ nguyên; không tắt quality gate để lấy tốc độ.
Trace/API/web nay tách số candidate/selected/cited evidence, hiển thị FAST/DEEP/
FAST_TO_DEEP, latency từng stage, số provider call và token usage nếu API cung cấp.
Telemetry không lưu prompt, response, chain-of-thought hoặc secret. Xem
[ADR-0037](../decisions/0037-chon-evidence-va-suy-luan-thich-nghi.md).

Live ba lượt cho “điểm nào được học cải thiện?” đều `ANSWER`/`PASS`, trả đúng ba
quy chế và ba citation: 101 candidate → 3 selected → 3 cited, `FAST`, 3 provider
call, 9.093 token; wall time 3,85 s, 4,28 s và 3,59 s. Retrieval khoảng 1,0–1,16 s,
generation 1,26–1,55 s, verification 1,25–1,50 s. Câu so sánh/liệt kê ba quy chế
từng lỗi trước đây đi `DEEP`: 118 candidate → 36 selected → 12 cited, repair một
lượt rồi `PASS`; 205,11 s và 416.937 token. Kết quả này xác nhận chính sách chỉ
dùng thinking cao cho câu khó, đồng thời cho thấy deep path vẫn là điểm cần tiếp
tục đo trên benchmark; các smoke không phải SLA hay phép đo chất lượng toàn tập.

Verification: focused workflow/provider/API 184 pass; full repo 650 pass (một
warning dependency Starlette/httpx); Ruff pass; mypy 99 source files pass; web
7 test, TypeScript, ESLint và Next production build đều pass. API đã được khởi
động lại với code mới và health `READY`. Không sửa corpus, Tree, Graph, mapping,
index hoặc benchmark.

## T70 — Evidence-first và kiểm chứng phản biện (hoàn tất)

Scope parser nay nhận đủ danh sách năm, viết tắt quy chế và số quyết định. Câu hỏi
đa văn bản chạy Standard + Hierarchical độc lập cho từng document với candidate
limit 100; evidence được nhóm theo document/relevance. Focus chỉ thay parent bằng
clause chính xác và đưa lên đầu, không còn xóa candidate khác hoặc biến top-5
evaluation thành trần context runtime.

Generator lập bảng sự kiện nội bộ theo từng văn bản và rà câu hỏi liệt kê. Verifier
giữ kiểm support claim/citation, đồng thời thêm lượt audit phản biện theo từng
evidence để bắt bỏ sót, mâu thuẫn và sai phạm vi. Evidence ID bị bỏ sót đi thẳng
vào feedback; workflow cho tối đa hai repair, mỗi bản đều phải kiểm lại và vẫn
fail closed. Clarification/Router dùng DeepSeek non-thinking 8.192 token;
Generator/Verifier dùng thinking `high` 65.536 token. Request vẫn gửi
`temperature=0`, nhưng theo tài liệu DeepSeek tham số này không có hiệu lực trong
thinking mode. Xem [ADR-0036](../decisions/0036-evidence-first-va-thinking-cho-suy-luan-phap-ly.md).

Live đúng câu `pilot-008`: retrieval 118 evidence; draft đầu bị bác vì unsupported/
incomplete, repair cuối `PASS` và câu trả lời có đủ nhóm 2010/2014/2022, học phần
tự chọn tự do, kỹ năng bổ trợ còn bị loại ở 2022, thay đổi ngoại ngữ và loại đạt P
từ 5,0. Lượt thinking-high accuracy-first mất 277,08 giây trước khi tách provider
decision/reasoning; chưa coi đây là latency đạt mục tiêu và không hạ recall/verifier
để rút thời gian.

Verification: workflow/provider 161 pass; full repo 642 pass (một warning dependency
Starlette/httpx); Ruff pass; mypy 97 source files pass. Audit scope đủ 200/200;
`pilot-125` là mismatch duy nhất vì câu hỏi không nêu năm nhưng candidate metadata
ghi chỉ 2022, nên runtime đúng policy vẫn đối chiếu ba quy chế. Không sửa benchmark,
corpus, Tree, Graph, mapping hoặc index.

## T69 — Bảo toàn thứ hạng retrieval khi focus evidence (hoàn tất)

Đã sửa lỗi `focus_heading_clause_evidence` có thể dùng một cụm mô tả phạm vi chung
như “quy chế đào tạo” để nâng một candidate nằm ngoài top-5 lên trước evidence đúng.
Focus nay chỉ hoạt động trong năm evidence đã được retriever xếp hạng vào ngân sách
cuối, đồng thời bỏ các phrase chỉ gồm tín hiệu nhận diện quy chế, văn bản hoặc năm.
Đây là quy tắc tổng quát; code và test không chứa câu hỏi lỗi, Điều 42, node ID hay
đáp án 60%. Corpus, index, Tree, Graph và mapping không thay đổi.

Verification: evidence-focus 8 pass; toàn bộ workflow 122 pass; full repo 628 pass
(một warning dependency Starlette/httpx); Ruff pass; mypy 108 source files pass.
Sau khi khởi động lại API, câu hỏi benchmark từng bị lỗi trả HTTP 200,
`ANSWER`/`STANDARD_RAG` trong 7,666 giây, trích `[E2]` từ Điều 42 trang 41; first và
final verifier đều `PASS`.

## T68 — DeepSeek‑V4.1‑Flash qua API chính thức (hoàn tất code/offline)

Toàn bộ LLM call hiện hành trong repo đã chuyển khỏi FPT Marketplace sang
`DeepSeekChatSettings`/`DeepSeekOpenAIChatClient` với
`DEEPSEEK_API_KEY`, base URL khóa `https://api.deepseek.com` và model API
`deepseek-flash`. Phạm vi gồm Adaptive query-time, Graph extraction/review và
LLM-as-a-judge. Không có fallback sang biến môi trường FPT.

Ở lát T68, request dùng non-stream, JSON mode, `thinking.type=disabled` và
`temperature=0`; ADR-0036/T70 đã thay riêng cấu hình query-time generator/verifier
bằng thinking `high`. Chỉ `finish_reason=stop` được nhận. Các config Graph hiện hành dùng
`DEEPSEEK_API`/`deepseek-flash`; contract vẫn đọc cặp provenance FPT cũ để giữ
khả năng kiểm artifact lịch sử, không phải đường gọi FPT.

Verification offline: provider slice 25 pass; full repo 626 pass (một warning
dependency Starlette/httpx), Ruff pass và mypy 108 source files pass. Ba baseline
Standard/Hybrid/Graph đạt 33/21/67 test. Chưa chạy live
DeepSeek vì secret trong `.env` do người vận hành quản lý và live call cần opt-in
riêng. Không sửa corpus, Tree, Graph, mapping, benchmark hoặc prompt nghiệp vụ.
Xem [ADR-0035](../decisions/0035-chuyen-sang-deepseek-v4-1-flash-chinh-thuc.md).

## T67 — Section câu hỏi và từ chối ngoài phạm vi (hoàn tất)

Route `GENERAL_LLM` được giữ để tương thích API nhưng nay trả lời từ chối cố định,
không gọi LLM, retrieval hoặc verifier; web gắn nhãn `NGOÀI PHẠM VI HỖ TRỢ`.
Grounded generator nhận `questionParts` và trả đúng section `Q1..Qn` với trạng
thái `ANSWERED`, `CONDITIONAL` hoặc `INSUFFICIENT_EVIDENCE`. Verifier kiểm khớp
section/claim, nhận toàn bộ question parts và cho phép giữ phần đã có căn cứ khi
một vế khác thực sự thiếu. Mọi section thiếu căn cứ vẫn map về public
`ABSTENTION`; public response union và một lượt repair không đổi.

Renderer chỉ gắn `[E#]` vào thân đáp án. Tên quy chế kèm năm được chuẩn hóa bằng
document ID khóa; citation card giữ Điều/Khoản/Điểm và trang PDF. Prompt không
chứa ví dụ hay rule riêng cho tình huống QH-2022. FPT DeepSeek-V4-Flash tiếp tục
`temperature=0`, output budget 8.192 token. Không sửa corpus, Tree, Graph, index
hoặc gold candidates. Xem [ADR-0034](../decisions/0034-section-cau-hoi-va-tu-choi-ngoai-pham-vi.md).

Verification offline: workflow/API 135 pass (một warning dependency), web unit
7 pass, ESLint và Next production build pass. Playwright E2E chưa chạy được vì
Next dev server của người dùng đang giữ lock; không dừng tiến trình đang dùng.
Smoke live FPT đã qua: provider JSON pass; fixture hai vế tổng quát sinh đúng
`ANSWERED` + `INSUFFICIENT_EVIDENCE`, một claim/một citation và verifier `PASS`
với model `DeepSeek-V4-Flash`, `temperature=0`. Full runtime thứ hai không được
khởi động vì Qdrant local đang được API hiện hành giữ lock.

## T66 — Prompt và căn cứ đọc được cho sinh viên (hoàn tất)

Đã viết lại năm system prompt tiếng Việt: phân biệt facts/nguồn luật, phạm vi
đối chiếu/tính áp dụng, suy luận có căn cứ/bịa thông tin, quyền đề nghị/tự động
được duyệt. Generator trả đúng trọng tâm và từng vế hỏi, không ép khung dài cho
câu đơn giản. Verifier nhận documentId trong citedSources và kiểm từng tiêu chí
supported/complete/applicable/granular, không đánh giá văn phong.

Repair nhận `previousClaims` để lỗi theo số claim có đối tượng sửa cụ thể.
Renderer của lát T66 từng gắn Điều/Khoản/Điểm trong thân đáp án; ADR-0034/T67 đã
thay phần trình bày này bằng nhãn `[E#]` ngắn và citation card. Không thêm lượt
LLM trình bày. Phép tính có nhãn lẫn trong văn xuôi bị
chặn và chuyển repair thay vì âm thầm bỏ qua bộ kiểm số học.

Verification: full repo 619 pass; sau bổ sung test/guard nhãn Quyết định ban hành,
lượt cuối workflow/API 128 pass. Ruff rag_engine/query_api pass; mypy 96 files
pass. Có một warning phụ thuộc Starlette/httpx, không phải failure.
Chín kiểm tra live FPT đúng kỳ vọng: ba câu với nguồn giả lập, một bản nháp sai
bị verifier bác, một repair sửa đúng, và bốn kiểm tra clarification/router/general.
Không dùng gold để sửa prompt; smoke không chứng minh tăng accuracy benchmark
hoặc latency end-to-end. Không kiểm browser trong lát này. API đang chạy cần
khởi động lại để nạp code. Xem [ADR-0033](../decisions/0033-prompt-va-can-cu-doc-duoc-cho-sinh-vien.md).

## T65A — Gỡ giới hạn local/OOM khỏi query-time FPT (hoàn tất)

Runtime `DeepSeek-V4-Flash` qua FPT không còn cắt evidence khi tổng text vượt
10.000 ký tự và không còn provider compact 1.024/2.048 token. Toàn bộ query-time
dùng một provider với `max_tokens=8.192`; grounded prompt có guard 400.000 ký tự
để từ chối request bệnh lý trước network mà không âm thầm bỏ nguồn. Final
`topK=5`, document scope, dedup/rerank, coverage, semantic verifier và one-repair
được giữ vì là ràng buộc chất lượng/workflow, không phải giới hạn VRAM.

Test RED/GREEN gồm evidence 21.000 ký tự phủ ba văn bản, prompt lớn hơn giới hạn
cũ 100.000 ký tự và runtime output budget. Verification: full repo 615 test pass
(1 warning phụ thuộc Starlette/httpx), Ruff pass, mypy 96 source files pass.
Không gọi live API trong lát này; tiến trình API đang chạy phải được khởi động
lại để nạp code/config mới. Xem [ADR-0032](../decisions/0032-go-bo-ngan-sach-local-cho-query-time-fpt.md).

## T65 — FPT API cho query-time và ba baseline (đang hoàn tất)

Adaptive workflow đã chuyển từ llama.cpp về `FptWorkflowSettings`/
`FptOpenAIChatClient` với `DeepSeek-V4-Flash`, `temperature=0`; CLI smoke dùng cờ
`--confirm-live-api` và smoke live đã qua. Prompt tiếng Việt, retrieval,
Tree v1.1, Graph/mapping v4.2, Graph extraction và judge độc lập không đổi.
Ba baseline trong `D:\base_line_KLTN` dùng chung cấu hình FPT answer LLM;
`ANSWER_LLM_PROVIDER=llama_cpp` bị từ chối và launcher hiện hành là
`run_rag.ps1` ở gốc repo baseline. Test Standard 31/31, Hybrid 21/21,
Graph 67/67 qua (Graph cần `--basetemp` riêng do thư mục pytest cũ bị khóa).
Full repo chính 614/614 test qua; Ruff qua; mypy trên bốn module migration qua.
Mypy toàn package còn một lỗi annotation ở `workflow/engine.py` thuộc thay đổi
có sẵn ngoài migration. Live API workflow trả HTTP 200/type `ANSWER` cho câu
hỏi về học cải thiện theo quy chế 2022. Live baseline Standard cũng trả câu trả
lời có citation khi dùng cấu hình FPT hiện hành từ repo chính; file `.env` riêng
của baseline hiện trả `AuthenticationError`, cần người vận hành cập nhật key ở
đó trước khi chạy trực tiếp `run_rag.ps1`.

Chưa xóa được sáu thư mục Qwen/llama.cpp đã kiểm kê (~30,9 GiB): lệnh xóa
PowerShell bị môi trường thực thi chặn trước khi chạy, không có dữ liệu nào bị
xóa. Không dùng đường vòng. T65 chưa đánh dấu hoàn tất cho tới khi dọn cache
và xác minh sau xóa.

## T64 — Qwen3 Legal 4B Q4_K_M local qua llama.cpp (2026-09-21)

Toàn bộ query-time LLM (Clarification, Routing, General, Grounded generation,
Semantic verifier và Repair feedback) đã chuyển thành công từ FPT sang backend
local tương thích OpenAI của `llama.cpp`. Mô hình sử dụng là
`luanngo/Qwen3-4B-VietNamese-Legal-Chat` (revision `a3f03d36ff...`), lượng tử
`Q4_K_M` (dung lượng 2,38 GB, SHA-256 `b9212e27...`).

- **Phần cứng & VRAM:** Server chạy trên NVIDIA RTX 2050 4 GB, context 16.384,
  Flash Attention, KV cache Q8 (`q8_0`). Đo đạc thực tế qua `nvidia-smi` chỉ tiêu
  thụ ~2,37 GB / 4 GB VRAM (còn trống ~1,6 GB), không bị OOM hay tràn sang CPU.
- **Tiếng Việt 100%:** Toàn bộ prompt query-time được Việt hóa thống nhất; giữ
  nguyên các trường JSON contract kỹ thuật. Có regression test khóa việc không sót
  chỉ dẫn tiếng Anh.
- **Xác minh trực tiếp:** Live qua FastAPI:
  - Đơn văn bản ("Theo Quyết định 3626/2022, điểm nào được học cải thiện?"): định
    tuyến `STANDARD_RAG`, trả kết quả trong 14,41s, dẫn đúng `Điều 21, Khoản 5`,
    verifier `PASS`.
  - Đa văn bản ("Điểm nào được học cải thiện?"): định tuyến `HIERARCHICAL_RAG`
    (`MULTI_PROVISION`), trả kết quả trong 33,46s, trích dẫn chuẩn cả 3 quy chế
    2010/2014/2022, verifier `PASS`.
- **Chất lượng kiểm thử:** Full test suite 627 passed (1 deprecation warning
  Starlette/httpx), Ruff 0 lỗi, mypy 126 source files passed. Graph extraction
  v4.2/v5 và LLM judge vẫn giữ cấu hình độc lập không bị ảnh hưởng.
  Xem [ADR-0030](../decisions/0030-chuyen-query-time-sang-qwen3-legal-4b-llama-cpp.md)
  và runbook [llama-cpp-qwen3-4b-local.md](../operations/llama-cpp-qwen3-4b-local.md).

## T63 — dọn báo cáo lịch sử (2026-09-17)

`data/reports/` hiện giữ 17 report ở gốc thuộc v4.2/v5, route dev hiện hành
và gold QC; nhánh `bookrag-v5/` vẫn giữ precision report v5. 38 report cũ
(35 ở gốc, 3 trong `_archive/` cũ) được chuyển nguyên byte sang
`output/archives/legacy-reports/`, có ZIP dự phòng. Đã đối chiếu SHA-256
38/38; R2 lock v1/v2 vẫn khớp hash mà không sửa lock/report. Các đường dẫn
report cũ ở những mục trạng thái lịch sử bên dưới là vị trí **khi chạy**, không
còn là vị trí hiện tại. Xem [ADR-0029](../decisions/0029-luu-tru-bao-cao-thi-nghiem-lich-su.md)
và [bản đồ dữ liệu](../../data/README.md).
Full pytest 587 passed (1 deprecation warning Starlette/httpx); Ruff bốn
package và mypy 122 source passed. CLI so sánh pilot lịch sử chạy offline
`PASS`; quality report v4.2/v5 còn `PASS`.

## T62 — dọn artifact Tree–Graph lịch sử (2026-09-17)

`data/processed/` hiện chỉ có 10 artifact Tree v1.1, Graph/mapping v4.2 và bộ
v5; v4.2 vẫn là mặc định, v5 vẫn là nhánh thử nghiệm. 22 Tree/Graph/mapping/
manifest cũ được giữ nguyên byte trong `output/archives/legacy-processed/`
và ZIP dự phòng cùng thư mục cha; 22/22 SHA-256 khớp. Archive bị Git bỏ qua,
người tái lập thí nghiệm cũ cần giữ bản sao địa phương. Config/R2 lock lịch sử
không bị sửa hash; retrieval loader dùng fallback hẹp cho tên cũ vắng mặt.
Các đường dẫn `data/processed/...` cũ ở các phần trạng thái lịch sử bên dưới
là dấu vết **tại thời điểm chạy**, không còn là vị trí file hiện tại. Xem
[ADR-0028](../decisions/0028-luu-tru-artifact-tree-graph-lich-su.md) và
[bản đồ dữ liệu](../../data/README.md).

Full pytest: 583 passed, 1 deprecation warning (Starlette/httpx); Ruff bốn
package và mypy 122 source passed. Quality audit v4.1/v4.2/v5 PASS; loader
hierarchy v1/v4.1/v4.2/v5 nạp offline. T62 chưa đổi corpus, gold QA, kết quả
benchmark hoặc bộ runtime mặc định.

## Bản thảo Chương 2 và cấu hình so sánh (2026-09-15)

Người thực hiện chốt B1/B2/B3/Ours cho bảng A theo ADR-0025. Chương 2 trong
`output/pdf/overleaf-thesis-revised.tex` đã viết cơ sở LLM, RAG/dense/lexical,
Tree–Graph, adaptive routing, grounding/verifier và QLoRA; PDF đã biên dịch để
kiểm tra bố cục. Đây là **thay đổi contract và bản thảo**: B2/B3 chưa có
implementation/config freeze, gold QA/benchmark gate vẫn mở và chưa có kết quả
final run. Thí nghiệm B QLoRA giữ nguyên phạm vi offline theo ADR-0020.

## Giai đoạn 4 và 6 — workflow/API/web đã qua smoke live (cập nhật 2026-09-17)

T34G ngày 17/09 rà nguy cơ overfit T34F: không có nhánh gán sẵn Điều 46–47
hay kết luận Giỏi, nhưng prompt cũ chứa đúng `120 * 5 / 100` và facets chỉ
hoạt động với 2–4 dấu hỏi trong một document. Đã đổi sang hướng dẫn phần trăm
dạng biến, giữ yêu cầu số có căn cứ; sửa câu prompt bị ghép sai. Truy xuất
nhiều vế nay hỗ trợ chấm phẩy/danh sách đánh số có từ hỏi, đồng thời giữ
full query, budget top-5 và document coverage khi so sánh nhiều quy chế.
Test fake retriever phủ ca 2014, so sánh 2010/2022, câu một ý có dấu chấm
phẩy dữ kiện, giới hạn hơn bốn vế và nhiều ngưỡng phần trăm khác 120/5.
Full pytest 575 passed (1 Starlette deprecation warning), Ruff rag_engine/
query_api và mypy 95 source đạt. Smoke FPT ngoài ca gốc hỏi rút học phần
khóa QH-2014 trả `ANSWER`/`PASS`, chỉ dẫn 5115/2014; nội dung chưa được rà
độc lập từng citation theo PDF nên không coi là điểm benchmark.
Heuristic không bảo đảm tìm hết mọi căn cứ; semantic verifier vẫn dùng LLM,
không phải phê duyệt pháp lý độc lập. Không dùng gold để tune runtime.

T34F ngày 17/09 xử lý ca nhiều vế tốt nghiệp của khóa `QH-2022`: trước sửa,
scope bị mở sang ba quy chế vì không nhận dấu gạch nối; retrieval top-5 của
nguyên câu bỏ Điều 47, rồi validator có thể từ chối phép đổi ngưỡng 5% vì
hằng số 100. Sau sửa, scope chỉ 3626/2022, truy xuất riêng từng vế hỏi và
hợp nhất trong top-5; cho phép đổi `100` khi phần trăm có trong chính nguồn dẫn.
Đối chiếu trực quan PDF scan canonical trang 48–50: Điều 46(1)(đ) yêu cầu
ngoại ngữ, Điều 47(10) cho hoàn thành trong 3 năm, Điều 47(5)(a)/(7) đặt hạng
Xuất sắc 3,60–4,00 và hạ một hạng nếu tín chỉ phải học lại vượt 5%.
Lượt live trung gian đã trả lời đúng ý nhưng dẫn nhầm Điều 46(1)(d) cho ngoại
ngữ; semantic verifier cũ vẫn PASS. Vì vậy generator nay nhận đoạn trích ứng
với từng node và verifier kiểm chính đoạn được dẫn. Live API cuối trên nguyên
văn câu hỏi trả `ANSWER`/`PASS` không repair, có citation đúng Điều 46(1)(đ),
Điều 47(10), (5)(a), (7), phép tính ngưỡng `120 * 5 / 100 = 6` tín chỉ và hạng
Giỏi có điều kiện. Full pytest 567 passed (1 Starlette deprecation warning),
Ruff rag_engine/query_api và mypy 95 source đạt. Đây là một smoke, chưa phải
kết quả benchmark/gold; không sửa `data/benchmarks` hoặc đổi Graph mặc định.

T34E ngày 17/09 sửa regression `INTERNAL_ERROR` trên câu GPA `3,68/4,00`:
bộ kiểm từng gọi `int("3,68")` khi loại mốc năm, gây `ValueError`. Nay chỉ
token bốn chữ số nguyên ASCII trong khoảng 2000–2100 mới được xét là năm;
hai dạng dấu phẩy/dấu chấm có test RED/GREEN. Full suite 561 passed, Ruff
`packages` và mypy 95 source passed. Smoke
runtime mới bằng đúng câu hỏi người thực hiện: `ANSWER` sau 161,03 s, lượt
đầu `CALCULATION_MISSING`, lượt sau không issue. Đây là xác nhận không còn
exception ở ca đó, không phải đánh giá độ đúng pháp lý hay latency SLA. Cần
khởi động lại API cũ để nạp mã mới.

T34C–T34D đã hoàn tất kỹ thuật: renderer plain text cho grounded `ANSWER` sau
verifier, gắn
`[E#]` cạnh từng claim và chỉ có mục tính toán khi cần. Trước semantic verifier,
validator số học xác định kiểm biểu thức tín chỉ/GPA, số đầu vào, kết quả, làm
tròn có căn cứ và con số trong kết luận; sai thì đi qua tối đa một repair hiện
có, không tự sửa câu trả lời. Đây không phải bộ kiểm pháp lý độc lập: loại tín
chỉ, công thức và phạm vi quy chế vẫn cần semantic check và human review. Không
đổi API schema, route, model, Graph mặc định hay gold benchmark. ADR-0027 ghi
quyết định. Full suite 558 passed, Ruff `packages` và mypy 95 source đạt.
Live FPT có `ANSWER` cho câu cải thiện điểm (19,61 s, 3 citation) và phép trừ
tín chỉ `128 - 92 = 36` (47,98 s, 1 citation). Đã đối chiếu trực quan Khoản 5
Điều 21 với trang PDF canonical 20 của 3626/2022. Thời gian này chỉ là hai
smoke, không bảo đảm tốc độ/độ đúng trên tập rộng; phần toán học không thay thế
kiểm nghĩa pháp lý.

T34B đã giảm latency ở câu tra cứu quy chế rõ ràng: Clarification/Router dùng
policy xác định trước khi gọi FPT; câu nhiều văn bản đã rõ chọn Hierarchical.
Evidence của câu “điểm nào được học cải thiện?” từ 5 Điều (~20,5 nghìn ký tự)
được thu hẹp có điều kiện xuống 3 Khoản (~1,15 nghìn ký tự), vẫn giữ citation
cho cả ba quy chế. Workflow dùng endpoint chat FPT được công bố, Graph extraction
không đổi endpoint/model. Live smoke sau sửa: load runtime 2,44 s; Clarification
0,00 s; Routing 0,00 s; retrieval 0,24 s; generation 107,92 s; semantic verifier
25,67 s; tổng answer 133,83 s, `ANSWER`, verification `PASS`, 3 citations/3
document. Trước sửa, một run cùng câu tổng 285,49 s rồi lỗi HTTP 524 (các
state 105,40/54,77/0,20/125,13 s). Hai run không phải A/B cố định: latency
FPT biến thiên; thay đổi loại bỏ hai lượt gọi và giảm prompt, không bảo đảm
thời gian phản hồi của provider. Sau đó T34B bổ sung ngân sách 2.048 token chỉ
cho evidence đã thu hẹp (tối đa 3 Khoản/2.000 ký tự); trường hợp khác và retry
do output bị cắt cụt vẫn dùng 8.192. Live smoke mới trên đúng runtime: generation
8,71 s, verifier 12,95 s, tổng 21,87 s, `ANSWER`/`PASS`/3 citation. Một probe
trước đó dùng 2.048 token cũng đạt `ANSWER`/`PASS` trong 19,63 s. Các lần đo
khác nhau và không chứng minh SLA từ FPT. Full suite trước ngân sách compact
536 pytest. Sau ngân sách compact, thêm một live run 24,12 s cũng `ANSWER`/
`PASS`/3 citation; đáp án được đối chiếu tại chỗ với Khoản 5 của các Điều
28/2010, 20/2014, 21/2022 và thang điểm 2010. Full suite cuối 539 pytest,
Ruff rag_engine/query_api và mypy 93 source đều đạt.

T34A đã sửa excessive clarification và phạm vi retrieval. Question analysis tách
năm học lịch sử khỏi năm tuyển sinh: câu “tôi học năm 2011…” lấy nguồn 2010 mà
không hỏi chương trình/trường; câu tra cứu quy chế không có mốc lấy cả ba văn bản
và bắt buộc citation phủ 2010/2014/2022, nếu thiếu thì repair tối đa một lần rồi
abstain. Route công khai vẫn chỉ có ba nhánh. Low-confidence in-scope dùng
`retrievalStrategy=BOTH`, hợp nhất Standard/Hierarchical trong cùng `topK` rồi
chạy một generator/verifier. Runtime vẫn dùng Graph v4.2.

Smoke FPT ngày 16/09: câu 2011 trả `ANSWER`, chỉ dẫn 2010, không Clarification;
router confidence thấp nên dùng `HIERARCHICAL_RAG` + `BOTH`. Câu không mốc trả
`ANSWER`, `HIERARCHICAL_RAG` + `BOTH`, 5 evidence và 3 citation phủ đủ ba văn bản.
Không in hoặc lưu credential/nội dung đáp án trong biên bản smoke.

`AsyncJsonChatProvider`/fake provider, FPT workflow settings tách khỏi Graph,
typed state/response union, Clarification, Routing, General, grounded claims,
deterministic citation checks, semantic verifier và bounded one-repair engine đã
có code/test. Runtime nối Standard v1.1 + Hierarchical Graph v4.2; chưa chuyển
sang Graph v5 mặc dù v5 đã publish kỹ thuật. DeepSeek-V4-Flash qua FPT là model
query-time tạm thời theo ADR-0024; QLoRA 2B/4B chưa triển khai. Không dùng
benchmark v1 cho phát triển workflow. Sau khi người thực hiện cho phép gọi FPT,
provider smoke đã đạt. Route development report ngày 14/09 từng đạt 18/18 nhãn kỳ vọng
(Standard 12/12, Hierarchical 4/4, General 2/2; bỏ qua 4 case không có nhãn),
dataset SHA-256 `e07be417f5450d00c35ac1a3fcdf0ee5c6ab8bdfe3e9b740ff364072004ea819`,
report SHA-256 `e5e7cf09453eb186e826cdc25aede757eb6a3505e733de9577758063bf5971f3`.
Đã sửa parse `normalizedContext: null` và policy câu hỏi một điều/khoản sau
hai run lưu audit (5/18, 14/18); kết quả 18/18 là **development sau tuning**,
không phải held-out/gold hoặc ước lượng generalization. ADR-0026 đã đổi policy
cho câu không mốc, vì vậy report này hiện chỉ là artifact lịch sử và phải đợi
T58A rà lại nhãn trước khi chạy/báo cáo lại. Clarification trace
giữ `normalizedContext` và explicit user context thắng giá trị model mâu thuẫn;
giá trị nhận diện vẫn là dự đoán LLM, đợi T58A/T50B chấm độc lập.

`packages/query_api/` cung cấp health, answers, allowlisted source và SSE có
error envelope ổn định. `apps/api/` chỉ wiring ASGI; `apps/web/` là Next.js demo
typed, có chat states/citation/source/trace. SSE `delta` là đáp án đầy đủ sau
verifier, chưa phải token streaming. Browser E2E có chín kịch bản UI với API
fixture và một kịch bản full-stack Next → FastAPI → AdaptiveWorkflow với
`FakeJsonChatProvider`; test thứ 11 kiểm race khi chọn hai citation, test thứ 12
kiểm mobile. Đã xem screenshot trang Standard/source và mobile. Source API
không lộ đường dẫn file; demo local bind loopback, chưa có auth/rate limit cho
public Internet. Smoke thật qua Query API local TestClient đạt health 200 READY,
answer 200 `ANSWER`/`STANDARD_RAG` (2 citation sau thay đổi T33), trace giữ đúng
document ID và verifier PASS/PASS. Một câu hỏi 2014 khác trả 503
`PROVIDER_OUTPUT_ERROR` ở Grounded khi model không trả cấu trúc hợp lệ; fail
closed, không sinh đáp án thiếu citation. Không coi PASS của cùng LLM là xác
nhận nội dung pháp lý độc lập. Contract:
`docs/specs/adaptive-workflow-api-v1.md`.

Verification cuối 16/09: full pytest 529 passed, Ruff toàn package/app và mypy 119
source files đạt; frontend unit 4 passed, lint/typecheck/build đạt, Chromium
E2E 12 passed, `npm audit` 0 vulnerability. Còn một StarletteDeprecationWarning
từ FastAPI TestClient/httpx;
không ẩn warning hoặc đổi dependency vội. Live load phát cảnh báo FastEmbed
0.8.0 dùng mean pooling cho model dense hiện tại, trong khi manifest index chỉ
khóa model/dim, không khóa pooling/version; chưa kết luận chất lượng retrieval
từ một smoke và không tự rebuild index đang dùng.

## Graph v5 — đã xuất artifact sạch, chưa được chọn làm R2 mặc định

ADR-0023 và T61A–T61E: embedding
`bqbbao6/vietnamese-legal-embedding` revision
`8c751e8ca9395c98ad06d5afaed6281b73e29f9f` cho các lần chạy mới theo ADR-0038;
Graph v5 đã publish trước migration vẫn giữ provenance model cũ. Reranker
`AITeamVN/Vietnamese_Reranker`, LLM `DeepSeek-V4-Flash` qua FPT.
Chốt ngưỡng nhân `current >= previous * 0.6` theo code tác giả, sửa lỗi so sánh
độ dài để chọn hết→NEW, đã đánh dấu trong `gradient_selection.py` và test.
T61A có validator/raw contract và audit thật: REEXTRACTION_REQUIRED cho 1.513
node Tree v1.1. Entity v4 thiếu description và dùng canonical cũ; relation có
2.729 occurrence gắn endpoint canonical. Đã thêm state/alias/identity scope,
unit-level vector visibility, model/LLM adapter, immutable API journal và CLI
extraction có opt-in. Người thực hiện cho phép gọi FPT không hạn mức ngân sách;
runtime vẫn có giới hạn retry/call và không hiển thị credentials.
Extraction độc lập hoàn tất 1.513/1.513 Tree node: 4.128 raw entity mention,
3.513 raw relation. ER run `a905a8c1afba79f1` tạo candidate gồm 3.109 entity,
3.513 relation; candidate vẫn `UNREVIEWED` trước second-pass review. Review FPT
hoàn tất 508/508 batch, 0 failure; proxy override hash-bound duyệt lại 21
`PROVISION` có node Tree một-một và bác 56 quan hệ có `LEGAL_CONCEPT` endpoint
bị bác. `reviewed-candidate.manifest.json` ghi 3.001 entity/2.780 relation đã
duyệt, 108 entity/733 relation bị loại, còn 772 ownership gap. Đây là review
`codex-human-review-proxy`, không phải duyệt độc lập của người thực hiện.

REGULATES precision sample phân tầng 60 case của candidate ban đầu được proxy
chấm 58 đúng/2 sai (96,67%, ngưỡng 95%); hai false positive đã bị loại khỏi
bản xuất. Tỷ lệ này **không** đo riêng các cạnh isolate repair mới. Ownership
đã review 772/772 và đóng 1.475/1.475 provision đúng một
`MAPPED_TO`. Isolate audit 626 case được rà toàn bộ; vòng phản biện quan hệ
độc lập rà 439/439 proposal hợp cấu trúc, bác phần lớn và proxy bác thêm 42
cạnh yếu theo evidence. Final isolate giữ 101 `MISSED_RELATION` được duyệt,
513 `JUSTIFIED_RETRIEVAL_ONLY`, 12 `INVALID_OR_DUPLICATE`; không còn
`MISSING_ENTITY_ENDPOINT` chưa phân loại. Review là
`codex-human-review-proxy`, **không phải phê duyệt độc lập của người biên soạn**.

`data/processed/clean-graph-v5.json`, mapping, redirect, canonical, unresolved
và `graph-build-v5.manifest.json` đã được xuất đồng bộ, `PUBLISHED_CLEAN`:
3.001 entity, 3.651 relation, 1.475 ownership, 101 isolate repair, 2 precision
correction. `data/reports/processed-artifact-quality-v5.json` đạt `PASS` trên
1.513 Tree node; còn 169 full isolate và 497 semantic isolate (trong đó 328
structural-only), được giữ để truy hồi trực tiếp chứ không tự tạo cạnh ngữ nghĩa.
Publication lặp lại cùng input cho cùng hash; 355 test `rag_engine`/
`eval_harness`, Ruff và mypy 85 source file đạt.

Paired development dùng config matched, cùng Standard/index/Tree và 16 grounded
case: Recall@5 của Standard 0,7708; Hierarchical v5 0,7500, so với v4.2 matched
1,0000. Có 5 case giảm recall; hai run v5 có cùng signature
`a2d3effcc8d1c36e288d7d740f0fda0653768e0459cf95d353f8137abd55bdc4`.
So sánh tại `data/reports/hierarchical-rag-pilot-v4-2-v5-matched-comparison.json`
trả `REVIEW_REQUIRED`. Đây là kiểm retrieval trên development, không phải
answer-quality benchmark; giữ v4.2 làm baseline, chưa chuyển R2 mặc định sang v5.

## Matched reranker — đã kiểm development, chưa phê duyệt R2

ADR-0022: giữ Standard v1.1 nguyên trạng, thêm config
`configs/retrieval/hierarchical-v4-2-matched.yaml` với token-overlap rerank tắt hẳn.
Config/control cũ giữ nguyên; không sửa Tree/Graph/index hoặc câu/nhãn development.
Trên 16 grounded dev: Recall@5 Standard/Hierarchical 0.770833/1.000000;
relevance MRR@5 0.488542/0.651042. Control Hierarchical 0.640625;
không có Recall regression và hai matched run có cùng signature
`cda559d3928032d2f5c2cb67d2107da5dc766bbd42f598b17623d6e796c4c039`.
Report: `data/reports/hierarchical-rag-pilot-v4-2-matched-comparison.json`.
Verification: 316 tests/Ruff/mypy đạt; lệnh và giới hạn ở ADR-0022.
Đây là development retrieval, không phải answer accuracy/gold evaluation.
T59 chỉ xong lát reranker; T57/T58/T58A và protocol còn mở. Chưa tạo hoặc duyệt gold.

## Phạm vi đánh giá đã chốt — scorer development đã có, benchmark cuối chưa chạy

Theo yêu cầu người thực hiện và ADR-0021, chỉ đánh giá nghiên cứu Tầng 2 (semantic/
retrieval) và Tầng 3 (answer/verifier). Specification v0.18.1, framework mục 4/5
và plan/todo đã đồng bộ contract/denominator/task. Tầng 1 và Tầng 4 trong framework
chỉ giữ tham khảo; gate nguồn/hash và integration/browser E2E vẫn bắt buộc.

Ngày 18/09 đã có scorer thuần T50A cho group Recall@5/MRR@5/Context Precision@5
trên final context và judge T50C độc lập trên fixture/development trong
`packages/eval_harness/`. Judge FPT được ghim `DeepSeek-V4-Flash`, `temperature=0`;
unit test dùng fake/HTTP mock, không gọi live. Package đạt 52 test, Ruff, mypy;
full suite 608 passed, một warning Starlette.

T58/T58A/T59 vẫn phải khóa gold/semantic contract/protocol trước final run; T59A
chưa human-calibrate judge. T50B/T50D và T50 runtime/report wiring cũng còn mở;
chưa có điểm answer benchmark cuối hoặc phê duyệt R2/B1. T54 vẫn là component
evaluation của Ours, không tính Behavior/E2E Success.

## Sửa lỗi review — bộ kết quả mới

Theo yêu cầu người thực hiện, F01–F05 bổ sung sửa lỗi ADR-0019. Bộ đang dùng để
kiểm tra sau sửa là:

- Tree: `data/processed/clean-tree-v1-1.json` (1.513 node).
- Graph: `data/processed/clean-graph-v4-2.json` (1.664 entity, 2.574 relation).
- Mapping: `data/processed/entity-tree-mapping-v4-2.json`.
- Manifest: `data/processed/review-correction-v4-2.manifest.json`.
- Config: `configs/retrieval/hierarchical-v4-2.yaml`, `standard-v1-2.yaml`.
- Index mới: `data/indexes/standard-v1-1/`, 164 Điều; không ghi đè index v1.
- Quality: `data/reports/processed-artifact-quality-v4-2.json`, `PASS`.
- Pilot: `data/reports/hierarchical-rag-pilot-v4-2.json`.

Parser bổ sung sourceFragments để ghép theo thứ tự nguồn. Migration xác nhận mọi
ID/nội dung/provenance/review cũ không đổi; `clean-tree.json` gốc giữ nguyên. Resolver
Điều trả cùng text/phạm vi trang như retrieval. Metric đã bỏ prefix matching và
pilot chặn trộn phiên bản config/artifact trước khi mở index.

Ba DEFINED_IN sai bị bác có evidence/lý do trong
`data/graph_extraction/review-correction-v4-2.json`; không tự tạo cạnh thay thế.
Graph có 4 full isolate, 213 semantic isolate. Full isolate mới là khái niệm chương
trình liên kết do đối tác nước ngoài cấp bằng: vẫn giữ entity/evidence/mapping ở
trạng thái RETRIEVAL_ONLY vì nguồn chỉ liệt kê, không định nghĩa. Redirect v4.1
giữ nguyên do không thay danh tính entity.

Development manifest v1.1 chỉ rebind Tree; bộ 22 câu/nhãn không đổi, trong đó 16
câu grounded dùng cho pilot. Recall@5 mới: Standard 0,7708; Hierarchical 1,0000.
Đây không phải held-out benchmark hoặc chất lượng câu trả lời cuối. R2 lock v2
cũ là lịch sử, không xác nhận implementation sửa lỗi hiện tại; chưa có phê duyệt
R2 mới và chưa bắt đầu xây gold benchmark trong đợt sửa này.

Verification: 313 tests passed; Ruff/Mypy đạt. Chưa có full visual PDF audit hoặc
full human semantic Graph audit. Các phần trạng thái v4/v4.1 bên dưới mô tả lịch sử.

## Đã khóa

- Đề tài: hệ thống truy vấn quy chế đào tạo đại học dựa trên RAG thích ứng.
- Corpus: đúng ba logical document 3079/2010, 5115/2014 và 3626/2022.
- Kiến trúc đích: Clarification, Standard RAG, Hierarchical Legal Tree–Graph RAG,
  General LLM, grounded answer và citation/applicability verifier.
- Nhánh nghiên cứu QLoRA: Qwen 2B/4B (ADR-0020); deadline cả sản phẩm và báo cáo
  là 20/11/2026. Lịch điều chỉnh trong `tasks/plan.md` là đề xuất chờ xác nhận.
- Tree theo ADR-0003 chỉ lưu `CONTAINS` và có `DOCUMENT_PART`. Ontology Graph v2
  theo ADR-0013 vẫn giữ bốn entity, bổ sung relation thứ sáu `REGULATES`, tách
  structural/semantic/grounding layer, canonical redirect và `RETRIEVAL_ONLY`.
- Theo ADR-0004, Qwen text LLM được dùng sau deterministic validation để phát hiện
  ca Tree đáng ngờ; LLM không sửa node và không thay human-review gate.
- Theo ADR-0006, audit được phép đổi model khi resume nhưng phải giữ model thật của
  từng node/failure và danh sách model của toàn batch.
- Theo ADR-0005, chỉ evaluation schema và development set 20–30 câu đi trước
  retrieval; benchmark test khoảng 150 câu được biên soạn/khóa sau checkpoint R2.
- Theo ADR-0007, toàn bộ candidate entity và relation phải do LLM sinh; rule chỉ
  validate/normalize output và không được tự tạo candidate.
- Theo ADR-0008, Standard RAG v1 dùng chunk cấp Điều đã aggregate descendants,
  multilingual MiniLM + `Qdrant/bm25` và weighted RRF dense 1/lexical 10.
- Theo ADR-0009, T25–T26 dùng `DeepSeek-V4-Flash` qua endpoint FPT Marketplace đã
  khóa; request non-streaming/bounded và mọi output phải qua grounding validator.
- Theo ADR-0010, relation có hướng/endpoint cố định, T26 dùng một Điều/context với
  catalog tham chiếu trong cùng logical document và ngân sách 16.384 output token.
- Theo ADR-0011, LLM vòng hai chỉ tạo review proposal; final decision/override phải
  được reviewer proxy xác nhận và khóa hash. Chỉ candidate `APPROVED` có evidence và
  endpoint hợp lệ được publish vào clean graph.
- Theo ADR-0016, Graph v4 final phải đóng ownership cho mọi `PROVISION`; isolate
  hợp lệ được giữ `JUSTIFIED_RETRIEVAL_ONLY`, còn document-coverage policy chỉ
  kích hoạt cho câu hỏi nêu rõ ít nhất hai năm thuộc corpus.

## Đã triển khai

- Package `packages/data_pipeline` có inventory allowlist, phân loại trang,
  extraction/routing, VLM client/batch có validation và ghép Markdown.
- CLI `uv run edu-law data ...` gọi package thay vì script rời.
- Kết quả hiện có tại `data/interim_markdown/` được giữ nguyên và không track Git.
- Report hiện tại đánh dấu đủ ba document/158 trang là `complete`, không còn
  `PENDING_VLM`, `FAILED` hay trang cần review.
- T05 đã có clean-data schema Pydantic cho stable node identity, hierarchy,
  source/normalized text và provenance canonical; golden fixture bao phủ
  `PDF_TEXT`, `QWEN_VL`, `SUPPORT_TEXT` cùng mapping scan/text 3626.
- T05A đã có contract/context, Qwen JSON-mode adapter và evidence validator cho
  suspicious finding. Unit test dùng HTTP mock; live audit ghi provenance thật cho
  `qwen3.7-max`, `qwen3.7-plus`, `qwen3.6-plus`, `qwen3.6-max-preview` và
  `qwen3.5-plus`.
- T06–T09 đã được đối chiếu trên artifact thật: inventory có đúng ba canonical và
  một support representation; 158/158 trang có route/reason, gồm 55 `PDF_TEXT`,
  52 `SUPPORT_TEXT` và 51 `QWEN_VL`; ba document đều `complete`.
- T10–T11 đã có normalization idempotent, parser cấu trúc pháp lý, stable ID và
  deterministic Tree validator. Candidate có 1.513 node thuộc đúng ba document;
  report validation đạt và stable rerun cho cùng SHA-256. Parser loại footer hành
  chính và hỗ trợ annotation `TREE_SCOPE` đã review cho đoạn không đánh số. 19
  annotation được khóa bằng SHA-256 allowlist trong front matter; parser từ chối
  annotation không được duyệt để output PDF/VLM không thể điều khiển cấu trúc Tree.
- T12 đã có workflow/CLI cho manifest audit, batch Qwen có thể chạy tiếp, human
  review gắn hash và publisher xác định. Manifest offline trên dữ liệu thật bao phủ
  1.513/1.513 node và chọn 80 node bắt buộc review. Prompt v6 dùng non-thinking,
  `subjectNodeId`, một repair retry và target order SHA-256 để lấy mẫu trải đều.
- Lượt review đã sửa ba nhóm lỗi có bằng chứng canonical: footer/chữ ký lọt
  vào node pháp lý; điểm `d)` thứ hai của 5115/2014 thực tế là `đ)`; và đoạn
  nối trang Điều 35 bị VLM lặp/suy diễn. 19 annotation phạm vi được thêm để
  citation không gắn quy định chung vào điểm cuối.
- Audit cuối bao phủ 1.513/1.513 target: tái dùng 1.371 report Qwen chỉ cho
  context không đổi; 136 context bị vô hiệu hóa sau hiệu đính và 6 output model
  không hợp lệ được chuyển thành failure bắt buộc review. Không tạo kết quả
  LLM giả khi API trả HTTP 403 do hết quota.
- `human-review.json` ghi minh bạch reviewer được người dùng ủy quyền, đã xử lý
  311 node review và 132 finding review. Clean Tree đã publish tại
  `data/processed/clean-tree.json`; quality report `PASSED` tại
  `data/reports/clean-tree-quality.json` với đúng ba document/1.513 node.
- Quality gate toàn repo: 320 test, Ruff và mypy toàn bộ ba package đều đạt ngày
  2026-08-30. Pytest
  phải dùng basetemp dưới `repo/tmp` để các test allowlist artifact T25–T26 chạy
  đúng ranh giới an toàn.
- T19 đã có package `rag_engine` và contract bất biến `RetrievalRequest`,
  `Evidence`, retrieval trace, `Retriever`; fake Standard/Hierarchical dùng chung
  interface và không làm lộ backend index.
- T13–T14 đã có package `eval_harness`, schema/leakage validator và development
  set 22 câu tại `data/benchmarks/development-v1.jsonl`; manifest khóa hash dữ
  liệu và Clean Tree, không phải benchmark test 150 câu.
- T20 pilot đã so sánh 10 biến thể trên 16 grounded development case. Cấu hình
  được chọn đạt Recall@5 0,7708; token-overlap reranker không cải thiện nên không
  được đưa vào baseline.
- T21–T23 đã có Qdrant local index builder/CLI idempotent, Standard Retriever
  dense+lexical weighted RRF và Source Resolver khóa canonical path. Index thật có
  164 Điều thuộc đúng ba document; direct report đạt Recall@5 0,7708, MRR 0,4885,
  median latency 93,98 ms và lấy được evidence đúng cho 13/16 grounded case.
- T24 đã có graph schema/JSON serializer nạp được NetworkX `MultiDiGraph`. Contract
  giới hạn đúng bốn entity/năm relation, yêu cầu evidence/model/prompt/review và
  chỉ cho phép extraction method `LLM`; fixture chỉ dùng kiểm thử, chưa phải graph
  trích xuất từ corpus.
- T25 đã có provider adapter FPT/DeepSeek, typed settings/errors, prompt JSON-only,
  entity grounding validator và full runner có checkpoint/retry. Live extraction v3
  ngày 2026-08-24 hoàn tất 167/167 context, 0 failure. Artifact hợp nhất có 1.033
  occurrence và 860 candidate duy nhất; 1.034/1.034 evidence đều tồn tại và nguyên
  văn trong clean Tree, đủ cả 167 source context, hash report khớp và mọi candidate
  vẫn là `LLM`/`UNREVIEWED`.
- Review mẫu có chủ đích bao phủ toàn bộ 3 `DOCUMENT` và 8 `COHORT_PERIOD`: ba
  document hợp lệ; bốn cohort theo QH2010/QH2014/khóa tuyển sinh 2022/2024 hợp lệ;
  bốn false positive là khái niệm “khóa học/khóa tuyển sinh” chung và sinh viên năm
  thứ hai/thứ ba. Kết quả này xác nhận review gate là bắt buộc; artifact extraction
  không bị sửa hoặc tự động phê duyệt.
- T26 đã có prompt/policy năm relation, batch/smoke/full runner có checkpoint/retry,
  mã lỗi chẩn đoán an toàn và bước hợp nhất offline. Live extraction v5 hoàn tất
  167/167 context, 0 failure; 923 occurrence hợp nhất thành 911 candidate duy nhất,
  gồm 622 `MAPPED_TO`, 215 `DEFINED_IN`, 62 `REFERS_TO`, 10 `APPLIES_TO` và 2
  `SUPERSEDES`. Toàn bộ candidate giữ `LLM`/`UNREVIEWED`.
- Review T26 phân tầng 39 relation (ba mẫu/mỗi document cho `MAPPED_TO`,
  `DEFINED_IN`, `REFERS_TO` và toàn bộ `APPLIES_TO`/`SUPERSEDES`) chấp nhận 35,
  loại 4 false positive. Kết quả lưu tại
  `data/graph_extraction/relation-review-sample-v5.json`; review gate đầy đủ vẫn bắt
  buộc trước graph retrieval.
- T27 đã có review runner batch/checkpoint/retry, exact-coverage gate, override set
  hash-bound, entity–tree mapper và clean graph builder xác định. Proposal v3 hoàn
  tất 104/104 batch, 0 failure và phủ đủ 1.771 candidate. Review cuối có 66 hiệu
  chỉnh minh bạch của `codex-human-review-proxy`, chấp nhận 854/860 entity và
  869/911 relation; 6 entity cùng 42 relation bị giữ trong unresolved report.
- `data/processed/clean-graph.json` có 854 node/869 edge, đúng ba `DOCUMENT`, mọi
  item đều `APPROVED`, không có dangling endpoint và nạp được bằng NetworkX.
  `entity-tree-mapping.json`, unresolved report và build manifest đã được xuất;
  rebuild giữ nguyên byte/hash. Candidate artifact và clean Tree vẫn giữ trạng thái
  nguồn riêng, nên `reviewStatus: UNREVIEWED` trong `clean-tree.json` không phải lỗi
  của graph review.
- T28 đã có `GraphTraverser`, typed config/result/trace và repository-safe loader.
  Traversal BFS xác định chỉ dùng entity/relation `APPROVED` trong allowlist, không
  lặp cycle, mặc định 1 hop và hard-cap 2 hop/20 node tính cả seed. Trace giữ cạnh,
  hướng, hop và supporting tree node; fan-out bị cắt báo `NODE_LIMIT`. Fixture đối
  kháng và smoke trên clean graph thật đều đạt, không gọi LLM API.
- T29 đã có `TreeExpander` và `HierarchicalRetriever`. Bốn tree operator có giới
  hạn; reference chỉ resolve qua `REFERS_TO` đã duyệt. Typed entity resolution giữ
  alias/rule provenance, graph/tree được ánh xạ về article aggregate, hợp nhất với
  Standard bằng weighted RRF + token-overlap rồi sắp context theo cấu trúc. Mọi
  graph/tree trace giữ bound/truncation; child/parent chiếu về article nguồn không
  được tự cộng điểm.
- T30 và Checkpoint R2 đã đạt. Paired pilot trên 16 grounded development case đạt
  Recall@5 Standard/Hierarchical `0,7708/1,0000`, relevance MRR
  `0,4885/0,7417`, cứu 5 ca và không regression. Runner từ chối split benchmark,
  hai lần chạy giữ result signature `290522e6cd3d1af4f81b6698a94ff2332aef4b303d00fce5a11319e1c9983072`.
  Review mẫu proxy được lưu tại `docs/status/r2-pilot-review.md`; cấu hình/hash khóa
  tại `configs/retrieval/r2-lock-v1.json` theo ADR-0012.
- Chẩn đoán hậu R2 có lệnh offline `uv run edu-law-rag visualize-graph`. Clean graph
  đầy đủ có 112 weak component nhưng đúng một giant component 743/854 node
  (`87,0%`) và 111 node cô lập; 106/111 node cô lập là `LEGAL_CONCEPT`. Khi bỏ
  cạnh cấu trúc `MAPPED_TO`, giant component giảm còn 28 node (`3,3%`), cho thấy
  graph hội tụ mạnh về cấu trúc tài liệu nhưng quan hệ ngữ nghĩa liên khái niệm còn
  thưa. Artifact xem tương tác và báo cáo nằm trong `data/reports/` và không thay
  đổi graph/config đã khóa tại R2.
- Checkpoint GQ0 đã được người thực hiện duyệt ngày 27/08/2026. T30A có lệnh offline
  `uv run edu-law-rag audit-graph-quality` và report hash-bound
  `data/reports/processed-artifact-quality-v1.json`. Baseline đạt `PASS`: Tree 1.513
  node/0 isolate; Graph 854 entity/869 relation, 111 full isolate, 565 semantic
  isolate, 454 structural-only; mapping và manifest đều nhất quán; 248 alias phrase
  collision ảnh hưởng 468 entity. Hai lần chạy giữ nguyên SHA-256
  `dd5eaddadfb46cca83f37882cb933a574792cba18c965dee48349364bc0d5f97`.
- T30B đã ghi ADR-0013 và Specification v0.10.0, thêm contract `REGULATES`
  (`PROVISION → LEGAL_CONCEPT`), relation layer, virtual `SUPPORTED_BY` và trạng thái
  tham gia `SEMANTIC_CONNECTED`/`RETRIEVAL_ONLY`. Pipeline extraction v1 vẫn dùng
  allowlist năm relation riêng để artifact lịch sử tiếp tục nạp/tái lập được.
- T30C đã tạo manifest xác định 253 identity case từ Clean Graph v1: đúng 248
  phrase collision, 2 exact-canonical duplicate và 5 near-duplicate. LLM proposal
  `entity-resolution-v6` hoàn tất 64/64 batch, 0 failure sau checkpoint/retry và phủ
  chính xác 253/253 case. Proposal có 18 merge group, 484 alias suppression và một
  nguồn redirect bị đề xuất tới hai canonical ID; artifact này được giữ nguyên làm
  proposal và đã qua reconciliation/final review ở T30D.
- T30D đã khóa final review 253/253 case bằng override có hash/evidence. Hai nhóm
  redirect xung đột được quy về canonical nhất quán; ba merge quá rộng được đổi
  thành keep-separate/suppress-alias; ba document mention bị gán nhầm `PROVISION`
  bị reject. Artifact `canonical-entities-v2.json` có 839 entity, 12 redirect gộp
  evidence và 5 phrase mơ hồ khác loại được khai báo tường minh. Resolver không cắt
  một nhóm mơ hồ chỉ theo `limit`/entity ID. Rebuild giữ nguyên SHA-256 của final
  review/canonical/redirect lần lượt là `16239695…`, `6e6f81cf…`, `f1592eff…`.
- T30E đã hoàn tất live full run v6: smoke đạt 5/5, full report đạt 167/167 context
  và 0 failure sau checkpoint/retry. Retry runner cô lập lỗi request theo context
  nhưng vẫn dừng khi rate-limit. Hợp nhất xác định 1.192 occurrence thành 1.183
  candidate, gồm 621 `MAPPED_TO`, 91 `DEFINED_IN`, 53 `REFERS_TO`, 5 `APPLIES_TO`,
  2 `SUPERSEDES` và 411 `REGULATES`; 0 self-loop, 0 dangling endpoint và 0 evidence
  sai/thiếu.
- T30F và Checkpoint GQ2 đã hoàn tất. Second-pass review đạt 79/79 batch, 0 failure
  sau retry; reviewer proxy khóa 35 override và loại 12 relation. Precision review
  `REGULATES` phân tầng đạt 60/60 = 100% (gate 95%). Clean Graph v2 có 839 entity,
  1.171 relation, trong đó 400 `REGULATES`; 514 entity `SEMANTIC_CONNECTED`, 325
  `RETRIEVAL_ONLY`, 12 `MERGED`, 3 `REJECTED`. Graph/mapping có 0 dangling,
  0 self-loop, coverage 100%; audit PASS và rebuild deterministic. Clean Tree vẫn
  1.513 node, ba component, 0 isolate và giữ SHA-256 `81f58a9d…`.
- Coverage repair theo ADR-0014 đã hoàn tất: full run đạt 30/30 context, 0 failure,
  gồm 10 `PROPOSED_RELATION`, 18 `NO_VALID_RELATION`, 2 `ENTITY_REVIEW`. LLM
  second-pass duyệt 8/11 relation và bác 3; publisher additive tạo Clean Graph v3
  với 839 entity/1.179 relation và ownership đúng 624/624 `PROVISION`. Audit
  Tree/Graph/mapping/manifest v3 đạt `PASS`; full isolate giảm 22→17, component hai
  node không còn, giant component đạt 822/839 (98,0%).
- T30H đã hoàn tất trên Graph v3. HTML self-contained có ba lớp `FULL`, `SEMANTIC`,
  `GROUNDING`, hiển thị participation/redirect/Tree provenance. Semantic view có
  555 cạnh, 320 isolate; Grounding có 2.352 node và 2.534 cạnh ảo nhưng các cạnh
  `PARENT_OF`/`SUPPORTED_BY` không đi vào clean graph, traversal hoặc semantic
  metric. Chrome headless mở trang, tìm đủ ba ví dụ task và không có console lỗi.
- T30J đã hoàn tất contract/batch Entity Extraction v4 theo ADR-0015. Hai pass
  `PROVISION`/`CONCEPT` tạo 406 context và bắt buộc disposition cho đủ 1.475 target
  ở mỗi pass; không còn trần tám entity/Điều. Smoke cân bằng ba văn bản đạt 6/6
  sau retry. Batch 24 target bị loại vì cùng context lặp HTTP 524; batch 16 bị
  loại vì full pilot có 8/43 context lỗi. Cấu hình khóa 12 target/context, 32.768
  output token, concurrency 4. Full run T30K đạt 406/406 và 0 failure sau retry
  cùng split repair chọn lọc 6→3→1 target; không có candidate nào do rule sinh.
  Hợp nhất 1.058 occurrence thành 945 candidate và đủ 2.950 disposition. ID
  `PROVISION` đã được scope bằng evidence node sau khi phát hiện 10 collision do
  cùng tên khác node/văn bản. Semantic review đạt 48/48 batch, 0 failure, phủ
  945/945 (942 approve, 3 reject) và đã được final bằng reviewer proxy. Review
  disposition tiếp theo khóa đủ 20/20 ca còn mở: 11 `COVERED_BY_ENTITY`, 9
  `NO_ENTITY_REQUIRED`, 0 `REEXTRACTION_REQUIRED`. Catalog identity cuối giữ
  823/839 entity v2, retire 16 và hợp nhất thành source 1.694 entity. DeepSeek
  identity review đạt 241/241 case; 235 case được tái sử dụng chỉ khi payload case
  trùng tuyệt đối và 6 case gọi live. Final review dùng 8 override có evidence để
  phá redirect cycle và publish `canonical-entities-v4.json` gồm 1.667 entity cùng
  `entity-redirects-v4.json` gồm 27 redirect. Rebuild lặp lại cho cùng byte/hash và
  `unresolvedDispositionCount = 0`; T30K hoàn tất.
- T30L đã hoàn tất. Relation v4 đạt 405/405 context, 0 failure và hợp nhất 2.406
  candidate; second-pass review duyệt 2.388, bác 18. Precision sample phân tầng
  đạt 60/60 = 100%; build Graph/Mapping v4 lặp lại giữ cùng byte/hash.
- T30M đã hoàn tất selective isolate audit. Trong 399 case, final review phân loại
  178 `MISSED_RELATION` và 221 `JUSTIFIED_RETRIEVAL_ONLY`; không còn isolate chưa
  phân loại hoặc endpoint thiếu. Repair publish thêm 178 semantic relation.
- Quality gate sau repair phát hiện 10 `PROVISION` mới thiếu ownership. Mười context
  được gửi DeepSeek-V4-Flash, review vòng hai duyệt 10/10 `MAPPED_TO`; publisher
  final kiểm lại đúng 1.250/1.250 provision thuộc một document cùng nguồn.
- Graph v4 final tại `data/processed/clean-graph-v4-final.json` có 1.667 entity và
  2.576 relation; mapping final đồng bộ. Quality report `PASS`: Clean Tree 1.513
  node/0 isolate, Graph còn 7 full isolate và 213 semantic isolate, trong đó 206
  structural-only. Bảy full isolate đều là `LEGAL_CONCEPT` đã được final
  `JUSTIFIED_RETRIEVAL_ONLY`, không bị ép nối bằng cạnh yếu.
- Topology v4 có 8 component, giant component 99,58% và kết luận `CONVERGENT`.
  HTML self-contained nằm tại `data/reports/clean-graph-v4-visualization.html`.
- T30G/T30I đã hoàn tất trên Graph v4 final. Hai pilot độc lập giữ result signature
  `66d102df…`; Hierarchical Recall@5 đạt `1,0000`, MRR `0,6406`, cứu 5 case Standard
  bỏ lỡ và không regression top-5. So với R2-v1, Recall@5 không đổi; MRR giảm
  `0,1010` đã được giải thích do catalog giàu hơn đưa thêm evidence hợp lệ lên
  trước required node, không phải mất evidence khỏi top-5.
- `configs/retrieval/r2-lock-v2.json` đã khóa kỹ thuật Tree, development set,
  index, Graph/Mapping final, redirect, audit, report, config và implementation.
  Trạng thái là `READY_FOR_USER_APPROVAL`; chưa được coi là người thực hiện đã duyệt.
- T30N đã hoàn tất theo ADR-0017. Batch hash-bound gửi đúng 2 ca relation repair tới
  DeepSeek-V4-Flash; extraction đạt 2/2, second-pass review duyệt `REGULATES` cho
  “Tín chỉ không đạt” và bác `DEFINED_IN` cho “hình thức đào tạo”. Quyết định bị bác
  không được ép publish.
- Cleanup plan phủ đúng 7/7 full isolate của Graph v4 final: giữ 3 retrieval-only,
  gộp “hình thức chính quy” vào “Đào tạo chính quy”, retire 2 cụm mô tả và thêm 1
  relation đã duyệt. Graph v4.1 tại `data/processed/clean-graph-v4-1.json` có 1.664
  entity/2.577 relation; mapping và redirect v4.1 đồng bộ.
- Quality v4.1 `PASS`: Tree 1.513 node/0 isolate, ownership 1.250/1.250 `PROVISION`,
  3 full isolate và 209 semantic isolate (206 structural-only). Topology `CONVERGENT`,
  giant component 99,82%; HTML tại `data/reports/clean-graph-v4-1-visualization.html`.
- Hai paired pilot v4.1 trước refactor giữ cùng signature `528e1d59…`, Recall@5 `1,0000`, MRR
  `0,6406`, không regression so với v4. R2 lock đã trỏ tới đầy đủ artifact v4.1 và
  đang chờ người thực hiện phê duyệt.
- T56 đã hoàn tất theo ADR-0018. `rag_engine` được tổ chức theo `providers`,
  `retrieval`, `graph` và `cli`; Graph tách tiếp entity/relation/review/publication/
  quality, còn test phản chiếu cùng capability. Entity v1, relation context v1 và
  graph publisher v1–v3 đã bị loại khỏi code; Graph v4/v4.1 là implementation
  canonical. CLI giữ entry point cũ nhưng `main.py` chỉ còn wiring, command
  registration/dispatch nằm trong module capability. Toàn repo đạt 297 test, Ruff
  và mypy. SHA-256 Clean Tree, Graph v4.1, mapping và redirect giữ nguyên.
- Paired pilot được chạy lại hai lần sau refactor và cùng result signature
  `7a200d02…`; Recall@5 `0,7708/1,0000`, MRR `0,4885/0,6406`, 0 regression so với
  v4. `r2-lock-v2.json` đã cập nhật implementation/report/comparison/review hash,
  vẫn giữ `READY_FOR_USER_APPROVAL` và không mở benchmark gate.

## Chưa triển khai

- Adaptive workflow, answer generator và citation verifier.
- Benchmark khoảng 150 câu, QLoRA, API và web demo.

Không tạo placeholder cho các phần này. Specification mô tả thiết kế đích;
`tasks/todo.md` quyết định thứ tự triển khai.

## Bước tiếp theo

T30A–T30N/R2-v2 là checkpoint kỹ thuật lịch sử cho Graph v4.1. Sau F01–F05,
baseline hiện hành là Tree v1.1/Graph v4.2; lock v2 không tự chứng nhận bộ mới.
Cần audit nguồn có giới hạn, khóa lại artifact/config/index/implementation và xin
phê duyệt R2 cho bộ hiện hành trước T15–T18. T57 chỉ là gate kỹ thuật, không tạo
metric/gold riêng cho Tầng 1. Bắt đầu contract T58/T58A rồi chốt protocol T59;
chi tiết ở `tasks/todo.md`, chưa triển khai và chưa tự mở benchmark gate.

Có thể phát triển workflow, chuẩn bị SFT/pilot và viết chương phương pháp trên
development set trong khi chờ benchmark. Benchmark chỉ dùng đánh giá cuối;
không dùng output test để tune retrieval, graph, router, prompt hoặc SFT.

## Cập nhật embedding ngày 25/09/2026

- ADR-0038 thống nhất `bqbbao6/vietnamese-legal-embedding` revision
  `8c751e8ca9395c98ad06d5afaed6281b73e29f9f`, 768 chiều, L2-normalized.
- Query dùng `query: `; corpus và entity representation dùng `passage: `.
- Runtime chính đã chuyển sang `configs/retrieval/standard-v1-2.yaml`; index Qdrant
  mới có 164 Article point và đã qua truy vấn smoke.
- Gradient ER model smoke mới đạt với embedding 768 chiều và reranker cũ. Graph v5
  đã publish trước migration vẫn là artifact lịch sử dùng model ghi trong ADR-0023.
- Standard baseline đã dựng lại 512 vector; Hybrid đã dựng lại BM25 trên đúng 512
  chunk khóa (`eb4da80a…`) và tái sử dụng dense index đó. KG-RAG baseline không dùng
  embedding.
- Paired development 16 case chạy lặp hai lần có cùng result signature
  `7b7a39ee…`: Standard Recall@5 `0,7917`, Hierarchical Recall@5 `1,0000`. Report
  nằm tại `data/reports/hierarchical-rag-pilot-v4-2-embedding-v1-2.json` và bản
  repeat; đây là development, không phải gold benchmark cuối.
- Kết quả retrieval cũ không đại diện cho cấu hình v1.2; cần chạy lại benchmark đã
  khóa trước khi dùng số liệu trong báo cáo cuối.

## Development quality check 40 câu ngày 25/09/2026

- Đã lấy mẫu phân tầng bằng seed `20260925` từ 200 candidate chưa duyệt: 12 direct,
  12 synthesis/comparison, 12 scenario/calculation, 2 clarification và 2
  insufficient-evidence. Manifest giữ SHA-256 nguồn/mẫu và không đổi trạng thái
  `CANDIDATE_UNREVIEWED`.
- Adaptive workflow hiện hành đã chạy đủ 40/40 câu và checkpoint từng case trong
  `tmp/development-quality-check-40-seed-20260925/`. Đây là diagnostic development,
  không phải benchmark cuối và không mở gate T58/T59/T59A.
- Trên 36 câu grounded: Recall@5 `0,5926`, MRR@5 `0,6736`; Context Precision@5
  `INCOMPLETE` vì chưa có relevance label cho context ngoài gold.
- Judge `deepseek-flash`, `temperature=0`, chấm `POST_VERIFIER` hoàn tất 36/36 ca
  eligible: Citation/Reasoning/Conclusion Accuracy `0,6667/0,7778/0,7778`, Strict
  3/3 Pass `0,6667`. Bảy grounded case không có answer được chấm 0; không còn
  `EVALUATION_FAILED`.
- Policy judge là `FINAL_TOP5_PLUS_ALL_CITED_EVIDENCE`: final top-5 cộng toàn bộ
  evidence được answer trích dẫn. Policy được áp dụng lại cho toàn bộ 29 answer để
  tránh trộn cách chấm sau khi full context vượt giới hạn 100.000 ký tự.
- Breakdown Recall@5: direct `0,7500`, synthesis/comparison `0,2778`,
  scenario/calculation `0,7500`. Hai clarification đều trả answer thay vì hỏi thêm;
  insufficient-evidence đúng 1/2. Behavior match chỉ là diagnostic `30/40`, không
  bổ sung metric nghiên cứu ngoài phạm vi Tầng 2/3 đã chốt.
