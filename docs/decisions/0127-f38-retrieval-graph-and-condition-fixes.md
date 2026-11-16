# ADR-0127: Sửa truy xuất, graph và bước sinh sau phân tích ba hệ thống (F38)

Trạng thái: ACCEPTED để triển khai và đo (user 15/11/2026 duyệt F38.1–F38.5). Mọi thay đổi nằm sau flag, mặc định
OFF, ngoài profile phục vụ; chỉ promote khi đo trên dev đạt và chốt trên held-out test-v1. Sửa đổi một phần
[ADR-0115](0115-text-free-hierarchical-retrieval.md) (F38.2). Router, model, verifier, corpus giữ nguyên. Không
fine-tune (ADR-0097).

## Bối cảnh (F36/F37, 100 câu dev seed 20261114, judge ADR-0119)

- Bỏ T7/T8: Adaptive 0,804, ép Hybrid 0,796, ép Hierarchical 0,776. Hierarchical hơn ở T5A/T5C, kém ở T2/T3/T5B;
  recall căn cứ 0,897 so với Hybrid 0,948. Chạy lại cùng nhánh Hierarchical đổi điểm 18/53 câu (Hybrid 4/47).
- Nhánh Hierarchical (`GRAPH_NATIVE_V1`) không đọc văn bản nên mất căn cứ trùng chữ: ANCHOR rơi ở 093, 104, 106,
  124, 159, 177; T2 060/064 từ chối. Ở 7/9 câu đó, ANCHOR nằm trong 6 family đầu của Hybrid.
- Truy xuất tìm bằng nguyên văn câu hỏi: cụm "khóa tuyển sinh 20xx" đưa Điều 18.1 QC2010 (tuyển sinh, 5,2 KB)
  vào 10/10 câu khóa 2010 có cụm này (0/10 khi không có).
- Graph v3 (r3): cặp Điều ANCHOR→TARGET của T5B chỉ 11/30 có cạnh, T5C 11/24; phần thiếu đa số chưa từng được
  model đề xuất (T5B 14, T5C 9), vì lượt T163B chỉ cho model xem 180 ký tự đầu của family đích.
- 35/57 câu sai có đủ căn cứ: model 4B bỏ điều kiện bắt buộc đã trích, tự mâu thuẫn, kết luận không dứt khoát.

## Quyết định

1. **F38.1 `ADAPTIVE_RETRIEVAL_QUERY=OFF|APPLICABILITY_STRIPPED_V1`.** Retriever tìm bằng câu hỏi đã bỏ cụm
   khóa/năm tuyển sinh trùng năm đã xác định và tên quy chế khi phạm vi chỉ một văn bản
   (`RetrievalRequest.search_text`, không serialize). Áp cho cả hai nhánh, router digest và subquery của planner
   hint; structure/version/selector/sinh vẫn đọc câu gốc. 0 call.
2. **F38.2 `ADAPTIVE_HIER_TEXT_SEEDS=OFF|HYBRID_SEEDS_V1`** (sửa ADR-0115). 6 family đầu của xếp hạng Hybrid
   (dense + BM25 + RRF, cùng family index) vào plan `text_seeds`: đứng ngay sau 5 family đầu theo khái niệm và là
   điểm xuất phát của graph walk như Điều Qwen chọn. Nhánh vẫn không tự xếp hạng văn bản; graph/Tree quyết định
   phần còn lại. 0 call thêm.
3. **F38.3 dùng B4 của ADR-0125** (`ADAPTIVE_STRUCTURAL_PACKING=V1`), không thêm nhánh đóng gói mới. Phát lại
   offline: chèn câu dẫn Điều/Khoản +4/−2 (Adaptive 300), B4 +8/−2; B4 + câu dẫn không hơn B4.
4. **F38.4 cạnh graph đọc toàn văn hai phía** (`graph_v3_pairs`, CLI `rule-graph-v3-pairs[-plan]`). Code đề
   xuất cặp Điều cùng văn bản có chung khái niệm cụ thể của Legal Rule Graph v1 r3 (khái niệm ở ≤ 20 Điều, hằng số
   `GENERIC_ARTICLES` sẵn có; không dùng benchmark để chọn ngưỡng): 1.184 cặp, 260 call (1 Điều + ≤ 6 Điều đối tác
   mỗi call). DeepSeek gán LEADS_TO/REQUIRES/PARAMETER_OF/EXCEPTION_TO, code kiểm quote nguyên văn và id. Dòng
   ngân sách riêng (`PAIRS_CAP`), không dùng phần dư của dòng T163; = 0 tới khi user duyệt. Cạnh mới vào release
   graph v3 mới (r4) sau review, không sửa r3.
5. **F38.5 `ADAPTIVE_CONDITION_CHECK=OFF|PROMPT_V1`.** Khối "kiểm điều kiện trước khi kết luận" thêm vào system
   prompt của bộ sinh dùng chung (mọi nhánh, mọi lượt sinh/sửa): rà điều kiện/ngoại lệ/từ bắt buộc, kết luận theo
   quy định bắt buộc đã kích hoạt, trả lời thẳng câu có/không, không tự mâu thuẫn. 0 call thêm. Nối với
   `ADAPTIVE_CALCULATOR` (ADR-0126) khi đo.

## Đo và chuyển đổi

- Dev (100 câu seed 20261114): mỗi flag một arm so với lượt 14/11–15/11 cùng cấu hình; nhánh Hierarchical lặp ít
  nhất 2 lần vì nhiễu. Chỉ số: overall/strict theo năng lực, recall căn cứ, số câu lên/xuống, call, độ trễ.
- Graph r4: đo ép Hierarchical với r3 và r4 trên cùng câu; độ chính xác cạnh bằng mẫu review phân tầng theo nhãn.
- Promote theo gói đã đạt trên dev, chốt một lần trên test-v1 (ADR-0124). Bản ổn định hiện tại (V10.1A, r3, mọi flag
  F38 OFF) vẫn là mặc định và là đường quay về.
- Mọi lượt live (Qwen, judge, DeepSeek) cần user duyệt ngân sách riêng.

## Cập nhật 15/11/2026: cạnh do user soạn

- User gửi 58 cạnh (`D:/KLTN/VNU_node_relations.md`). 34 đã có trong r3 (trùng, cùng cặp khác nhãn tương đương khi walk,
  hoặc đã có ở cấp cha), 4 sai (trỏ vào mục bị loại khỏi dẫn chiếu; khác loại chương trình), 20 được nhận sau khi đọc
  từng cạnh với toàn văn Tree. Phương thức mới `CURATED`: không provenance model, review toàn bộ thay cho lấy mẫu.
- Release `legal-rule-graph-v3-curated-r4a-20261115` = r3 + 20 cạnh CURATED (1.693 cạnh), chưa phục vụ. (Dự định
  "cạnh F38.4 vào r4b" đã bị thay ngày 16/11, xem mục dưới.)

## Cập nhật 16/11/2026 (sau): promote

User 16/11: F38.1, F38.2, F38.3 (B4) vào profile phục vụ; F38.5 và bước trích cặp cạnh DeepSeek F38.4 (CLI
`rule-graph-v3-pairs*`, `graph_v3_pairs.py`) gỡ khỏi main, giữ ở tag cục bộ `dev-history-20261116` (commit `fc776b3`); cạnh CURATED xuất bản bằng
`rule-graph-v3-curated-publish`. Xem
[ADR-0130](0130-configuration-e-promoted.md).

## Cập nhật 16/11/2026: kết quả F38.4 và đo 50 câu

- F38.4: 260/260 đơn vị, 294/300 DeepSeek, 472 cạnh mới so với r4a. Audit 60 mẫu (15/nhãn): 43/60 = 0,717 < 0,90
  (REQUIRES 6/15; phần sai đa số chỉ cùng chủ đề hoặc thủ tục hành chính). Không publish r4, không hạ ngưỡng. r4a chưa
  phục vụ, r3 mặc định. Bước trích có thêm `--retry-failed` cho đơn vị bị loại output.
- Đo 50 câu dev (bỏ T7/T8, `D:/KLTN/capability-v1-f38-50/comparison.md`): ép Hier + F38.1 + F38.2 + B4 0,860/0,887
  (2 lần) so với Adaptive 14/11 0,800 (+0,073, CI95 [+0,010; +0,143]) và ép Hier r2 0,780; recall căn cứ 0,950/0,972.
  Adaptive + F38.1 + F38.2 + B4 + F38.5 + calculator V2: 0,793; trên câu đi Hier kém cấu hình A (0,741 so với 0,821) dù
  đủ căn cứ → F38.5/calculator chưa có lợi. Chưa promote; bước kế chờ user.

## Cập nhật 16/11/2026 (sau): bỏ cạnh DeepSeek, release r4b từ cạnh user

- User tạm bỏ cạnh F38.4 của DeepSeek (không publish r4) và giữ r4a. User gửi thêm `D:/KLTN/report_quan_he.md` (74 cặp
  liên Điều, lấy từ `evidence`/`reasoning.path` của benchmark dev capability-v1). 43 đã có trong r4a (trùng, cùng cặp khác
  nhãn, hoặc cạnh tới node cha của đích), 31 nhận sau khi đọc toàn văn Tree; một cạnh `CORRESPONDS_TO` cùng văn bản đổi
  thành `LEADS_TO` vì nhãn đó chỉ dành cho lớp phiên bản.
- Release `legal-rule-graph-v3-curated-r4b-20261116` = r4a + 31 CURATED (1.724 cạnh); r3 là đường quay về.
- User xác nhận nguồn không phải bộ dev hay test-v1. Cùng ngày r4b được phục vụ và đóng băng cho dev/test:
  [ADR-0129](0129-frozen-graph-v3-r4b.md).
