# ADR-0132: Router V14_ENSEMBLE, ngữ cảnh 6 KB, Graph v3 r4e và F46.2/F46.3 vào profile phục vụ

Trạng thái: ACCEPTED (user 18/11/2026). Sửa profile phục vụ của [ADR-0130](0130-configuration-e-promoted.md) và
[ADR-0131](0131-cost-quality-criterion-and-branch-contract.md); thay router V10.1A của
[ADR-0123](0123-router-v10-1a-no-article-rule.md) và Graph v3 r4b của [ADR-0129](0129-frozen-graph-v3-r4b.md).
Không đổi corpus, model sinh `qwen3-5-4b`, judge ADR-0119, LightRAG/RAPTOR (24 KB). K3 trên Hierarchical: tắt lúc đóng băng `freeze-20261118`, bật lại cùng ngày (mục 5).

## Bối cảnh

Đo trên dev-100 (100 câu test-v1 r5, dev theo F43) và capability-v1 (255 câu, bỏ T7/T8), 0 call sinh câu trả lời:

- Ngữ cảnh 6 KB, một lượt live mỗi cấu hình (F45.6): ép Hybrid 0,877 / 4,41 call; ép Hierarchical 0,897 / 11,39;
  Adaptive + V10.1A 0,863 / 7,96. Ở 6 KB Hybrid đủ căn cứ 82/89 câu, nên chọn nhánh mới có tác dụng.
- Router (F45.9–F45.10, chạy lại riêng bước router, nhãn "Hybrid thiếu căn cứ bắt buộc ở 6 KB" lấy từ gold, Overall
  mô phỏng = điểm của arm ép theo nhánh router chọn; V11 mô phỏng 0,890 = live 0,890):

| Router | call router | capability-v1 bắt /47 (đi Hier) | dev-100 mô phỏng (lần 1 / lần 2) | call/câu |
|---|---|---|---|---|
| V11_BINARY | 1 | 29 / 28 (31%) | 0,910 / 0,900 | ~5,7 |
| V13_TOC | 1 | 16 / 19 (18%) | 0,943 / 0,893 | ~5,2 |
| **V14_ENSEMBLE** = V11 ∪ V13_TOC | 2 song song | **33 / 33 (36%)** | **0,947 / 0,903 (TB 0,925)** | ~7,0 |
| V15_MERGED (cùng hai câu hỏi trong 1 call) | 1 | 27 (34%) | 0,930 | ~6,5 |

- Tiêu chí đặt trước khi đo: mô phỏng dev ≥ 0,925, bắt ≥ 70% trên capability-v1, đi Hier ≤ 35%. V14 đạt theo trung bình
  hai lần; đi Hier 36% (user chấp nhận vượt). V12_OUTLINE, V13_FACTS, V15_MERGED không đạt; đã gỡ khỏi code
  (user 18/11, dọn sau đo); bản sao ở `D:/KLTN/dev100-f44/archive-router-experiments-20261118/` (sha trong
  `SHA256SUMS.txt`), kết quả đo ở `D:/KLTN/dev100-f44/router-replay-6000*.jsonl`.
- F46.2 (walk APPLY đi `LEADS_TO`/`PARAMETER_OF` hai chiều) và F46.3 (B4 không cắt đơn vị graph) có code + test nhưng
  **chưa đo live**. Graph v3 r4e = r4b + các cạnh F46.5–F46.8 (1.750 cạnh, sha edges `f098fc75…`).

## Quyết định

`RESEARCH_PROFILE_ENVIRONMENT` (áp như nhau cho Adaptive, ép Hybrid, ép Hierarchical):

1. `ADAPTIVE_ROUTER_PROFILE = V14_ENSEMBLE`: hai thành viên V11_BINARY và V13_TOC (đọc gói Hybrid + mục lục Điều của
   quy chế áp dụng) gọi song song; Hierarchical nếu một bên chọn Hierarchical, GENERAL chỉ khi cả hai thấy ngoài phạm
   vi, thành viên lỗi không phủ quyết.
2. `ADAPTIVE_ANSWER_CONTEXT_BYTES = 6000` (trước: 24000 của ADR-0119) cho Adaptive, ép Hybrid, ép Hierarchical;
   LightRAG và RAPTOR giữ 24 KB (user chốt 18/11, ADR-0131 mục 3).
3. `ADAPTIVE_GRAPH_V3_RELEASE = GRAPH_V3_SERVED` = `data/indexes/legal-rule-graph-v3-curated-r4e-20261118`.
   `GRAPH_V3_FROZEN` (r4b) giữ làm release tái lập các lượt trước 18/11. Trường `status: CANDIDATE_NOT_SERVED` trong
   manifest r4e là lúc tạo release (bất biến, không sửa); quyết định phục vụ ghi ở ADR này.
4. `ADAPTIVE_GRAPH_CHAIN_DIRECTION = BOTH_V1` (F46.2) và `ADAPTIVE_STRUCTURAL_PACKING_GRAPH = KEEP_V1` (F46.3).
5. `ADAPTIVE_SELF_CONSISTENCY = USC_K3_V1` trên Hierarchical (ADR-0119), sửa ngày 18/11 tối (F48.2, user). Lúc chốt
   ADR này user tắt K3 (`OFF`) theo đo F45.12: ép Hierarchical dev-100 6 KB, trả lời lại từ cùng ngữ cảnh đã lưu
   (`capability/context_replay.py`): K3 bật 0,890 / 6,35 call / 71 s, K3 tắt 0,880 / 4,25 call / 47 s; Δ −0,010 CI95
   [−0,063; +0,040]. Profile `OFF` được đóng băng ở `freeze-20261118` và chạy test-v2 100 câu (F48.1). Sau đó user bật
   lại K3: K3 có trong hệ thống từ ADR-0119, không viết theo test. Hai cấu hình báo cáo như ablation K3 bật/tắt; số
   test-v2 của cả hai giữ nguyên. Đóng băng mới: `freeze-20261118-k3`.

## Hệ quả và giới hạn

- Số dev-100 của V14 là **lạc quan**: router được chọn trên chính bộ này, trong 6 cách ghép. Số báo cáo lấy từ một
  lượt test-v2 sau khi khóa.
- **F46.1, user quyết 18/11: giữ r4e, không tách báo cáo.** 20 cạnh CURATED của r4a (`VNU_node_relations.md`) có 19
  cạnh trùng cặp `relations` gold của test-v1 (13 cạnh rơi vào 18 câu giữ lại của test-v2). User xác nhận đã tự soạn
  các cạnh từ việc đọc quy chế, không lấy từ bộ đề; trùng là do cùng đọc đúng quan hệ trong văn bản. Không bỏ cạnh
  vì trùng.
- F46.2/F46.3 vào phục vụ trước khi đo; mô phỏng router ở trên đo với hai cờ tắt và graph r4b (router đọc gói Hybrid
  nên không phụ thuộc graph; điểm nhánh Hierarchical có thể khác).
- Chi phí router: 2 call song song mỗi câu, chờ ~22–25 s (call V13_TOC chậm hơn) so với ~10 s của V11.
- Quay về: `ADAPTIVE_ROUTER_PROFILE=V10_1A`, `ADAPTIVE_ANSWER_CONTEXT_BYTES=24000`, `GRAPH_V3_FROZEN`, hai cờ F46 = OFF,
  `ADAPTIVE_SELF_CONSISTENCY=OFF` để về bản `freeze-20261118`.
