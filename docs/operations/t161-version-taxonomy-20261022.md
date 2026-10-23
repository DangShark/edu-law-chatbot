# T161A — Điều tra bộ nhãn phiên bản cho Legal Rule Graph v2 (22/10/2026, 0 LLM)

Quyết định liên quan: [ADR-0112](../decisions/0112-legal-rule-graph-v2-rule-chain.md). Đầu vào: ba Markdown trong
`data/interim_markdown/documents/` (qua citation tree serving, `treeSha256` `fd8e0d00…`), 571 alignment của
`legal-rule-graph-v1-20261018`, khảo sát [T160](t160-corpus-comparison-20261022.md) (do AI soạn, dùng làm nguồn ứng viên
và bộ kiểm tra, không phải nhãn chuyên gia). Script đo tạm trong scratchpad, không thuộc package; công thức ghi dưới để tái
lập. Không gọi LLM, không sửa nguồn.

## 1. Câu hỏi

User cần biết, giữa 2010/2014/2022, phần nào **cùng nghĩa nhưng đổi cách diễn đạt** và phần nào **đổi thực chất**, vì một
câu bổ sung ngắn có thể đổi kết quả áp dụng (T160 mục 6). LRG v1 chỉ có `changeType` ∈ {UNCHANGED, MODIFIED, SPLIT, MERGED,
ADDED, REMOVED} kèm `aspect` cho MODIFIED.

## 2. Phương pháp

Với 435 cặp Khoản đã ghép trong LRG v1 (nội dung Khoản gồm cả các Điểm con), so sánh token sau ba mức chuẩn hóa tất định:
(0) bỏ ký hiệu `1.`, `a)`; (1) thay thuật ngữ đã biết (`môn học`→`học phần`, `cơ sở đào tạo đại học`→`cơ sở giáo dục đại
học`, `bằng kép`→`học cùng lúc hai chương trình`); (2) thay mọi dẫn chiếu `điều/khoản/điểm N` bằng `<ref>`. Phần còn lại
chia theo: khác số liệu, khác chữ nhẹ (tỉ lệ giống `difflib` ≥ 0,9), khác nội dung. Đọc mẫu ngẫu nhiên (seed 7) từng nhóm.
Đếm Khoản không có cặp, alignment mức Điều so với 135 cặp Điều của T160, và cụm từ ủy quyền "theo quy định/hướng dẫn của …".

## 3. Kết quả

| Nhóm (435 cặp Khoản) | Số cặp | LRG v1 gán |
|---|---:|---|
| Giống hệt sau bỏ ký hiệu | 74 | UNCHANGED 74 |
| Chỉ khác thuật ngữ | 29 | UNCHANGED 29 |
| Chỉ khác số dẫn chiếu (đánh số lại) | 2 | UNCHANGED 2 |
| Khác chữ nhẹ (≥ 0,9) | 87 | UNCHANGED 28 / **MODIFIED 59** |
| Khác thực chất (ứng viên) | 243 | MODIFIED 228 / SPLIT 15 |

Trước khi chuẩn hóa dẫn chiếu, 199 cặp "khác số liệu"; sau chuẩn hóa còn 104 — **gần một nửa "đổi số" chỉ là đánh số lại
Điều/Khoản**.

Đọc mẫu nhóm "khác chữ nhẹ" thấy hai loại trộn lẫn mà nhãn nhị phân không tách được:

- **Cùng nghĩa, khác diễn đạt:** "coi là" → "tính như"; "các hành vi" → "những việc"; bỏ "của Đại học Quốc gia Hà Nội";
  "quy" → "qui".
- **Ngắn nhưng đổi thực chất:** thêm "giáo viên chủ nhiệm" vào đối tượng (2014 Đ31.2 → 2022 Đ34.2); bỏ giới hạn "sinh viên
  năm thứ ba trở xuống" (2010 Đ37.4 → 2014 Đ29.4, mở rộng đối tượng); "chủ nhiệm khoa" → "thủ trưởng đơn vị đào tạo" (đổi
  thẩm quyền).

Nhóm khác thực chất có các kiểu: đổi ngưỡng/thời hạn (rút học phần "chậm nhất 4 tuần" → "trong 2 tuần"); thêm nhánh điều
kiện "hoặc" (cảnh báo học vụ 2022); thêm điều kiện (hạ hạng: học lại > 5%); bỏ hệ quả ("coi như bỏ thi"); thêm/bỏ mục trong
danh sách (bỏ loại "chương trình chuẩn quốc tế"; thêm điểm P); đổi khóa áp dụng (QH2010 → QH2014); chuyển nội dung cụ thể
thành dẫn sang văn bản khác ("thực hiện theo quy định của ĐHQGHN"; cụm ủy quyền xuất hiện 5/5/10 lần ở 2010/2014/2022).

Khoảng trống của LRG v1:

| Hiện tượng | Số đo |
|---|---|
| Khoản không có cặp, không nhãn | 2010→2014: 86/221 Khoản cũ; 2014→2022: 21/179 Khoản mới; **0** nhãn ADDED/REMOVED |
| Mức Điểm | Không có alignment nào (T160 có ví dụ đổi điều kiện ở Điểm: 2014 Đ24.1.c ↔ 2022 Đ26.1.c) |
| Mức Điều | UNCHANGED cho 37/42 cặp 2014–2022 khớp T160, kể cả cặp đổi thực chất (Đ44→Đ47, Đ41→Đ44, Đ24→Đ26) |
| Tách/chuyển | 2014 Đ20 khoản 6 → 2022 Đ22 (T160): không có cạnh |
| Khía cạnh | Nhiều thay đổi gán `OTHER`; trộn cấu trúc (SPLIT) vào cùng trục với ngữ nghĩa |

LRG v1 xử lý đúng nhóm thuật ngữ/giống hệt và bắt được thay đổi T160 ở mức Khoản (ví dụ Đ44.7 → Đ47.7 MODIFIED
[CONDITION]). Vấn đề nằm ở thiết kế nhãn, không ở việc phát hiện thay đổi lớn.

## 4. Bộ nhãn đề xuất: hai trục độc lập + bản đồ thuật ngữ

Mỗi cạnh phiên bản nối **đơn vị quy phạm** (Khoản hoặc Điểm; Điều chỉ khi không chia Khoản) và, khi có, thẻ quy tắc tương
ứng. Nhãn gồm:

### Trục S — tương ứng cấu trúc (vị trí)

| Nhãn | Ý nghĩa | Bằng chứng |
|---|---|---|
| `SAME_SLOT` | Cùng vị trí tương đối (số có thể giữ hoặc đổi theo Điều cha) | đa số cặp |
| `RENUMBERED` | Cùng nội dung, đổi số Điều/Khoản/Điểm trong cùng chủ đề | 2014 Đ20 k7/8 → 2022 Đ21 k6/7 |
| `MOVED` | Chuyển sang Điều/chủ đề khác | 2014 Đ20 k6 → 2022 Đ22 |
| `SPLIT` / `MERGED` | 1 → n / n → 1 | 2010 Đ57 → 2014 Đ46 + Đ47 |
| `ADDED` / `REMOVED` | Chỉ có ở bản mới / bản cũ | 86 + 21 Khoản không cặp |
| `DELEGATED` | Nội dung cụ thể thay bằng dẫn sang văn bản/đơn vị khác — không được coi là bỏ | cụm ủy quyền 5/5/10 |

### Trục N — hiệu lực quy phạm (nghĩa)

| Nhãn | Ý nghĩa |
|---|---|
| `IDENTICAL` | Giống hệt sau bỏ ký hiệu |
| `REWORDED` | **Cùng nghĩa, khác diễn đạt** — kèm lý do: `TERMINOLOGY`, `REFERENCE_RENUMBER`, `LIST_FORMAT`, `STYLE`, `ORG_NAME`, `CLARIFICATION` |
| `AMENDED` | **Đổi thực chất** — danh sách thay đổi, mỗi mục có `aspect`, `direction`, trích dẫn trước/sau |
| `UNCERTAIN` | Không đủ căn cứ phân loại; chờ rà, không đoán |

`aspect` (đối tượng thay đổi): `SUBJECT_SCOPE` (ai/trường hợp áp dụng), `CONDITION`, `THRESHOLD` (số lượng, giới hạn, tỷ
lệ), `TIMING` (thời hạn, thời điểm), `CONSEQUENCE`, `AUTHORITY` (ai quyết định), `PROCEDURE`, `ENUMERATION` (mục trong
danh sách), `DEFINITION`, `APPLICABILITY` (khóa/hình thức đào tạo áp dụng).

`direction`: `ADDED_ITEM`, `REMOVED_ITEM`, `WIDENED`, `NARROWED`, `STRICTER`, `LOOSER`, `REPLACED` (không so sánh được
lỏng/chặt).

**Quy tắc tổng hợp:** nhãn N của Điều = nhãn mạnh nhất của các đơn vị con (`AMENDED` > `UNCERTAIN` > `REWORDED` >
`IDENTICAL`); Điều có bất kỳ đơn vị con `ADDED`/`REMOVED`/`MOVED` thì không được `IDENTICAL`. Khắc phục lỗi 37/42 của v1.

### Bản đồ thuật ngữ xuyên phiên bản (dùng chung với lớp khái niệm L2)

`TERM_EQUIVALENT` giữa cụm từ (có trích dẫn hai phía), ví dụ `môn học ≡ học phần`, `bằng kép ≈ học cùng lúc hai chương trình
đào tạo`. Một cặp chỉ được gán `REWORDED/TERMINOLOGY` khi mọi khác biệt nằm trong bản đồ này. Đổi tên có thể mang đổi nghĩa
(ví dụ "bảng điểm" → "phụ lục văn bằng") thì không vào bản đồ tự động mà để LLM + rà soát quyết định.

## 5. Vì sao hai trục

- Một cặp có thể vừa `MOVED` vừa `REWORDED` (chuyển Điều nhưng giữ nghĩa) hoặc `SAME_SLOT` + `AMENDED`. V1 buộc chọn một.
- Câu hỏi so sánh của sinh viên cần trục N ("có thay đổi gì không, thay đổi thế nào"); dẫn đường retrieval và trích dẫn cần
  trục S ("ở bản mới nằm ở đâu").
- `REWORDED` cho phép bộ sinh trả lời "nội dung giữ nguyên, chỉ đổi cách diễn đạt" có căn cứ — đúng nhu cầu user nêu — thay vì
  im lặng hoặc nói sai là "đã sửa".

## 6. Giới hạn

- Ngưỡng 0,9 và bản đồ thuật ngữ ban đầu chỉ dùng để **khảo sát và sinh ứng viên**, không quyết định nhãn.
- Không đánh giá độ đúng từng nhãn v1 bằng chuyên gia; con số "MODIFIED trên khác chữ nhẹ" cho thấy nhãn không nhất quán,
  không phải tỷ lệ sai đã kiểm.
- T160 do AI soạn; dùng làm ứng viên và bộ kiểm tra hồi quy, không thay nhãn chuyên gia.
