# T100 — Chọn legal families theo planner facets

07/10/2026. **COMPLETE / NEGATIVE_SAVED**, giữ `FUSED` mặc định. Đây là
thí nghiệm chọn theo **rank-coverage proxy**, không phải model reranking và
không chứng minh mọi phương án kiểm chứng coverage đều thất bại.

[Plan](../../tasks/facet-evidence-selection-plan.md),
[ADR-0058](../decisions/0058-facet-aware-legal-family-selection.md).

## Thay đổi đã thực hiện

- `retrieval/bookrag/selection.py`: thêm `SelectionPolicy` và `FacetRanking`;
  policy opt-in `FACET_COVERAGE` ưu tiên whole family có marginal gain lớn nhất
  trên các thứ hạng per-subquery. Utility `1/(rank+1)`, mỗi facet lấy max;
  tie theo fused score/family ID. Không chia khoản–điểm, không ưu tiên text ngắn.
- Giữ reservations theo document scope, support headings sau proof families;
  chỉ ghi coverage khi family đã được pack. Một/không facet dùng FUSED.
  Original broad question không đóng vai facet. Trace có policy, queries,
  coverage proxy và gain từng family đã chọn.
- `operators.py::select_from_trace`: public API chung cho production và replay;
  kiểm thứ tự query/planner, bounded rank, duplicate/unknown IDs/document scope.
  Candidate union, ranking đầu vào, graph/index/embedding không đổi.
- Runtime thêm `BOOKRAG_SELECTION_POLICY`, default `FUSED`; reject invalid mode
  hoặc dùng đồng thời T98/T99 trước khi tạo providers/network.
- Eval API/CLI `facet-selection-saved`: validate canonical nguồn; bắt buộc
  tái dựng đúng evidence baseline từ plan/graph trace/scope rồi mới so scores.
  Không copy selector vào evaluator. Mọi gold/reference/case ID chỉ ở evaluator.

Không thêm regex câu hỏi, model, corpus hoặc gold lookup vào selector mới.
Hệ thống có các regex scope/clarification từ trước; đây không phải tuyên bố
toàn repo không có hardcode. Không đổi scorer, citation granularity hoặc index.
ACD và QLoRA 2B/4B không sửa.

## Protocol và phạm vi phép đo

Input đúng positions **201–300** trong gold300 v1, snapshot
`tmp/t97/input-201-300.json`; 87 grounded có retrieval score, 13 câu còn lại N/A.
Replay không chạy lại router/planner hay chấm câu trả lời/non-grounded behavior.
Nguồn T97 dùng router Adaptive thực: 72 grounded chọn BookRAG, 15 chọn Hybrid.
Đây là paired replay **theo routes hệ thống đã chọn**, không giả Adaptive là
BookRAG-only. Fresh qua router chỉ được chạy nếu gate đạt.

Baseline reconstruct **159/159 Book-routed contexts exact** (87 Book-only +
72 Adaptive), gồm thứ tự/text/pages/groups/scores. Hybrid 102 contexts giữ
nguyên (87 Hybrid-only +15 Adaptive). Chấm 261 contexts ×2 policies =522 records
bằng protocol **2.2-canonical-fragment-credit**. Recall@5 là mean recall các
required evidence groups trong 5 final units đầu; group AND phải đầy đủ members.
Full recall chấm tất cả context thực gửi generation. Precision chưa đủ annotation.

Policy/gate đã ghi trước scores: Adaptive delta@5>0, Book delta>=0, không
per-case full-context loss, không reconstruction error. Không điều chỉnh policy
theo các case giảm. Gold300 đã dùng trong development, **không phải held-out**;
không suy retrieval score thành human-reviewed answer/legal accuracy.

## Kết quả

| Phương pháp | Recall@5 FUSED | Recall@5 FACET | Δ điểm % | Full FUSED/FACET |
|---|---:|---:|---:|---:|
| BookRAG-only | 89,27% | 86,40% | −2,87 | 100% /100% |
| Adaptive qua routes T97 | 89,85% | 86,97% | −2,87 | 100% /100% |
| Hybrid-only frozen | 95,40% | 95,40% | 0 | 98,85% /98,85% |

MRR@5 Book 84,18→83,12%; Adaptive85,61→84,81%; Hybrid89,21% giữ nguyên.
Book và Adaptive @5: 0 thắng/3 thua/84 hòa mỗi phương pháp; cùng ba case giảm.
Paired bootstrap2000 seed20261007, CI95% delta=[−6,90;0] điểm%; không tuyên bố
có ý nghĩa thống kê. Full coverage không giảm ở bất kỳ case nào. Complete
full-context coverage: Book87/87, Adaptive87/87, Hybrid86/87.

152 Book-routed contexts dùng FACET;7 fallback FUSED do ít hơn hai facets.
**Tất cả261 tập evidence giữ nguyên toàn bộ field**,66 lists đổi thứ tự;
Hybrid bất biến. Budget36.000 UTF8 bytes giữ nguyên. Mean bytes Book34.426,
Adaptive34.828, Hybrid35.691 cho cả hai policies; max35.999/35.998/35.995.
Thí nghiệm này không tiết kiệm context hoặc tìm thêm căn cứ đúng.

## Vì sao chưa hiệu quả

Thứ hạng cao cho một subquery không xác nhận nội dung đáp ứng ý hỏi. Proxy max
giả định một family có rank tốt đã đại diện facet, nên có thể đẩy family khác
chứa điều kiện bắt buộc xuống. Các planner subqueries còn có chủ đề rộng và
nhiệm vụ tổng hợp kết luận; chúng không luôn là các nghĩa vụ bằng chứng độc lập.
Đây là chẩn đoán từ traces, không phải một legal support classifier đã kiểm chứng.

| Case | Book và Adaptive @5 | Quan sát trực tiếp |
|---|---:|---|
| pilot-227 | 0,5→0 | Điều41 khoản2/2014 rời top5, còn Điều44 khoản10; group cần cả hai nên mất credit. |
| pilot-231 | 1→0 | Điều52 khoản4/2010 từ top3 ra ngoài top5; các subquery về kỷ luật/học lại kéo các family khác lên. |
| pilot-238 | 1→0 | Điều37 khoản1/2022 từ thứ5 ra ngoài top5; family Điều18 khoản3 lên thứ2 có gainproxy0,8. |

Cả ba vẫn đủ gold trong toàn context; đây là lỗi ưu tiên top5, không mất bằng
chứng toàn bộ. Không chỉnh riêng ba case hoặc thêm exception theo benchmark.

## Quyết định và hướng tiếp theo

Gate **FAIL**; `FUSED` tiếp tục mặc định, T98/T99 rerank vẫn DISABLED.
Fresh Modal/answer/gap-retrieval **SKIPPED_BY_GATE**, không chi thêm GPU để tìm
một lượt chạy thắng. Chưa promote selector mới.

Kết quả gợi ý bước tiếp phải kiểm chất lượng **evidence requirements của planner**
và **support thực từ nội dung**: tách yêu cầu cần căn cứ khỏi nhiệm vụ tổng hợp,
giữ dữ kiện/phạm vi, kiểm điều kiện và các nhóm căn cứ phụ thuộc. Không coi rank
hoặc chỉ có một family là đã đủ. Chỉ gọi gap retrieval cùng nhánh router chọn
khi có gap được xác nhận. Với full-context recall100% hiện tại, mở rộng pool
đơn thuần chưa có bằng chứng sẽ giải quyết top5. Đây là hướng cho checkpoint
kế tiếp, chưa triển khai lẫn vào T100 hay sửa policy sau xem scores.

## Verification và tái lập

- 1.050 tests rag/eval/query PASS; Ruff PASS; strict mypyPython3.12 PASS163 files.
- Mutation activation guard bị test bắt:5 failed; restore nguyên bytes,7 tests
  selector PASS. Không giữ mutation trong code.
- 187 frozen input/code hashes PASS;522 canonical contexts/scores/budget checks;
  source routes/evidence permutation PASS; snapshot bằng đúng gold[200:300].
- Gold300 hash giữ `6cbba2df562d0cfe7c5a8f30d0f38294d1e975a5e6b85dc7460b282844ab329f`.
- Parse3 PowerShell vận hành PASS. Không gọi model trong T100.
- Qwen và reranker Modal inventories đều before=[]/after=[] lúc13:24 giờVN;
  [Qwen receipt](../../tmp/t100/qwen-gpu-cleanup.json),
  [reranker receipt](../../tmp/t100/reranker-gpu-cleanup.json).

```powershell
uv run --locked --offline edu-law-eval facet-selection-saved --candidates tmp/t97/input-201-300.json --source-dir tmp/t97/retrieval-201-300-20261006 --output-dir tmp/t100/saved-v1
```

Artifacts local không commit: [comparison](../../tmp/t100/saved-v1/comparison.csv),
[report](../../tmp/t100/saved-v1/report.json), [audit](../../tmp/t100/saved-v1/audit.json),
manifest/cases.jsonl cùng folder. Code thay đổi yêu cầu output mới; không ghi đè
checkpoint đã khóa bằng code khác. Lệnh tests/lint/types trong plan và pyproject.
