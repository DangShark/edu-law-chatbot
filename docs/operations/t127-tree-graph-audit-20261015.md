# T127 — Rà Tree/Graph thực phục vụ và sửa quan hệ theo nguồn

Ngày15/10/2026. User ủy quyền review và sửa lỗi. **SCOPED_REVIEW_COMPLETE /
SOURCE_GRAPH_CORRECTIONS_ACTIVE / TECHNICALLY_VERIFIED**. Không gọi provider/judge, không
đổi gold300/corpus/scorer hoặc cải tổ answerability. Rà do AI được user giao,
không phải chứng nhận pháp lý của con người hoặc duyệt ngữ nghĩa toàn graph.

## Dữ liệu thực dùng và nguồn gốc

Config `configs/retrieval/bookrag-v1.yaml` được `workflow/runtime.py` đọc bởi
API/runtime, SourceResolver và common-baseline consumers. Trước audit trỏ
`data/indexes/bookrag-aiteamvn-2048-v1/`; sau sửa trỏ
`data/indexes/bookrag-aiteamvn-2048-v1-reviewed-20261015/`.

Đây là bundle nhập BookRAG, không phải `processed/clean-graph-v4-2.json` hoặc v5.
Tree nhập/native records đã so với citation tree và bộ `clean-tree-v1-1.json`.
Hybrid vẫn index`standard-v1-3`, AITeamVN/Vietnamese_Embedding pinned2048.
Importer kiểm trùng ID/text/parent/order/provenance giữa native và published tree;
load_bundle kiểm hashes/canonical sources/mapping/evidence. Kiểm đó không chứng
minh cạnh đúng nghĩa: audit lần này tìm được cạnh sai dù loader ban đầu PASS.

## Phạm vi và kết quả kiểm

| Phép kiểm | Phạm vi | Kết quả |
|---|---:|---|
| Tree records và native crosswalk/content/parent |1.513|0 integrity findings bổ sung |
| Citation tree và hierarchy/text/order |1.513|khớp records; 164Điều gồm9Điều quyết định |
| Graph nodes / toàn bộ edges |3.667 /6.390|identity/alias/offset/sourceIDs kiểm hết |
| Entity–Tree mapping pairs |3.979|bidirectional/doc/name/globalID checks đạt |
| Evidence entries node/edge |2.508 /2.753|offset/quote checks đạt; không là entailment |
| Rà nghĩa nhóm quan hệ rủi ro |112|98REFERS_TO,12EXCEPTION_TO,2SUPERSEDES |
| Rà text mẫu phân tầng |54|6mỗi relation×document ở3loại còn lại |
| Visual canonical PDF |49trang|cạnh sửa, table/formula và text anomalies |

54mẫu chọn ổn định bằng hash `T127-20261015 + edgeKey`, trước khi gán disposition
cho mẫu.112+54=166cạnh có rà text nghĩa;2.560cạnh còn lại **chưa rà nghĩa riêng**.
Không lấy11lỗi/166 để suy ra tỷ lệ sai toàn graph; nhóm112được chọn theo rủi ro.
Các statuses cũ còn nguyên; chỉ11decisions sửa có ledger. Xem
[`semantic-review-coverage.json`](../../data/reports/t127-tree-graph-audit-20261015/semantic-review-coverage.json).

## Các lỗi đã sửa

| Nhóm | Số cạnh | Bằng chứng và xử lý |
|---|---:|---|
| Hạ hạng2010 |2|Điều52(4) chỉ Xuất sắc/Giỏi; target cũ Khá/Trung bình. Retarget52(2)(a)/(b); PDFp50. |
| Hạ hạng2014/2022 |2|44(7)/2014 và47(7)/2022 target cũ khoản6 về văn bằnghai. Retarget khoản5 xếp hạng thông thường; PDF2014p45–46/2022p50. |
| Ngoại lệ kỷ luật thi |3|40(10)(b)/2010,32(4)(b)/2014,35(4)(b)/2022 nối sang điểm(a) khiển trách; ngoại lệ thuộc chính quy tắc cảnh cáo ở(b). REJECT liên kết sai; giữ nguyên text ngoại lệ. |
| Ngoại lệ nối khoản liền trước |1|38(9)/2022 không lập ngoại lệ riêng cho vắng thi38(8). REJECT; PDFp41. |
| Dẫn luật ngoài corpus thành nội bộ |1|10(1)/2022 trích khoản22/Điều1 Luật sửa đổi; target cũ Điều1 quy chế. REJECT; PDFp9. |
| Suy diễn tham chiếu document |2|“Phát huy hiệu quả hợp tác quốc tế”11(5)/2014,12(5)/2022 không chứa reference tới quy chế. REJECT; PDFp11củahai bản. |

Tổng **4RETARGET +7REJECT**. REJECT không xóa rawedge; loader đã có policy bỏ
REJECTED. Retarget giữ lịch sử edge key và lưu target cũ trong review_record.
Không tạo document ngoài corpus hoặc tự tạo quy tắc pháp lý, không dùng gold IDs.
Đây là sửa dữ liệu theo nguồn, không phải luật xử lý riêng câu hỏi trong code.
[`review-decisions.json`](../../data/reports/t127-tree-graph-audit-20261015/review-decisions.json)
có đầy đủ11edge IDs, targets cũ/mới, nguồn, trang và lý do.

Authored ledger để version/rebuild nằm ở
`configs/data/bookrag-source-review-20261015.json`, cùng bytes/hash với receipt
ở datareports/bundle. Các thư mục datareports/indexes bị Git-ignore theo policy;
bundle/receipts cần được sao lưu cùng workspace. Không force-add dữ liệu sinh,
stage/commit/push hoặc sửa các thay đổi chưa commit có trước của user.

## Tree/source alignment và giới hạn

Kiểm4.190nonblank fragments so pagesMarkdown:4.169khớp sau NFC/alphanumeric,
21candidate khác biệt được xem lại các trang liên quan. Kiểm3.469fragments so
textPDF2010 và bản text hỗ trợ2022(+1trang):3.448khớp,21candidate (12tableheaders,
4LaTeXformulas,3text differences và2editorialwordvariants). Đây là phép lọc bất
thường; bỏ dấu câu/khoảng trắng không chứng minh số học, bảng hoặc literal quote.
2022textsupport không là PDFcanonical thứtư; kiểm scan trực quan ở các trang chọn.
2014là scan nên không báo text-layer match giả. Các khác biệt giữa MD cũ và tree
có sửa OCR/format trước đây; trên các spans được xem chưa xác định lỗi nội dung
điều kiện/ngưỡng mới cần viết lại tree. Không suy ra toàn bộ158trang đã visual.

Ba node có chữ `Hạ bậc công tác` trong published tree, trong khi PDF hiển thị
`Hạ tầng công tác`:2010Điều45(3)/p45,2014Điều37(3)/p38,2022Điều40(3)/p43.
Ghi [`literal-variants.json`](../../data/reports/t127-tree-graph-audit-20261015/literal-variants.json),
giữ normalization đã publish; không tự sửa chính tả PDF hoặc coi các quote này
là nguyên văn glyphPDF. Exact-literal migration cần tree/index release đồng bộ
riêng; **giới hạn này còn tồn tại**, không được gọi tree đạt100%literalPDF.

49trang visual:2010{8,31,35,39,45,46,47,50};
2014{1,3,8,11,12,13,14,16,22,25,30,32,33,34,36,37,38,40,41,44,45,46};
2022{1,7,9,10,11,12,27,28,29,32,36,37,41,43,44,46,49,50,52}.
Các fragment2014trang48–50vắng là mục lục, không phải mất3trang quy phạm.
Chín blank page-separator fragments ngoài page range không có nội dung citation;
không nới citation range chỉ để đưa dấu phân trang rỗng vào.

## Release, consumers và tái lập

New graph SHA256 `8C17D33A08D9D9818711107DE57B09A2D6739615CB611E2911EEA63F13E6E77C`.
New manifest SHA256 `9DD526C606D9022492E3F84A87F0C2874107DB1D1E96E5A92E553D64C298E2C8`.
Old manifest vẫn `875B28B7B081873D6D79FA55363CC2C295E39A31671E900688E8AE6B30BC1FC4`.
Tất cả old protected hashes giữ; citation tree, native records, crosswalk, mapping
và vectors byte-identical.3.664entity vectors/726family vectors cùng IDs/text;
không re-embed dữ liệu không thay đổi. Toàn164Hybrid articles và1.513own-source
lookups đã đối chiếu,11decisions không còn target sai trong serving edges.
Serving:3.667nodes/**2.719active semantic edges**, raw2.726cạnh còn đểaudit.

Native/common Hybrid, Hierarchy và Adaptive runtime nhận pointer từ config;
không thay route/prompt/verifier/scorer. Các modern protocol builders đọc config.
Old T118, T117B2c controls và legacy retrieval-comparison helpers còn hardcode
bundle cũ: chỉ dùng hồ sơ lịch sử, không được dùng freeze mới để chấm bản này.
New comparisons phải pin config+newmanifest, không tiếp tục frozen/budget cũ.
Process đang chạy cần restart API để nạp bản sửa; không dừng process của user.

Report inputs: `baseline-audit.json`, `corrected-audit.json`,
`consumer-verification.json` cùng thư mục report. API audit `inspect_release(root,
config)` không network; publisher `publish_graph_review(root, oldconfig, ledger,
newdirectory)` yêu cầu newpath dướidata/indexes, pinoldgraphhash/targets/evidence,
stage→validate→atomicrename. Không overwrite old release/config trong publisher.
Rollback pointer về bundle cũ theo ADR0091 và restart API; không xóa artifacts.

## Verification và ý nghĩa đối với điểm số

32focused testsPASS, gồm RED tái hiện offset/mapping sai, stale review,
crossdoc/selfloop retarget và fault-injection copy/finalvalidation. Review độc lập
phát hiện atomicity của publisher, đã sửa với2faulttestsRED→GREEN; in-memory
mutation bỏ expectedTarget guard bị test bắt. RuffpackagesPASS; mypy235filesPASS;
activebookrag-verifyPASS. Rootregression **2.919PASS**,1existingStarlette/httpx
deprecation warning,156seconds. Không suppress warning hoặc đổi dependency.
Lần focused đầu dùng basetemp có parent chưa tồn tại gây6setup errors; đổi sang
thư mục test mới trực tiếp dưới tmp,32testsPASS; không sửa assertions/skiptest.

Kết thúc đợt này với49trang đã visual và166cạnh đã rà text.2.560cạnh chưa rà
nghĩa riêng/3literalvariants còn là giới hạn minh bạch, không được dùng chữ
reviewcomplete để gán full semantic approval hoặc100%verbatim cho bundle.

Không có Qwen/DeepSeek calls; không retrieval/judge score mới. Các lỗi graph có
thể làm sai mở rộng/ranking, nhưng chưa đo ảnh hưởng nhân quả tới T121A/T121B.
Tree chung cũng có thể là nguồn lỗi chưa được mẫu review bao phủ. Đồng thời,
lỗi initial clarification và model dùng sai điều kiện không được11cạnh này
giải thích hết. Mục tiêu Adaptive vượtbaseline và T109/T116quality vẫnOPEN.
