# C2 — Đề xuất bước tiếp sau T118A

13/10/2026. **PROPOSED_FOR_USER_APPROVAL / NO_LIVE_AUTHORIZATION**.
Đây là disposition/gate proposal để soạn protocol v6, không tự thay protocol v5.

## Vì sao chọn hướng này

[Replay C2A](../operations/c2-saved-verdict-audit-20261013.md) xác nhận lỗi dùng
nguồn và verifier, nhưng chưa có comparison bốn methods trên EmpirioLabs để biết
điểm nghẽn nào chi phối. Sources-first không đạt; thử tiếp cùng họ prompt không
có hypothesis đủ rõ. Không thay model lớn, không sửa graph/router theo ví dụ.

## Phần giữ nguyên

- Actual Adaptive: LLM router → Hybrid hoặc Hierarchy/BookRAG. B1 dense, B2 Hybrid,
  B3 Graph native như v5; không đổi retriever, đơn vị tìm kiếm hoặc encoder.
- Shared contract `native-common-workflow-v3` và default sources-first/research
  reviewer flags OFF, common DEEP_NON_THINKING. Runtime gates/repair bounds giữ.
- Qwen3.5-4B EmpirioLabs temperature0/thinkingfalse/webfalse; official DeepSeek
  `deepseek-flash` temperature0 judge LEGACY, PROVISIONAL_UNCALIBRATED.
- Same approved sample50 IDs/families; gold300 bất biến; 36.000 UTF-8 bytes context;
  scorer, Recall@5/MRR@5, PRE/POST, usage/latency, six contrasts và bootstrap như v5.
- DEVELOPMENT_REUSED, không held-out hoặc cam kết thắng baseline. Source
  adjudication tách khỏi judge; user-delegated AI không ghi HUMAN_REVIEWED.

## Gate diagnostic mới đề xuất — không phải gate release

Một smoke **mới** có freeze v6, 10 slots như thiết kế v5, không ghi đè/retry slot
v5. Chỉ được mở comparison nếu:

1. Cả 10 slots có row cuối cùng, mọi START có FINISH; counters/cap/lineage đúng,
   không hash/model/config/auth/response-envelope drift hoặc HTTP transport lỗi.
2. Parity bốn methods, common prompt/decoding/context budget và source provenance
   đúng. API/web/SSE hoàn tất với cùng runtime profile và một slot đã chỉ định.
3. Mỗi method có ít nhất một grounded request tạo được draft để kiểm đường đi
   từ retrieval đến generation/verification. Đây là **đề xuất readiness tối thiểu**,
   không kết luận đúng pháp lý; chưa đạt thì dừng, không đổi sample để cứu gate.
4. Role-output validation errors được guard xử lý đúng hoặc semantic/gate mistakes
   được giữ thành outcomes cùng trace. **Không yêu cầu zero output-attempt errors
   hoặc mọi behavior answer đúng để mở phép đo chẩn đoán.** Không bỏ validation,
   ép PASS, whole-case retry hoặc lấy PRE thay cho POST để làm tăng score.

Các mục 3–4 thay acceptance smoke v5 nên cần user duyệt rõ. V5 giữ FAIL nguyên,
T109/T116 quality chưa đạt và không đóng theo gate diagnostic mới.

## Execution sau khi duyệt

1. Soạn protocol v6 đầy đủ + ADR approval, snapshot common profile/runtime/code,
   kiểm offline runner thực thi đúng gate mới; giữ v5 artifacts/approvals bất biến.
2. Freeze/smoke v6: 10 slots, cap320 Qwen/0 judge, 32 calls/workflow, serial,
   không reset cap hoặc dùng budget còn dư từ T118. Stop và báo nếu gate không đạt.
3. Nếu smoke đạt **diagnostic readiness**, T117C: sample50×4 =200 rows, cap6400
   Qwen/720 DeepSeek, giữ errors/no-answer trong mẫu số45 grounded/method và
   behavior riêng. Maximum8h/batch, timeout240s/call, transport retry0. Fatal
   drift/auth/config dừng; ba transport errors liên tiếp dừng, rest NOT_RUN.
4. T117D fixed-evidence12 theo IDs/selection đã định trong v5; cap72 Qwen/24
   DeepSeek, không repair/regenerate hoặc đổi nguồn theo kết quả generation.
5. Rà nguồn random24 method/case rows + targeted disagreements/errors như v5;
   trả C2 disposition lần nữa trên dữ liệu so sánh, chọn **một** delta T118/T119/T120.

Không tự tune judge, rerank, retrieval depth, prompt hoặc router giữa run. Mọi
code/harness delta phải freeze mới trước live; những thay đổi vì bài đo thất bại
không được sửa vào receipt cũ. Judge chưa calibrated nên không dùng automated
Strict để xác nhận thắng phương pháp hoặc hợp thức hóa semantic verdict.

## Lựa chọn khác và chi phí cơ hội

Tiếp tục cải tổ verifier trước comparison có thể đáng làm nếu có cơ chế mới và
controls độc lập chứng minh được lợi ích. Hiện chưa có cơ chế như vậy đã đạt;
R1 và sources-first đều có kết quả âm. Chọn diagnostic là thu bằng chứng rộng
hơn để sửa đúng tầng, **không** bỏ mục tiêu chất lượng hay chấp nhận lỗi khi release.
T125B/T126A có thể làm offline song song, không chờ kết quả Adaptive thắng.
