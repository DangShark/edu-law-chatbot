# ADR-0091 — Sửa graph theo nguồn, giữ immutable bundle cũ

**Historical release:** runtime pointer và coverage hiện đã được
[ADR0092](0092-full-source-reviewed-bookrag-graph.md) supersede ngày 15/10/2026.
Các số liệu/giới hạn/verification T127 bên dưới được giữ nguyên như hồ sơ lịch sử.

15/10/2026. **ACCEPTED_USER_DELEGATED_DATA_CORRECTION / ACTIVE_VERIFIED.**
User giao review Tree/Graph đang dùng và cho phép sửa lỗi có chứng cứ. Đây là
sửa dữ liệu, không duyệt prototype answerability mới hoặc batch model mới.

## Bằng chứng và quyết định

T127 kiểm toàn bộ record/identity/offset/hash; rà text112cạnh rủi ro và54cạnh
phân tầng, đối chiếu49trang PDF. Có11cạnh ngữ nghĩa sai:4retarget hạ hạng tốt
nghiệp,7reject (tham chiếu luật ngoài corpus bị nối nội bộ,2tham chiếu suy diễn,
3ngoại lệ kỷ luật nối sai hành vi,1ngoại lệ nối khoản liền trước không có căn cứ).
Ledger đầy đủ tại `data/reports/t127-tree-graph-audit-20261015/review-decisions.json`.

Publish `bookrag-aiteamvn-2048-v1-reviewed-20261015` rồi config runtime trỏ bản
này; giữ `bookrag-aiteamvn-2048-v1` nguyên byte để replay/rollback. Source graph
giữ7cạnh REJECTED để audit; serving loader bỏ chúng.4cạnh corrected có provenance
`USER_DELEGATED_AI_REVIEWED`, không phải human legal certification. Không relabel
2.715cạnh còn lại thành đã duyệt. Giữ3667entity/1513tree records/3979mappingpairs;
citation tree và vectors không đổi byte nên không chạy embedding lại.

## Tương thích và giới hạn

Hybrid index vẫn `standard-v1-3`/AITeamVN2048. Runtime kiểm chung tree hash; nguồn
và public citation không đổi. Modern v6/branch-ablation/question-bound freeze
builders lấy bundle từ config. Các T118/T117B2c/old retrieval diagnostic helpers
còn pin cứng tên bundle cũ là historical-only cho dữ liệu cũ; chưa được dùng để
freeze/đo release này. Frozen results/counters/gold/scorer không sửa.

Root tests/lint/types và active loader phải đạt trước bàn giao. Graph correction
không chứng minh retrieval hoặc judge tăng; T109/T116 và superiority vẫn OPEN.
Tree có ba cách biên tập `Hạ bậc` khác chữ `Hạ tầng` trong bản PDF; ledger/report
ghi literal-citation caution, không tự chỉnh chính tả nguồn hay chứng nhận text
toàn corpus nguyên văn. Rà nghĩa graph chỉ có phạm vi nêu, không full-edge approval.

Verification15/10:2919rootPASS/1existingwarning;32focusedPASS; RuffpackagesPASS,
mypy235filesPASS; activebookrag-verify2719edgesPASS. Oldbundle/source/gold hashes
giữ nguyên; SourceResolver1513nodes/Hybrid164articles/vectors726families/3664entities
được kiểm tương thích. Không provider calls hoặc quality-score promotion.

Rollback: đặt `bundlePath` trong `configs/retrieval/bookrag-v1.yaml` về
`data/indexes/bookrag-aiteamvn-2048-v1`, khởi động lại API. Không xóa bản sửa hoặc
đổi manifest cũ. Process đang chạy cần restart để nạp pointer mới.
