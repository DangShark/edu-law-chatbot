# T99 — Vietnamese cross-encoder cho AdaptiveRAG

07/10/2026. COMPLETE / NEGATIVE_SAVED; không promote runtime.
[Plan](../../tasks/vietnamese-reranker-improvement-plan.md),
[ADR-0057](../decisions/0057-vietnamese-cross-encoder-reranking.md).

## Nguyên nhân và giả thuyết

T98 dùng Qwen sinh facets/quotes để đổi thứ tự không tái hiện tăng Recall@5 ở
lượt fresh. Không dùng kết quả saved tốt hơn để bật lại T98. Trước khi đổi
retriever, T99 tách hai vấn đề: context đã có căn cứ nhưng thứ tự chưa tốt, và
context thực sự thiếu căn cứ. Chỉ vấn đề đầu có thể sửa bằng post-selection rerank.

Chẩn đoán offline trên 87 grounded câu 201–300, ba methods, canonical scorer
`2.2-fragment-visible-context`, tối đa 5.000 subsets/case:

| Method | Recall@5 gốc | Coverage bằng ≤5 units đã chứng minh |
|---|---:|---:|
| BookRAG-only | 89,27% | 100% |
| Adaptive qua router | 89,85% | 100% |
| Hybrid-only | 95,40% | 98,85% |

261/261 contexts đạt exact bằng exhaustive search hoặc đạt upper bound 1.
Subsets giữ thứ tự nguồn. Đây là phép chẩn đoán **có dùng gold**, không phải
retrieval runtime hay điểm có thể tuyên bố đạt được. Nó chứng minh có dư địa
chọn top 5 trên bộ này, không chứng minh model reranker sẽ tìm được top 5 đó.
Artifact: `tmp/t99/oracle/report.json`, `cases.jsonl`,
`coverage-and-lengths.json`; report giữ hashes của candidates, source manifest
và journal. File bổ sung liệt kê nhóm còn thiếu cùng độ dài từng unit.

## Implementation

Scorer `AITeamVN/Vietnamese_Reranker`, pin revision
`f536976248403314225d7fdfdbc87f0e9516a54e`, classifier float32/eval/inference_mode,
L4, batch2. Query256/pair2304 kể special tokens; passage windows ≤2048,
overlap256, MAX logit về unit gốc. Chấm đủ mọi cửa sổ; không cắt đuôi evidence.
MAX có length bias; không được hiểu logits như xác suất đúng pháp lý hoặc đủ căn cứ.

Runtime nhận question gốc, router vẫn chọn Hybrid hoặc BookRAG. Scorer đổi thứ
tự **sau selection/escalation**, trước clarification grounding/generation,
cho cả hai nhánh. Giữ nguyên units/text/retrieval scores/provenance/coverage.
Không đọc gold/reference/case IDs hoặc gọi thêm nhánh khác. Default DISABLED,
không được cùng bật T98; lỗi model giữ thứ tự gốc và có FALLBACK diagnostics.

Saved API kiểm canonical context/score và hashes trước network, freeze code/
host/source, dedupe exact input, fsync START/FINISH receipts. Sắp thứ tự ổn định
khi logits hòa. Six conditions = ba methods × ORIGINAL/VIETNAMESE_RERANKER.
Gate fresh đã ghi **trước scores**: Adaptive delta>0, Book delta≥0, từng case
không mất full coverage, zero unresolved failures. Negative thì giữ off và
không chạy thêm fresh để tìm một lượt điểm đẹp.

## Smoke và sửa lỗi hạ tầng

- Smoke v1: health READY nhưng chấm HTTP500; Transformers v5 bỏ API
  `build_inputs_with_special_tokens`. Sửa template XLM-R từ token IDs của
  tokenizer đã pin, có kiểm tra template và test tái hiện.
- Smoke v2: HTTP303 khi cold start >150s. Client lấy cùng kết quả bằng GET,
  giới hạn deadline/lookup, cùng origin/path/query Modal; không POST lần hai.
- Smoke v3: phép kiểm template dùng chuỗi rỗng sai với semantics tokenizer.
  Sửa phép kiểm sang hai chuỗi không rỗng; test định dạng đúng/sai.
- Các lượt trên chỉ synthetic operational smoke, chưa có benchmark scores;
  cleanup riêng từng lượt ghi dưới `tmp/t99/smoke-v*/`.

Nguồn chính thức:
[model card](https://huggingface.co/AITeamVN/Vietnamese_Reranker),
[Transformers v5 migration](https://github.com/huggingface/transformers/blob/main/MIGRATION_GUIDE_V5.md),
[XLM-R tokenizer template](https://github.com/huggingface/transformers/blob/main/src/transformers/models/xlm_roberta/tokenization_xlm_roberta.py),
[Modal request timeouts](https://modal.com/docs/guide/webhook-timeouts).

## Kết quả / verification

Smoke v4 PASS: ba exact inputs cho logits diff=0; long passage 15.412 tokens,
9 windows/tail fully scored, peak VRAM ≈3,21 GiB. Bốn scoring requests synthetic.
Saved A: 87 grounded cases × ba methods × hai conditions = **522 records**.
261 contexts dùng 174 unique scoring requests, APPLIED=174/FALLBACK=0. Không
router/retrieval/generation live mới trong A; Adaptive contexts là output T97
đã nhận question qua router thật (72 Book/15 Hybrid), không route lấy từ gold.
13 non-grounded câu không có retrieval gold nên không thuộc denominator 87.

| Method | @5 gốc | @5 rerank | Δ điểm % | MRR gốc→rerank | Full context gốc→rerank |
|---|---:|---:|---:|---:|---:|
| BookRAG-only | 89,27% | 72,22% | −17,05 | 84,18%→65,80% | 100%→100% |
| Adaptive | 89,85% | 76,25% | −13,60 | 85,61%→73,43% | 100%→100% |
| Hybrid-only | 95,40% | 94,25% | −1,15 | 89,21%→91,09% | 98,85%→98,85% |

Paired @5 wins/losses/ties: Book 2/20/65, Adaptive 2/17/68, Hybrid 1/3/83.
Adaptive Δ bootstrap95CI [−21,46; −6,90] điểm %, seed20261007/2.000 draws;
Book [−25,48; −9,39], Hybrid [−5,17; +2,30]. Đây là bootstrap trên development
cases đã xem, không chứng minh generalization. @5 đo macro recall của các
nhóm all-of/any-of trên text thực sự nhìn thấy; K=5 evidence units, không
phải năm điều hoặc năm citations cố định, cũng không phải accuracy đáp án.
Precision vẫn INCOMPLETE/null vì chưa có exhaustive relevance labels.

Theo gate khóa trước kết quả: **NEGATIVE_SAVED_KEEP_DISABLED**. Không chạy
fresh confirmation B hoặc answer/budget phase; chúng phụ thuộc saved gate.
Không chọn thêm policy/weights theo các case giảm để biến A thành một lượt tốt.
Classifier tiếp tục DEFAULT DISABLED, T98 vẫn DISABLED. Mục tiêu cải thiện @5
chưa đạt; kết quả âm này không được trình bày như một cải tiến đã thành công.

Chi phí suy luận A: 4.866 windows / 1.444.894 input tokens (bao gồm query/special
tokens lặp theo từng pair), median host 1,231s/request, peak ≈2,89 GiB. Đây là
tokens của classifier, không phải generation tokens Qwen. Multi-window units=0
trên A: các unit benchmark này đều vừa một cửa sổ, nên MAX/window-length bias
không giải thích được giảm điểm lần này. Smoke riêng đã kiểm long windows.

## Nguyên nhân từ các ca giảm

Audit node types từ canonical Tree, không từ regex câu hỏi:

| Method | ARTICLE roots trong top5 gốc→rerank (435 slots) | Median bytes ARTICLE rerank |
|---|---:|---:|
| BookRAG | 2→182 | 41 |
| Adaptive | 77→222 | 69 |
| Hybrid | 435→435 | 2.579 |

Đây là ARTICLE roots, **không khẳng định mọi ARTICLE chỉ là tiêu đề**. BookRAG
thường giữ root làm node điều hướng và các khoản con làm căn cứ riêng; Hybrid
ARTICLE unit chứa cả nội dung con. Flat relevance logits đưa rất nhiều root
ngắn lên top5 của BookRAG, thay các khoản chứa thresholds/điều kiện/thủ tục.
Ví dụ từ journal (chỉ để giải thích, không runtime exception):

- `pilot-219`: khoản thủ tục rút học phần từ top5 xuống rank6; tiêu đề Điều23,
  quy định học kỳ và đoạn xử lý học vụ chiếm slots. Căn cứ vẫn còn trong context.
- `pilot-228`: khoản nguồn kinh phí/học phí từ top5 xuống rank21, trong khi
  tiêu đề “Khóa học” lên đầu. Model khớp chủ đề/từ trong tình huống, thiếu khả
  năng chọn đúng quy định giải quyết yêu cầu hỏi.
- `pilot-210`: các đoạn mở đầu xử lý học vụ và nhập học lên trên; khoản buộc
  thôi học của quy chế2022 xuống rank10.

17/17 Adaptive @5 losses nằm ở 72 contexts nhánh Book; 15 contexts nhánh Hybrid
của Adaptive giữ @5 nguyên. Vì A giữ router/context cố định, không thể quy giảm
này cho router, missing retrieval hoặc context overflow. Score response không
được đưa document number/title/hierarchy, chỉ question + body; thiếu scope
pháp lý và vai trò node có thể góp phần, nhưng chưa có ablation chứng minh
đóng góp riêng. Pairwise relevance không đánh giá đủ tập căn cứ bổ sung cho
các yêu cầu thủ tục + thời hạn + ngoại lệ. Những điều này là giải thích phù
hợp với trace; không kết luận model này kém với mọi corpus/cách tích hợp.

## Hướng cải tiến sau kết quả âm

Ưu tiên sửa **contract chọn căn cứ** trước khi thử thêm model/weights:

1. Tách role điều hướng và answer-bearing unit từ cấu trúc/source fragments có
   kiểm chứng. Giữ text/citation/index provenance, không bỏ toàn bộ ARTICLE,
   không dùng ngưỡng độ dài hoặc ID của case làm luật pháp lý.
2. Contextualize scorer inputs bằng số/năm quy chế và ancestor heading từ
   nguồn canonical; dùng facets/subqueries của query planner để tìm căn cứ
   bổ sung cho nhau. Không truyền reference answer/gold node IDs. Đây là
   giả thuyết mới, cần checkpoint/ADR/spec/gate riêng trước benchmark mới.
3. Đo riêng source-contextualization và coverage/diversity selection, cùng
   denominator/scorer/budget. Thêm curve recall theo budget text thực nhận;
   @5 của clause units và full-article units có độ hạt khác nhau.
4. Chỉ sau khi lặp lại được lợi ích mới đo full answers và held-out mới/human
   review. Không dùng lại 300 câu đã xem để tuyên bố không overfit hoặc legal
   accuracy. ACD/QLoRA là nhánh riêng, chưa sửa trong T99.

Các hướng trên chưa được bật/đo; không dùng chúng như lời khẳng định đạt điểm
cao hơn. T99 hoàn tất phép kiểm giả thuyết đầu tiên và cung cấp nguyên nhân
để thiết kế lát cắt kế tiếp, thay vì tiếp tục rerank trực tiếp body của mọi node.

Verification: **1.036 tests PASS**, Ruff PASS, strict mypy Python3.12 PASS
(162 source files), PowerShell parse PASS. Mutation của tail gate làm tests
fail rồi source được restore trước freeze. Audit A: 164 frozen file hashes,
522 canonical context/score/permutation checks PASS; full coverage losses=0.
Source corpus/config được kiểm lại qua public saved-context validator.
Gold300 SHA256 giữ `6cbba2df562d0cfe7c5a8f30d0f38294d1e975a5e6b85dc7460b282844ab329f`.

Artifact A: `tmp/t99/saved-v1/{manifest,report,audit}.json`, `cases.jsonl`,
`provider-receipts.jsonl`, `comparison.csv`. Source/mode được khóa trước API;
T99 không dùng benchmark IDs/gold answers hoặc thêm regex câu hỏi làm luật
xếp hạng runtime. Các rules routing/scope có sẵn không được xóa hay xem là đã
audit hết trong task này. Dùng gold trong offline
diagnostic/scoring là có chủ đích và tách biệt khỏi model input. Điều này không
chứng minh toàn hệ thống không overfit: gold300 đã là development data.

Wrapper exit=0; cleanup classifier app `ap-i7oXL49fCnbDrEle9nRLAs` tại
05:45:12 UTC và Qwen app `ap-WkAAZ6yL8ZLyGh4QfFYJbU` tại 05:45:16 UTC đều
`containersAfter=[]`. Deployments vẫn tồn tại với min0; gọi API lần sau có
thể khởi động GPU lại. Không còn GPU giữ nóng sau lượt đo này.
