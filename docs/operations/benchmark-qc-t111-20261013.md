# T111A — QC offline toàn bộ 300 candidate

13/10/2026. Hoàn thiện công cụ QC và packet để người biên soạn rà; không sửa
dataset/candidateStatus, không chấm LLM, không tự chọn 150 câu hoặc khóa gold.
T111A kiểm kỹ thuật; T111B đúng pháp lý/phê duyệt cuối vẫn riêng.

## Nguồn và artifact

Source [gold300](../../data/benchmarks/gold-300-candidates-v1.json), SHA256
`ada60627dedd467ab8efb8dba9acfb85a9e6ffda02c3f4a47299427e3efd8f7c`.
Tree [v1.1](../../data/processed/clean-tree-v1-1.json), schema candidate hiện hành,
ba PDF canonical, standards và protocol v4 được bind hash; resolver dùng đúng
node trong explicit Tree, không aggregate child hoặc đọc runtime bundle khác.
Không xem lại toàn bộ PDF trực quan trong lượt này. Page check chỉ là trong
node page-range, chưa chứng minh quote nằm đúng trang scan được khai báo.

Artifact run hoàn chỉnh (ignored, không commit):

- [Report](../../tmp/t111/qc-gold300-20261013/report.json).
- [Danh sách từng cờ theo ID/path/reason](../../tmp/t111/qc-gold300-20261013/issues.json).
- [Phiếu rà đầy đủ từng câu](../../tmp/t111/qc-gold300-20261013/review-packet.md).
- [Review sheet 300 PENDING rows](../../tmp/t111/qc-gold300-20261013/review-sheet.json).
- [Manifest/hash](../../tmp/t111/qc-gold300-20261013/manifest.json).

Các preview/run trước giữ riêng, không overwrite. SourceUse `DEVELOPMENT_REUSED`,
humanReviewed/heldOut/readyForFinal đều false, providerCalls0. SHA usage ledger,
prior questions và hồ sơ provenance được ghi trong manifest; không suy source
300 có nghĩa cả300 đã chạy inference. Không đọc scores để chọn câu/họ.

## Kết quả kỹ thuật C1 và các cờ C2–C4

| Kiểm tra | Kết quả | Giới hạn |
|---|---:|---|
| SchemaValidRate | 300/300 (100%) | Không chứng nhận đúng pháp lý. |
| EvidenceIntegrityRate | 541/541 (100%) | Node/doc/path/PDFhash/page-range/quote; không PDF visual/entailment. |
| Quote literal | 284/541 | Giữ nguyên text. |
| Quote whitespace-normalized | 257/541, thuộc174câu | Chỉ chuẩn hóa khoảng trắng; không đổi dấu/chữ/con số. |
| Claim/link integrity | 601claims,537supportOptions; không dangling hoặc ID lỗi | Kiểm tất cả AND groups, OR alternatives riêng; không ClaimSupportRate ngữ nghĩa. |
| Duplicate IDs/normalized exact questions | Không thấy | Khác wording/ID không chứng minh độc lập ngữ nghĩa. |
| Family inventory | 276families;22shared groups/46rows | Nhãn family là metadata, phải rà họ thực chất. |
| Near-question proxy trong300 | 0 cặp Jaccard≥0,85 khác normalized question | Không là semantic detector hoặc acceptance threshold. |
| Giao prior22dev +16T116 questions | 16 exact-question và16family overlaps | Cùng16candidate, không cộng thành32câu. Không thấy exact/family-ID overlap với dev22; topic/semantic giao vẫnPENDING. |
| Blocker kỹ thuật | 0 | Không có nghĩa C1/C2 semantic PASS. |

368issue records trên232caseIDs; nhiều cờ có thể thuộc cùngmẫu. 68câu không có
cờ máy vẫn PENDING như mọi mẫu khác. Không diễn giải số cờ thành tỷ lệ câu sai.
C1 ClaimSupport/AnswerCompleteness/CalculationAccuracy và C2 Applicability chưa
gán điểm. Không lấy các kết quả calibration T116 làm xác nhận 16gold gốc.

### Các nhóm cần rà riêng

**21 INSUFFICIENT_EVIDENCE:** pilot-020,040,098,099,100,196,197,198,199,200,
203,220,222,226,230,235,241,243,244,246,249. Đây là loại câu hợp lệ để kiểm
hallucination, không tự bị coi là lỗi vì evidence rỗng. Cần ghi corpus/hash,
phạm vi/trang/thuật ngữ đã tìm, các khoản gần nhất và lý do không đủ căn cứ;
search plan có sẵn không thay biên bản tìm âm tính đã thực hiện.

**11 CLARIFICATION:** pilot-019,039,095,096,097,191,192,193,195,217,240.
Rà xem từng fact thiếu thật sự thay đổi kết luận cá nhân, câu hỏi lại có tối thiểu
và đủ không; không ép trả lời có căn cứ khi chưa đủ dữ kiện.

**16 overlapT116:** pilot-001…009,012,013,014,015,016,017,018. Prior question
fixture lấy nguyên câu từ hai authored calibration fixtures, không từ judge
output. Giữ xuất xứ, không tự sửa family/wording để gọi là mới.

**Cờ scope pilot-181:** khai báo SINGLE_PASSAGE nhưng có2evidence cùng2022;
heuristic đếm evidence sinh cờ MULTI_PASSAGE_ONE_DOCUMENT. Đối chiếu metadata,
cảhai cùng Điều8/khoản1/điểmb, trang7–8: có thể vẫn là một passage pháp lý.
Đây không là kết luận nhãn sai, không auto-relabel. Rà nghĩa passage khi khóa.

**22 shared-family groups** (ID dưới đây đều mang prefix `pilot-`):

| Các ID cùngfamily | Các ID cùngfamily |
|---|---|
| 010,186 | 028,178 |
| 030,194 | 047,282 |
| 056,290 | 114,172 |
| 125,185 | 126,189 |
| 131,161 | 135,162 |
| 146,187 | 201,231 |
| 202,224 | 204,219 |
| 205,210,296 | 209,266 |
| 211,293 | 213,225,237 |
| 214,239 | 217,236 |
| 221,233 | 284,285 |

Không tự bỏ câu; nếu dùng train/dev/test thì group cùngfamily thực chất,
không coi 46rows là46quan sát độc lập chỉ vì khác wording.

## C3 — phân bố theo metadata

DIRECT77; SYNTHESIS_COMPARISON60; SCENARIO_CALCULATION131;
CLARIFICATION11; INSUFFICIENT_EVIDENCE21. Grounded268/non-grounded32.
Theo tổ hợp evidence:2010-only62,2014-only68,2022-only77,2014+2022=13,
cảba48,NONE32. Styles:NATURAL231,FORMAL64,ABBREVIATED5.
SourceForms PROSE261/EXCEPTION124/TABLE16/FORMULA5 có thể đồng xuất hiện;
không cộng thành mẫu số300 hoặc coi nhãn đã đúng nghĩa. Topic tự do không thay
bảng phủ chương/mục. Requested-years counts không đồng nhất với số version
thực cần trả lời vì có câu multi-version/missing-applicability.

## Cách tái lập

```powershell
uv run --locked --offline edu-law-eval benchmark-qc --candidates data/benchmarks/gold-300-candidates-v1.json --output-dir tmp/t111/my-fresh-run --prior-inputs data/benchmarks/development-v1.jsonl docs/evaluation/benchmark-qc-t116-prior-questions-v1.json --usage-ledger docs/evaluation/benchmark-usage-ledger-v1.json
```

Output phải mới. Không có live/reviewed flags. API thuần ở
`benchmark_qc.py`, file boundary/packet ở `benchmark_review.py`; CLI chỉ gọiAPI.
JSONSchema là dependency runtime đã khai báo/lock, type stub ởdev; không thêm
model hoặc đổi provider/embedding/retriever. Bản schema gốc không sửa.

## Verification và bước sau

RED→GREEN: API QC, packet, provenance/credential-path/drift gates có tests.
Mutation trong RAM đảo document equality:2testsFAIL đúng nguyên nhân, không sửa
file production. Eval410PASS; root2037PASS/1existingStarletteDeprecationWarning;
Ruff/mypy193filesPASS. Post-run17input/4artifact/2code hashes khôngdrift;
review-sheet300rows/21negativePENDING, reviewer null, source300CANDIDATE_UNREVIEWED.
Source300 và T116 legacy report/frozen-ai-v2manifest giữ hashes đãghi; không
overwrite cũ hoặc sửa judge/runtime. Manifest run SHA256
`0a49c6b94f39b75ac08b5ef1880198ba8c96d2f9733d87ecd0d35df93ae795db`.
Task T111A[x]; T111B và T111tổng[ ] vì chưa phê duyệt pháp lý/held-out.

Tiếp T111B: rà PDF/claim/applicability/exceptions/arithmetic cho mỗi câu, ghi
reviewer/quyết định/casehash và source-negative-search thực tế. Cần nguồn câu
mới được giữ riêng khỏi quá trình cải tiến nếu muốn tuyên bố held-out; random
split lại bộ300 đã dùng phát triển không xóa exposure. Chỉ khóa số lượng/phân
bố cuối sau người biên soạn phê duyệt, không theo phương pháp nào thắng.
T116quality/T109/C1/T117 giữ trạng thái và gate cũ; QC không mở live comparison.
