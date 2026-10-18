# Protocol development EmpirioLabs v1 — đề xuất để duyệt

10/10/2026. T110A/B, [ADR-0063](../decisions/0063-empiriolabs-small-model-evaluation-scope.md).
**DRAFT_PENDING_USER_REVIEW**, chưa là protocol final/human gold, chưa có kết quả.
Freezer khóa snapshot/hash cho tái lập; không biến trạng thái này thành APPROVED.

## Mẫu và exposure

- Nguồn: `data/benchmarks/gold-300-candidates-v1.json`, đã dùng phát triển.
  Toàn nguồn được coi là EXPOSED_DEVELOPMENT; không lấy random split để tuyên bố held-out.
- Dùng lại chính sách T104: 50 câu, seed 20261008, lấy theo metadata trước output;
  mỗi family một câu; đủ styles/forms/years và ít nhất 8 câu multi-document.
  Không chọn theo điểm thắng/thua hoặc nội dung đáp án. Đây là development regression,
  không phải sample mới độc lập. Manifest lưu case IDs, family IDs, quotas, hashes.
- Grounded: DIRECT/SYNTHESIS_COMPARISON/SCENARIO_CALCULATION; mẫu số khóa trước run.
  Clarification/insufficient evidence có retrieval N/A định trước, nhưng vẫn là các
  trường hợp behavior cần đánh giá. Không đòi evidence cho câu kiểm hallucination.
- Final T111 cần bộ mới được người biên soạn rà và phê duyệt; công cụ không tự duyệt.

## Methods và điều kiện dùng chung

| Nhãn | Identity bắt buộc | Vai trò |
|---|---|---|
| B1_DENSE | Baseline dense gốc, xác minh checkout/adapter T115 | Baseline |
| B2_HYBRID | Dense + BM25 + RRF, không giả lập bằng BookRAG | Baseline |
| B3_GRAPH | Baseline GraphRAG gốc, không thay bằng Hierarchy-only | Baseline |
| ADAPTIVE | LLM router Hybrid/Hierarchy + bounded escalation hiện có | Phương pháp đề tài |
| HIERARCHY_ONLY | BookRAG không router | Ablation bổ sung, không thay B3 |

Cùng corpus canonical, AITeamVN encoder/version, Qwen `qwen3-5-4b` EmpirioLabs,
temperature0, thinking/web search false, prompt/generator/gates và context budget
36.000 bytes (UTF-8). Đây là điều kiện common-workflow **dự kiến** cần T115 xác minh,
không khẳng định các baseline đã wired hoặc environment thực tế trùng manifest.
API không cung cấp immutable revision: ghi UNKNOWN, timestamp/metadata của mỗi run.

Budgets query-time: decision/planner1024, fast8192, deep16384, rerank2048,
support4096; timeout240s, transport retries0. Rerank/support và Modal DISABLED.
Schema correction/semantic repair giữ policy workflow chung đã snapshot trong run;
mọi attempt phải lưu, không best-of hoặc selective retry câu/method thua.
Điều kiện baseline gốc và retriever-controlled common-workflow phải báo riêng.
Không gắn cấu hình khác nhau giữa methods rồi kết luận lợi thế retrieval.

## Retrieval và audit granularity

Primary Recall@5 macro theo các grounded IDs; scorer
`2.2-fragment-visible-context`, SHA code được khóa. MRR@5 và final-context recall
báo riêng. Evidence option all-of/any-of giữ nguyên; chỉ đoạn nguồn thực sự hiện
trong context được tính, không credit metadata/node ID/candidate union vô hình.

**Audit hiện tại:** Hybrid index ARTICLE_ONLY/topK5; BookRAG có grouped families và
contextBytes36000. Một article/unit và một family/unit không cùng khối lượng text.
Giữ scorer/report gốc; native @5 là retrieval-unit metric, không tự chứng minh
so sánh công bằng lượng bằng chứng. B1/B3 units còn PENDING_T115. T110C phải ghi
cho từng method: native unit, visible canonical fragments, text bytes và context
budget/truncation, trước khi đo mới. Nếu cần common-unit metric phải version
protocol trước outputs, áp dụng cả bốn method và giữ native score; không đổi cách
gộp riêng Adaptive hoặc chỉnh gold khi biết kết quả.

T115A đã xác minh B1/B2/B3 native cùng 512 legal chunks (Điều/Khoản/Điểm/part),
không phải ARTICLE_ONLY của internal Adaptive Hybrid. B3 là KG traversal,
không dùng query dense encoder. Ở checkpoint A, text/boundary/page bridge còn PENDING_T115B;
không dùng whole-text diagnostic làm canonical fragment coverage hoặc tự duyệt
T110C. [Audit](../operations/baseline-interface-audit-20261011.md).

T115B/C bổ sung implementation offline 11/10: mapped512/512, whole-target
visible500/512; 12 part không được credit riêng là toàn node. Common runner giữ
native chunks/canonical fragments và frozen36.000byte budget, nhưng top_k100
thay final5 gốc (Hybrid candidate breadth100). Generator/verifier/repair cố định
cùng DEEP non-thinking/max16384 cho cả bốn methods để không lẫn budget selection.
Đây là **điều kiện để duyệt tại T110C**, không tự phê duyệt bản v1; phải freeze
snapshot mới trước outputs, giữ v1 cũ nguyên byte. [Contract/receipt T115B/C](../operations/baseline-common-workflow-20261011.md).

## Answer / judge / mẫu số

- Primary POST_VERIFIER: Citation, Reasoning, Conclusion và Strict = AND cả ba.
  PRE_VERIFIER là diagnostic riêng, không chọn stage tốt hơn theo từng method.
- Mỗi method có đủ mọi case ID. Grounded error/no-answer/refusal sai giữ trong
  mẫu số và không đạt Strict. Không xóa câu lỗi để làm tỷ lệ tăng.
- Judge failure: INCOMPLETE, chưa có điểm; không ép thành system failure hoặc bỏ
  khỏi eligible IDs. Báo số scored/eligible/errors và coverage; không tuyên bố
  thắng khi paired outputs/judgments thiếu. Behavior non-grounded chấm riêng.
- Judge DeepSeek official `deepseek-flash`, temperature0, max_tokens2048; khóa
  `JUDGE_PROMPT_SHA256`, chấm saved answers độc lập, ẩn method labels; exact-input
  dedupe theo ADR-0055. Human calibration T116 phải qua trước test cuối.

## Paired analysis để duyệt trước chạy

Đề xuất: mean delta Adaptive−baseline theo question family, family bootstrap
10.000 replicates, seed20261010, cùng sampled families cho các methods; báo CI95%
marginal và subgroup diagnostics, không coi biến thể cùng family là độc lập.
Six primary contrasts = 3 baseline × 2 primary metrics (Recall@5, Strict).
Đề xuất báo thêm Bonferroni-adjusted percentile intervals 99,1667% cho six contrasts,
ghi rõ bootstrap là xấp xỉ, không hứa coverage chính xác với mẫu50.
Không chọn hypothesis/subgroup sau scores. Cài đặt phân tích/fixtures và user review
còn ở T110C/T124; file này **không** khẳng định CI đã được triển khai.

Point-estimate win chỉ khi cả hai delta dương so từng baseline. Superiority cuối
cần protocol đã duyệt, held-out human gold, judge calibration, paired completeness
và phân tích bất định đã khóa; dev win/CI đơn lẻ không đủ. Nếu chỉ một metric tăng
hoặc chưa đủ bằng chứng thì báo đúng giới hạn, không đổi mục tiêu hậu kiểm.

## Gate và artifacts

Freeze offline vào run directory mới dưới `tmp/t110/`; snapshot source/sample/
protocol/scorer/judge prompt. Resume chỉ khi bytes/hash khớp; không freeze chung
folder đã có answer results. Protocol manifest chưa tự kiểm environment/runner
thực tế; T115/T117 phải so profile trong run receipts trước chấm.
Không đọc `.env`, không gọi model và không overwrite T104 trong bước freeze.

T110A/B là công cụ + đề xuất; T110 vẫn mở đến khi audit B1/B2/B3 đầy đủ và user
duyệt cách so units, budgets và statistical contrasts. T109: user đã báo API chạy
bình thường, nhưng còn role-schema/dev workflow/web trace receipt, không tự đóng C1.
