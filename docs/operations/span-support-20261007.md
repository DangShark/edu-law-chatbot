# T102 — Span-reference contract cho requirements/support

08/10/2026 COMPLETE / POSITIVE_POINT_ESTIMATE_NOT_PROMOTED.
[Plan](../../tasks/span-support-plan.md),
[ADR-0060](../decisions/0060-span-referenced-requirement-support.md).
`BOOKRAG_SUPPORT_MODE=DISABLED` mặc định; SPAN_SUPPORT chỉ development opt-in.

## Kết luận

Đã hoàn tất saved replay và fresh100×3. Span IDs cùng sửa lỗi whitespace của
structured decoder giúp fresh không còn lỗi planner/provider/runtime; chưa
thể quy mức giảm lỗi riêng cho spans. Bước chọn support tăng nhẹ Recall@5,
nhưng CI đi qua0, vẫn thấp hơn Hybrid và còn chọn thiếu căn cứ. Giữ default
DISABLED/FUSED; serving bug fix ADR-0061 đã deploy được giữ lại.

### Fresh: câu201–300, actual router

Đủ300 records, mỗi phương pháp100 câu/attempt1:87grounded được tính retrieval,
13N/A giữ trace với score=None. Không loại câu lỗi để nâng điểm; không có runtime
errors. READY ở đây chỉ là pipeline retrieval hoàn tất, không phải trả lời đúng.
T101 có32grounded runtime errors (Book17/Adaptive15), T102 có0. Đây là kết quả
gộp spans + compact decoder + query planning; chưa có control T101+decoder
để chứng minh nguyên nhân riêng của mức giảm lỗi.
Scorer2.2 tính macro evidence-group Recall@5 trên5 canonical evidence units;
Recall toàn context dùng mọi unit cuối, K thay đổi theo case. MRR@5 chỉ phản
ánh thứ hạng căn cứ đầu tiên, không chứng minh đã đủ tất cả căn cứ.

| Phương pháp | Recall@5 | MRR@5 | Recall toàn context | Grounded |
|---|---:|---:|---:|---:|
| Hybrid-only | 95,40% | 89,21% | 98,85% | 87 |
| BookRAG-only + spans | 90,80% | 89,12% | 100,00% | 87 |
| Adaptive + spans | 91,19% | 89,69% | 100,00% | 87 |

Adaptive nhận question rồi router chọn nhánh:88Book/12Hybrid trên100câu,
không escalation. Gold/document labels không được đưa vào runtime; gold chỉ
chấm sau retrieval. Hybrid không chạy support/planner LLM.

### Cô lập tác dụng đổi thứ tự trên cùng fresh trace

Counterfactual FUSED khôi phục chính thứ tự inputEvidenceIds trước selector,
giữ nguyên từng unit/text/set; không chạy lại retrieval hoặc cắt/gộp units.

| Phương pháp | FUSED Recall@5 | Span Recall@5 | Delta | Win/loss/tie |
|---|---:|---:|---:|---:|
| BookRAG | 89,27% | 90,80% | +1,53 điểm% | 3/1/83 |
| Adaptive | 89,66% | 91,19% | +1,53 điểm% | 3/1/83 |
| Hybrid | 95,40% | 95,40% | 0 | 0/0/87 |

Paired bootstrap95%CI của delta Book/Adaptive=[-0,963;+4,789]điểm%,
seed20261007/2000samples. MRR tăng4,31/3,74điểm%; full-context không giảm.
Ba câu tăng:pilot236(+0,5),282(+1),294(+1/3); câu225 giảm0,5 ở cả hai method.
Đây là thay đổi Recall từng case, không phải số phần trăm trung bình.

So T97, Book89,27→90,80% (+1,53điểm%), Adaptive89,85→91,19%
(+1,34điểm%); mỗi method6win/4loss/77tie. CI lần lượt[-2,299;+5,747]
và[-2,299;+5,364]điểm%. So sánh này gồm planner/decoder/router changes,
không cô lập spans;6grounded routes đổi:254/262/264/281/298 Hybrid→Book,
278 Book→Hybrid. T97 và fresh đều đủ87/noerrors; diagnostic errors-as-zero
trong audit bằng canonical lần này, không sửa quy tắc scorer.

### Vì sao chưa bật mặc định

Fresh Book:33APPLIED/54GAP/12INVALID/1OVER_FIVE; Adaptive:
27APPLIED/51GAP/10INVALID/12NOT_RUN. INVALID là support bị guard loại và
giữ FUSED, khác với runtime ERROR. Sau selection, gold audit thấy14/60
grounded APPLIED proof unions thiếu required evidence. ID/quote hợp lệ và
qualificationsChecked=true vẫn chưa chứng minh đủ điều kiện/ngoại lệ.
Giữ mọi unit nên full recall không mất, nhưng không chữa thiếu proof ở top5.

`supportConfirmation.gatePassed=true` trong fresh report là gate số học về
direction/error/fullcoverage. Nó không kiểm đủ semantic support, CI hay
held-out superiority; không phải quyết định bật production. Development data
đã tái sử dụng, không có answer evaluation hoặc held-out mới. Không thêm
regex dạng câu hỏi/gold lookup trong T102; không suy toàn hệ thống không overfit.

### Tài nguyên và audit

Fresh550physical calls:Book200/Adaptive350/Hybrid0; tổng3.532.267tokens,
tokenUsageComplete=true, prompt lớn nhất17.436tokens. Tổng tokens là cộng
nhiều request riêng, không phải một context. Mean context bytes lần lượt
34.073,90/34.323,13/35.703,69. Saved thêm174calls/1.357.722tokens.
Không chạy thêm calls sau audit để chọn kết quả tốt hơn.

Audit fresh PASS300records/300intact same-trace sets/191hashes; kiểm33prefix
bytes và6sidecarhashes PASS. Saved PASS522records/261sets/198hashes.
Full1105tests/Ruff/mypy167files/PowerShellparse PASS trước live freeze.
Đã dừng Qwen và reranker, inventories0 lúc01:53VN08/10; receipts xác nhận
18:53:13/18:53:17UTC07/10. Không gọi health sau stop để tránh khởi động lại.

Artifacts: `tmp/t102/{saved-v3,fresh-v3}/` report/cases/audit/comparison,
saved provider-receipts, detail-audit, qwen/reranker-cleanup;
`tmp/t102/verification-inputs-v3.json` và decoder-verification giữ freeze/live
format regression. CSV fresh được xuất sau run từ public scorer để tiện đọc.
Generated artifacts không commit; báo cáo lưu kết luận dài hạn.

## Thay đổi được đo

T101 buộc model chép anchors/quotes, gây lỗi literal-copy và mất retrieval.
T102 annotate question và toàn text selected evidence bằng spans<=300 Unicode
codepoints, balanced, có ID/offsets; concat tái tạo đúng từng ký tự nguồn.
Planner trả query + questionSpanIds; local derive anchors/subqueries và giữ
references trong trace. SUPPORT request riêng chọn evidenceId/spanIds; local
kiểm ownership rồi lấy nguyên văn. Dynamic schema chỉ cho source span IDs.
AND union/allrequested-documents/qualifications/<=5/FUSED append guard chung
T101, duplicate/schema/owner lỗi vẫn bị loại. Không fuzzy matching, không
loại evidence hoặc đổi citation excerpts, không xử lý bằng regex dạng câu hỏi.

Span hợp lệ chỉ chứng minh provenance. Evidence unit được giữ đầy đủ kể cả
condition qua boundary spans; model vẫn có thể hiểu thiếu ngoại lệ hoặc phạm
vi áp dụng. `qualificationsChecked` chưa là independent semantic verification.
Gold proof-union coverage chỉ audit sau selection, không input model/runtime.

## Protocol

Input `tmp/t97/input-201-300.json` đã đối chiếu đúng gold300[200:300]:100câu,
87grounded/13N/A. Saved A dùng261 canonical contexts T97 và522 paired scores;
giữ Adaptive routes và oldretrieval. Fresh B100x3 actualrouter/newplanner,
same-trace FUSED counterfactual; ERROR score=None, không bù oldcontext/retry.
Fresh vẫn chạy nếu A không tăng để kiểm riêng reliability của contract mới,
trừ source/hash/provider transport failure. Không tune prompts sau scores.
Scorer2.2/three methods/budget36KB/units/index/corpus/ACD/QLoRA giữ nguyên.
Gold300 đã dùng development; không held-out hoặc human-reviewed legal accuracy.

## Verification trước live

1105tests PASS sau serving bug fix và report-only diagnostic; Ruff PASS,
strict mypyPython3.12 PASS167files, PSparse PASS.
Test tail bug tái hiện FAIL rồi sửa balanced offsets và full suite PASS.
Tests refs/schema/permutation/Unicode/wrong owner/gap/>5/default config;
input/canonical source preflight PASS100inputs/261contexts.
Code/model/settings/data frozen qua manifests; verifier hash/gold hash và
commands ở `tmp/t102/verification-inputs-v3.json`.

## Kết quả và tài nguyên

Saved-v1 đã abort:5calls complete,1provider failure,1unfinished START; chưa
xem qualityscores. Wire một span/unit loại nhầm hai distinct source spans
cùng unit. Đã sửa thành spanIds, derive tất cả trích dẫn vào resolvedSpanQuotes,
guard cũ nhận một quote representative/unit; không mất span annotations.
Test tái hiện FAIL trước fix/PASS sau fix; v1 receipts/source archives giữ
nguyên và cả hai GPU inventories0 sau stop. V2 là freeze mới, không best-of.

Saved-v2 cũng abort trước aggregate scores: cùng planner input HTTP502. Diagnostic
exact raw engine (unscored) xác nhận finish=length,2048 completion tokens,
95,28% chars whitespace. Gateway giữ INVALID_FINAL_JSON; không chấp nhận partial.
ADR-0061 cấu hình xgrammar disable_any_whitespace=true, giữ schema/string/EOS/
budget. TDD command test red→green,1105tests/Ruff/mypy167 PASS. Deploy thành công;
Exact failed request live PASS:148 completion tokens (cũ2048/finish=length),
schema/source-span parser PASS. Const string chứa spaces/newline/tab giữ nguyên;
health READY. Engine logs xác nhận v0.30.0/xgrammar/disable_any_whitespace=True.
Regressions là unscored, không phép đo retrieval hay proof legal correctness.
Cleanup cả hai apps0 lúc22:45VN07/10. Sau đó bắt đầu saved-v3 freeze mới.
Diagnostic3 cleanup Qwen/reranker inventories0; receipts/source v1/v2 giữ nguyên.

Saved-v3 COMPLETE:174physical calls,0provider/0planner invalid;522canonical
records/261intact sets/198hashes PASS. Book@5:89,27→89,66%;Adaptive:89,85→90,23%;
Hybrid95,40% giữ nguyên. Mỗi Book/Adaptive chỉ1win/0loss/86tie,paired delta
+0,383pp, bootstrap95%CI[0;1,149]pp. Full100/100/98,85% giữ nguyên.
MRR@5 Book84,18→88,54%;Adaptive85,61→88,26%;Hybrid89,21% giữ nguyên.
68APPLIED/69GAP/22INVALID/102UNCHANGED_HYBRID;32actual order changes.
14/68applied proof unions thiếu gold coverage dù schema/provenance hợp lệ.
14unique support contract invalids:11matrix/2duplicate span/1wrong document;
các context tương ứng giữ FUSED, không gọi lại để chọn output tốt hơn.
Input1.324.753/output32.969 tokens theo174unique physical receipts.

Outer PowerShell merged stderr runner exit1, nhưng reportCOMPLETE và auditsPASS.
No-network probe PS script exit0+stderr tái hiện outer exit1; Python subprocess
capture cho childExit0. Không coi warning UV rebuild là retrieval failure;
fresh driver ghi stdout/stderr/processExitCode riêng. Saved cleanup cả apps0.
Fresh-v3 COMPLETE, actual100x3 + same-trace FUSED theo plan kể cả saved gain nhỏ.
08/10VN: fresh gián đoạn sau33durable READY records bởi Windows WinError5 khi
atomic replace report.json; không provider/retrieval ERROR, GPU finally0.
File không ReadOnly; exact replace cùng bytes thành công sau stop. Tác nhân
khóa/quyền tạm thời chưa xác định, không khẳng định antivirus. Archive giữ
journal/report/tmp/logs/cleanup; manifest hashes PASS trước resume. Kiểm prefix
đúng33keys/attempt1; CLI skip completed, không retryerrors/model best-of.
Resume dùng nguyên frozen code/environment/decoder; driver stdout/stderr/exit
riêng tại tmp/t102/fresh-v3-resume-1.*, không chỉnh thuật toán sau prefix scores.
Resume hoàn tất300records/allattempt1/childExit0; không gọi lại33case-method
đã hoàn tất. Khôi phục exact checkpoint bytes sau verify source/prefix;
interruption archive giữ nguyên, không đổi scorer hoặc bỏ failure artifacts.
Không quy gain/reliability fresh riêng cho spans: hostdecoder cũng thay đổi;
same-trace isolates order, chưa có factorial T101+compact-decoder control.

Không suy cải thiện từ unit tests. Live launcher dùng existingDPAPI
credential nội bộ, không in key; Qwen L4 khởi động on-demand, finally stop và
verify cả Qwen/reranker inventories. Phải đọc cleanup receipts trước tuyên bố
GPU0. Generated artifacts tại `tmp/t102/{saved-v3,fresh-v3}/`, không commit.
