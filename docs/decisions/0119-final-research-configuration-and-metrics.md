# ADR-0119: Cấu hình nghiên cứu cuối, app dùng đúng cấu hình đã đo, và chỉ số báo cáo (T164-R/T164-F)

Trạng thái: ACCEPTED (user 31/10, 05/11, 06/11 và 07/11/2026). Thay phần "cấu hình mặc định của app" của ADR-0113 và bổ
sung ADR-0117 (retrieval chỉ báo recall). Không đổi kiến trúc Adaptive của ADR-0114/0115, benchmark cuối của ADR-0118 hay
judge hiện hành. Task: T164-R (O2, O3) và T164-F trong `tasks/todo.md`.

**13/11/2026:** các mục về benchmark cuối `final-candidate-10` và baseline cuối đã được [ADR-0121](0121-capability-benchmark-and-final-baselines.md)
thay: benchmark cuối là capability-v1; baseline là ép nhánh Hybrid, ép nhánh Hierarchical, LightRAG, RAPTOR; bỏ HybridRAG-only độc lập.

**09/11/2026:** phần router của mục 1 và mục 6 đã được [ADR-0120](0120-retrieval-reading-router-v10-1.md) thay: profile phục vụ dùng router
V10.1; cấu hình router V7 giữ tên `RESEARCH_PROFILE_V7_ENVIRONMENT` để tái lập số đo. Các phần khác của ADR này vẫn hiện hành.

## Bối cảnh

- Từ 28/10 mọi số T164-R đo bằng harness `edu_law_eval.t164_q4_answers --retrieval r3`, arm `DEEP_24KB`, trên v2.3 (bộ
  tối ưu). App phục vụ vẫn chạy profile ADR-0113 (router V4, BookRAG `PAPER_V1`, Plan-and-Solve, không cắt context, không
  r3) nên ảnh/demo app không phải hệ thống được báo cáo. Harness còn ép mọi câu DEEP, app thì chọn FAST cho câu đơn giản.
- Thí nghiệm đã đo trên v2.3 (một lượt, route gold, retrieval r3 phát lại):
  - 24 KB thay 36 KB và bỏ khối Graph v3 trong prompt trả lời: r2 0,853 → 0,873 (strict).
  - Self-consistency 3 bản nháp trên 137 câu gold Hierarchical: 0,839 → 0,869 (8/4, p=0,39); R3 0,724 → 0,897 (5/0).
  - O2 (05–06/11): chỉ giữ unit chứa gold → Overall 0,929 → 0,938 (strict 10/6, p=0,45), nhỏ hơn nhiễu do xáo thứ tự
    (lật 11,9% câu so với 6,8%).
  - O3 (06/11): bỏ mọi unit chứa gold → 157/160 câu trước đó đúng không còn đúng hoàn toàn (98,1%); 3 câu còn đúng do căn
    cứ thay thế chưa khai báo (2) hoặc judge dễ dãi (1).
- Verifier số học chặn nhầm "39,1 / 12 = 3,26" (bench-288) dù nguồn được trích quy định làm tròn 2 chữ số thập phân.

## Quyết định

1. **Cấu hình nghiên cứu cuối** = `RESEARCH_PROFILE_ENVIRONMENT` trong `edu_law_rag.workflow.runtime`: router V7;
   `GRAPH_NATIVE_V1` (Link + Tree + Graph v3 walk `ANCHORS_COMPACT_V2`, gói `ANCHORED_V1`, Qwen chọn tập căn cứ `QWEN_V2`);
   năm release `*-curated-r3-20261030`; Hybrid `FAMILY_V1`; đơn vị `ARTICLE_MERGE_V1`; context trả lời 24 KB
   (`ADAPTIVE_ANSWER_CONTEXT_BYTES=24000`); prompt trả lời mặc định, không khối Graph v3 (`ADAPTIVE_BOOKRAG_ANSWER_PROFILE=
   LEGACY`, `ADAPTIVE_RELATION_MAP=OFF`, Plan-and-Solve/ICL OFF); thinking DEEP cho mọi câu có căn cứ
   (`ADAPTIVE_REASONING_MODE=DEEP`); **self-consistency `USC_K3_V1` chỉ trên nhánh Hierarchical**
   (`ADAPTIVE_SELF_CONSISTENCY_ROUTES=HIERARCHICAL_RAG`). Test harness khẳng định profile này bằng đúng r3 + `DEEP_24KB`
   cộng ba flag trên.
2. **App phục vụ dùng đúng profile này** (`deployment_environment`, `BEST_PROFILE_ENVIRONMENT` là bí danh). Biến môi trường
   vẫn ghi đè được; khi đó API ghi cảnh báo nêu tên key (không nêu giá trị). Profile ADR-0113 giữ tên
   `ADR_0113_PROFILE_ENVIRONMENT` cho harness T163 để tái lập receipt cũ.
3. **Verifier số học:** lỗi định dạng phép tính không chặn câu trả lời; tính sai (`CALCULATION_MISMATCH`) vẫn chặn. Kết
   quả viết bằng "=" nhưng là giá trị làm tròn được chấp nhận khi câu hỏi hoặc nguồn được trích có quy tắc làm tròn đúng
   số chữ số đó và giá trị bằng làm tròn half-up; trường hợp đúng nửa vẫn cần quy tắc half-up.
4. **Chỉ số câu trả lời:** Overall = trung bình ba tiêu chí citation/reasoning/conclusion (0/1) là chỉ số chính cho
   Adaptive và mọi baseline; strict (cả ba đạt) và từng tiêu chí là chỉ số phụ. Judge giữ thang 0/1.
5. **Retrieval:** giữ Macro Recall@k và allFound (ADR-0117); không báo precision/F1 trong khóa luận; không thêm reranker
   hay bộ lọc phần thừa. Lý do có số đo: O2 cho thấy trần lợi ích của lọc hoàn hảo dưới mức nhiễu; O3 cho thấy gold là
   tập căn cứ cần thiết, nên recall là điều kiện còn precision theo gold tối thiểu chỉ là cận dưới.
6. **Phạm vi đóng băng:** không tinh chỉnh router V7 thêm; dữ liệu r3 giữ nguyên. Hạn chế đã biết ghi vào khóa luận:
   R2/R3/R5 còn yếu; router gửi 39% câu gold Hierarchical sang Hybrid; 29 alias và 16 chủ thể chờ duyệt, 10 mục L5,
   11 cạnh cách ly; gold v2.3 có căn cứ thay thế chưa khai báo (bench-063, bench-114; không sửa v2.3).

## Hệ quả

- Ảnh giao diện mục 4.8 và demo chạy đúng hệ thống được báo cáo; chụp ảnh khi API không ghi cảnh báo profile.
- Số đo cũ giữ nguyên làm hồ sơ; arm `DEEP_24KB_SC3` (self-consistency cả hai nhánh) vẫn tái lập vì mặc định của flag
  phạm vi là `ALL`. Không chấm lại receipt nào.
- Độ trễ nhánh Hierarchical khoảng 55 giây/câu với self-consistency; chi phí bước trả lời khoảng 2,3 lần ở nhánh này.
- Quay về: đặt lại biến môi trường (ví dụ `ADAPTIVE_SELF_CONSISTENCY=OFF`) hoặc dùng `ADR_0113_PROFILE_ENVIRONMENT`;
  release r2 `*-curated-r2-20261028` vẫn còn.
- Bước kế: chạy toàn hệ thống với router thật trên v2.3 (300 câu, gồm 55 câu hành vi) bằng profile này, rồi user ghi nhận
  đóng băng và chạy benchmark cuối theo ADR-0118.

## Bổ sung 08/11/2026 (user)

- Tổng duyệt `FULL_SYSTEM` (07/11, router thật, 300 câu v2.3): câu có căn cứ Overall 0,916; câu hành vi 32/55 (ngoài phạm
  vi 19/20, hỏi lại 4/15, thiếu căn cứ 9/20). Gốc lỗi: router xếp chủ đề thi/kỷ luật thi/hai chương trình là ngoài phạm
  vi; chốt từ khóa đẩy câu hỏi về quy chế trường khác vào retrieval; Qwen viết "quy chế không quy định" thành câu trả lời
  có trích dẫn và áp quy định của đối tượng/tình huống khác.
- **Không hỏi lại** (`ADAPTIVE_CLARIFICATION_RESPONSE=OFF`); nhóm CLARIFICATION (15 câu) **không chấm** trên v2.3 và trên
  benchmark cuối (loại theo `caseType` khi chấm, không sửa dataset đã khóa).
- **Chốt phạm vi ở router** (`ADAPTIVE_SCOPE_GUARD=CORPUS_V1`) và **từ chối khi quy chế không quy định**
  (`ADAPTIVE_NOT_REGULATED=ABSTAIN_V1`) vào profile nghiên cứu. Hai thay đổi này tinh chỉnh trên 40 câu hành vi của v2.3;
  khóa luận ghi rõ điều đó.
- Chỉ số báo cáo thêm: tỷ lệ đúng hành vi trên câu ngoài phạm vi + thiếu căn cứ, và End-to-End = trung bình trên câu có
  căn cứ (Overall) và câu hành vi được chấm (0/1).

## Bổ sung 09/11/2026 (user): cách chấm câu hành vi

- ~~**Ngoài phạm vi:** câu đi đúng nhánh `GENERAL_LLM` được 1 điểm, không xét nội dung.~~ Thay bởi mục "Phạm vi đo" bên dưới.
- **Thiếu căn cứ:** LLM judge (`edu_law_eval.behavior_judge`, cùng DeepSeek temperature 0, prompt có hash) xét ý nghĩa tổng
  quát của phản hồi; nếu là "quy chế không quy định / chưa đủ căn cứ" thì 1 điểm, không xét phần giải thích đúng hay sai. Có
  kết luận cụ thể ở bất kỳ vế nào (được/không được, con số, thời hạn, thủ tục, hậu quả) thì 0. Lỗi hoặc câu từ chối chung thì 0,
  không gọi LLM. Số theo kiểu phản hồi (`behaviorMatched`) giữ làm số phụ.
- **End-to-End** = trung bình trên câu có căn cứ (Overall) và câu hành vi được chấm (0/1).
- Baseline: câu thiếu căn cứ dùng chung judge với Adaptive; không có câu trả lời thì 0.
- Không đổi prompt trả lời cho câu kiểu ANSWER kết luận sau hoặc lẫn ghi chú nội bộ (user 09/11): judge vẫn đọc được ý nghĩa.
- Câu từ chối do server mở đầu bằng kết luận cố định "Chưa đủ căn cứ trong ba quy chế…" rồi mới tới giải thích của Qwen.
- Benchmark cuối hiện hành là `final-candidate-10` (265 câu, không còn nhóm CLARIFICATION và OUT_OF_SCOPE; ADR-0118 mục 3): thay
  câu "loại theo `caseType` khi chấm" ở mục 08/11. Vì vậy quy tắc chấm ngoài phạm vi và `RefusalJudge` ở trên chỉ áp dụng cho số
  phát triển trên v2.3, không dùng trên benchmark cuối; câu hành vi ở đó chỉ còn 20 câu thiếu căn cứ, End-to-End tính trên 245 câu
  có căn cứ + 20 câu này. Cách chấm này chốt trước khi chạy benchmark cuối, không đổi sau khi thấy kết quả.

## Bổ sung 09/11/2026 (user): phạm vi đo trên v2.3

- **Bỏ nhóm ngoài phạm vi (20 câu) khỏi v2.3 đang dùng, không chấm.** Cùng với CLARIFICATION, phạm vi đo trên v2.3 còn 265 câu: 245 câu
  có căn cứ và 20 câu thiếu căn cứ. Thay mọi mục về chấm câu ngoài phạm vi ở trên, kể cả judge từ chối cho baseline (gỡ, chưa từng chạy).
- File `edu-law-benchmark-v2.3.json` giữ nguyên byte vì receipt lưu hash của nó; harness loại theo `caseType`
  (`behavior_judge.UNSCORED_CASE_TYPES`). Receipt và số đo cũ giữ nguyên làm hồ sơ.
- Nhánh `GENERAL_LLM` và `ADAPTIVE_SCOPE_GUARD` vẫn thuộc hệ thống (ADR-0114; scope guard mở lại câu có căn cứ bị từ chối nhầm). Khóa luận
  ghi rõ: hệ thống có từ chối câu ngoài phạm vi nhưng khả năng này không được đánh giá định lượng.
- End-to-End trên v2.3 = trung bình của 245 câu có căn cứ (Overall) và 20 câu thiếu căn cứ (0/1).
- Benchmark cuối đã cùng phạm vi: `final-candidate-10` (265 câu, không có CLARIFICATION và OUT_OF_SCOPE), khóa 08/11 (T168.11).
- Hạn chế router ở mục 6 trên, đo lại trên lượt `FULL_SYSTEM_V2`: 47/137 câu gold Hierarchical (34%) đi sang Hybrid; 8/108 câu gold Hybrid đi sang Hierarchical.
