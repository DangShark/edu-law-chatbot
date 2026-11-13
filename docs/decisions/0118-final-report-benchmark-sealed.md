# ADR-0118: Benchmark báo cáo cuối — 300 câu mới, soạn và niêm phong ngoài repo (T168)

Trạng thái: ACCEPTED (user 28/10/2026 chốt vai trò và 5 điều kiện; user 03/11/2026 chốt cách soạn, kích thước, nơi lưu,
cách rà). Task: T168 trong `tasks/todo.md`. Không đổi taxonomy ADR-0114, thước đo ADR-0117 hay judge hiện hành. Bộ v2.4-200
do user dựng ngày 02/11 không dùng làm benchmark cuối: 164/166 câu có căn cứ là câu v2.3 viết lại (QC 03/11, `tasks/todo.md`
BM-v2.4).

**13/11/2026, SUPERSEDED phần benchmark cuối:** user bỏ `final-candidate-10` khỏi phép đo cuối; benchmark cuối là capability-v1 theo
[ADR-0121](0121-capability-benchmark-and-final-baselines.md). Hồ sơ niêm phong và commitment giữ nguyên làm lịch sử.

## Bối cảnh

- v2.3 (300 câu) là bộ phát triển: toàn bộ 300 câu đã dùng để phân tích lỗi và tinh chỉnh, nên số đo trên đó không phải kết
  quả kiểm tra độc lập. Quyết định 28/10: kết luận chính thức lấy từ một bộ câu mới, đủ 5 điều kiện: (1) đóng băng hệ thống
  trước khi người tinh chỉnh thấy câu mới; (2) câu không chỉnh sửa hoặc chép từ v2.3, khác questionFamily; (3) cùng taxonomy,
  phân bố tương tự; (4) gold rà theo cùng chuẩn; (5) cùng thước đo ADR-0117 và judge.
- 03/11 hệ thống chưa đóng băng (còn quyết định self-consistency, căn profile, ADR, commit). Các phiên agent tinh chỉnh
  đọc và tìm kiếm trong toàn repo, nên đặt nội dung câu trong repo sẽ phá điều kiện (1).

## Quyết định

1. **Người soạn:** agent soạn theo ủy quyền của user ngày 03/11, từ text Tree `clean-tree-v1-2` (ánh xạ trang canonical).
   Phiên soạn và phiên rà đã đọc nội dung nên **không được dùng để tinh chỉnh hệ thống**. Câu được chọn theo độ phủ corpus
   và taxonomy, không theo điểm mạnh/yếu của hệ thống nào, và không chạy hệ thống nào trên câu mới trước khi đóng băng.
2. **Niêm phong:** file soạn, dataset, manifest và gói duyệt chỉ nằm ở `D:/KLTN/benchmark-final-sealed/` (ngoài repo).
   Repo chỉ giữ code dựng/QC (test dùng fixture tổng hợp, không chứa câu thật) và file cam kết
   `data/benchmarks/final-benchmark-v1.commitment.json` (sha256 dataset/manifest, số câu theo nhóm, ngày khóa). Chỉ chép
   dataset vào repo sau khi user ghi nhận đóng băng hệ thống; sha256 phải trùng cam kết.
3. **Kích thước và phân bố (sửa 08/11/2026):** 265 câu: số câu từng kiểu như v2.3 nhưng **bỏ CLARIFICATION** (user tắt module
   hỏi lại, T164-F) và **bỏ OUT_OF_SCOPE** (user quyết định): INSUFFICIENT_EVIDENCE 20, L1 62, L2 46, R1 31, R2 23, R3 29, R4 36,
   R5 18. Câu có căn cứ chia tương đối đều ba văn bản. (Trước đó: 300 câu, rồi 285 câu.) Khi so với số v2.3, loại cả hai nhóm
   khỏi v2.3 cho cùng phạm vi. Hệ thống vẫn giữ nhánh `GENERAL_LLM`, nhưng benchmark cuối không đo nhánh này.
4. **Mã câu và schema:** giữ schema v2 (`answer-gold-candidate-v2`) để harness và judge dùng nguyên. `caseId`
   `bench-501…bench-800`, `sourceCaseId` `new-501…new-800`, để không trùng mã nào của v2–v2.4. questionFamilyId tiền tố
   `family-f1-`. Không có split dev/held-out: toàn bộ là tập kiểm tra, chạy một lần sau khi đóng băng.
5. **Tính mới (điều kiện 2), builder kiểm tự động trên mọi bộ lịch sử** (v1 archive, development-v1, v2, v2.1, v2.3,
   v2.4-200):
   - N1: không câu nào có tập node evidence trùng hệt một câu lịch sử;
   - N2: mỗi câu có căn cứ có ít nhất một node chưa từng là evidence, hoặc mọi câu lịch sử dùng chung node đều hỏi ý khác
     (ghi trong gói rà). Mục tiêu ≥ 50% câu có căn cứ chứa node chưa từng dùng;
   - N3: độ giống câu hỏi (Jaccard 4-gram ký tự) với mọi câu lịch sử < 0,5; cặp ≥ 0,4 được rà tay;
   - N4: chủ đề OOS/INSUFFICIENT và kịch bản CLARIFICATION khác các câu hành vi lịch sử.
   - Cách hiểu "hỏi ý khác" ở N2 (user chốt 03/11 sau khi đo sức chứa: quy tắc chặt chỉ cho ~230–250 câu): cấm câu diễn
     đạt lại hoặc cùng kịch bản với câu lịch sử, và cấm câu hỏi lại đúng sự kiện mà câu lịch sử cùng văn bản đã hỏi. Cho phép
     câu tình huống hoặc tính toán mới trên quy tắc đã từng được hỏi, nếu dữ kiện, cách suy luận và đáp án khác câu lịch sử.
     Mục tiêu ≥ 70% câu có căn cứ chứa node chưa từng dùng; tỷ lệ thực tế được ghi trong manifest và báo cáo kết quả.
6. **Chuẩn gold (điều kiện 4):** trích dẫn nguyên văn node Tree, trang tính theo fragment; phép tính R4 kiểm bằng biểu thức
   trong file soạn và được builder tính lại; khóa/năm quy chế suy được từ câu hỏi (QH2010–2013 → 3079/2010, QH2014–2021 →
   5115/2014, từ 2022 → 3626/2022 theo điều hiệu lực); câu INSUFFICIENT được xác nhận vắng bằng tìm trên toàn Tree; câu
   CLARIFICATION chỉ dùng khi các khả năng còn thiếu cho đáp án khác nhau thật. Mọi câu có ít nhất một prohibitedClaim.
7. **Câu chữ:** tiếng Việt tự nhiên như sinh viên/cán bộ hỏi; không nêu hành vi kỳ vọng ("chưa nói khóa, có kết luận được
   không"), không nêu số Điều/Khoản trừ nhóm FORMAL (≤ 10%), không lộ đáp án hoặc giả định sẵn kết luận, số liệu hợp lý,
   một đáp án bảo vệ được.
8. **Rà:** QC tự động + tự rà lượt 2 theo checklist; một agent ngữ cảnh mới (không phải người soạn) rà toàn bộ 300 câu đối
   chiếu Tree; sửa theo phát hiện; user duyệt mẫu ngẫu nhiên có seed ~60 câu trước khi khóa. Câu không sửa được thì thay
   bằng câu mới cùng kiểu, không hạ chuẩn.

## Thực hiện (khóa 08/11/2026 ở final-candidate-10, 265 câu — hiện hành)

Bộ đã khóa: `D:/KLTN/benchmark-final-sealed/build/final-candidate-10`, cam kết ở
`data/benchmarks/final-benchmark-v1.commitment.json` (`status: LOCKED`; dataset sha256
`8899aa72f580171505b5e6c93262b36eeebe69b8656fb14156c1823903b8a774`, manifest
`cf2c5c9ac006ee57579f2c65c4353476ff916ba4e77e41ca259da445f2025043`). Là bản 9 bỏ 20 câu OUT_OF_SCOPE (bench-630,
bench-747…bench-765, chuyển sang `authoring-excluded/`); 265 câu còn lại trùng byte bản 9, nên kế thừa các lượt duyệt
(`review/out-of-scope-removal/verification.json`). Đúng mục 3 (sửa 08/11); 225/245 câu có căn cứ chứa node chưa dùng; ngoại lệ
phân bố văn bản giữ nguyên (3079 98 / 5115 54 / 3626 62 / liên văn bản 31). Hash 61 hồ sơ trong cam kết; bản 9, 8, 6, 5, 3 ở
`supersedes`. Các mục dưới là lịch sử.

### Thực hiện (khóa 08/11/2026 ở final-candidate-9, 285 câu) — SUPERSEDED cùng ngày

Bộ đã khóa: `D:/KLTN/benchmark-final-sealed/build/final-candidate-9`, cam kết ở
`data/benchmarks/final-benchmark-v1.commitment.json` (`status: LOCKED`; dataset sha256
`f98abc8621af49d5177b94b3cc11a8a3d778365579bb4034ca8b3a36add6cdcd`, manifest
`017d6bb44a4973d4a7e1ba22589af3ebfdf46f5f79af3b1a27cbf3251bd57e02`). Là bản 8 bỏ 15 câu CLARIFICATION (bench-766…bench-780,
chuyển sang `authoring-excluded/` để truy vết); 285 câu còn lại trùng byte bản 8 nên kế thừa các lượt duyệt của bản 8
(`review/clarification-removal/verification.json`). Builder: `FINAL_TARGETS` bỏ CLARIFICATION. Đúng mục 3 (sửa 08/11);
225/245 câu có căn cứ chứa node chưa dùng; ngoại lệ phân bố văn bản giữ nguyên (3079 98 / 5115 54 / 3626 62 / liên văn bản
31). Hash 59 hồ sơ trong cam kết; bản 8, 6, 5, 3 ở `supersedes`. Các mục dưới là lịch sử.

### Thực hiện (khóa 07/11/2026 ở final-candidate-8, 300 câu) — SUPERSEDED 08/11

Bộ đã khóa: `D:/KLTN/benchmark-final-sealed/build/final-candidate-8`, cam kết ở
`data/benchmarks/final-benchmark-v1.commitment.json` (`status: LOCKED`; dataset sha256
`2fb4652a16dc9540406b4d9709db2e2c52384cc20d8e57bc21f907f9e0c0f359`, manifest
`e037b0a613db4ec7796212a950d64bf6022f66ebf8d55b8276daab3e7afac5d7`). Đúng mục 3 về số câu từng kiểu; 225/245 câu có căn cứ
chứa node chưa dùng; ngoại lệ mục 3 vẫn áp dụng (3079 98 / 5115 54 / 3626 62 / liên văn bản 31). Sau bản 6: phản biện của một
người làm luật, duyệt `review/audit7-fixes/` (5 ACCEPT, 2 FIX đổi nhãn 504, 560) và `review/audit8-fixes/` (4 ACCEPT, gồm 2
câu thay 723, 743 để giữ phân bố). Hash 57 hồ sơ duyệt nằm trong cam kết; bản 6, 5, 3 ở `supersedes`. Các mục dưới là lịch sử.

### Cập nhật 07/11/2026 — mở khóa bản 6 sau phản biện chuyên gia (đã khóa lại ở bản 8, xem trên)

User mở khóa sau phản biện của một người làm luật trên 100 câu bản 6: REJECT 504, 778, 800 (đối chiếu Tree: 800 đúng — đáp án lủng củng; 504 đúng một phần — 'khối 2, 3, 4' để trơn, nhưng quy chế không liệt kê môn cụ thể; 778 không đúng chỗ — không có phép tính GPA). Rà 297 câu còn lại theo cùng dạng → thêm 556, 560 (chú giải mục b, c khoản 3 Điều 6, thêm evidence 6.3.b/c), 637 (diễn giải điểm a, b, c khoản 3 Điều 36), 780 (câu liệt kê đợt xét). Không đổi nhãn, không thay câu, không nới chuẩn. Bản sửa `build/final-candidate-7` (dataset sha256
`50d2a7b7c7efe4ddf85f1f6439dfdf31fafe5a83069eff5bbe4a3e6e0b7a148b`); cam kết chỉ ghi lại khi user duyệt `review/audit7-fixes/`
không còn FIX. Mục dưới (bản 6) bị thay thế, không dùng để chấm.
Duyệt bản 7 (`review/audit7-fixes/`): 5 ACCEPT, 2 FIX — 504 phải nêu tên khối 2–4 nên L1→L2; 560 bắt buộc đọc dẫn chiếu 6.3.b/c nên R5→R2 (trait R5). Để giữ phân bố, thay 723 (L2 2010, mọi node đã dùng) bằng L1 2014 (khoản 1 Điều 38) và 743 (R2 2010, cùng khuôn 705) bằng R5 2014 (khoản 2, 3 Điều 43, khoản 8 Điều 44) → `build/final-candidate-8` (dataset sha256 `2fb4652a16dc9540406b4d9709db2e2c52384cc20d8e57bc21f907f9e0c0f359`): 0 chặn/schema, đúng phân bố, 225/245 có node chưa dùng, văn bản 3079 98 / 5115 54 / 3626 62 / liên văn bản 31. Gói `review/audit8-fixes/` (4 câu) chờ user duyệt.

## Thực hiện (khóa 04/11/2026 ở final-candidate-6; user chốt 05/11/2026) — SUPERSEDED 07/11

Bộ đã khóa: `D:/KLTN/benchmark-final-sealed/build/final-candidate-6`, cam kết ở
`data/benchmarks/final-benchmark-v1.commitment.json` (`status: LOCKED`; dataset sha256
`7baa06be7debc051022310e58f53b9958cfe4f1100207f699c4571beee3ea94d`, manifest
`f9a5bffb9a9c99c203af73ddf53645af570b9213837f6e0b11c56ed1c116e0b7`). Đúng mục 3 về số câu từng kiểu; 224/245 câu có căn cứ
chứa node chưa dùng; ngoại lệ mục 3 vẫn áp dụng (3079 100 / 5115 52 / 3626 62 / liên văn bản 31). Lượt rà cuối: user duyệt 6
câu sửa (`review/audit5-fixes/`) và rà lại toàn bộ 300 câu bản 6 (`review/full-audit-v6/`): 300 ACCEPT, 0 FIX. Hash 43 hồ sơ
duyệt nằm trong cam kết; bản 5 và bản 3 ghi trong `supersedes`. Các mục dưới là lịch sử.

### Cập nhật 04/11/2026 (sau khóa lại) — rà lại toàn bộ bản 5 (đã khóa ở bản 6, xem trên)

User rà lại đủ 300 câu `final-candidate-5` (`review/full-audit-v5/`): 294 ACCEPT, 6 FIX (thiếu câu dẫn hậu quả/mức kỷ luật ở
531, 547, 695; trích thiếu chủ thể ở 562; claim 659 bỏ điều kiện; đáp án 772 coi còn hạn là được rút). Bản khóa dưới đây bị
thay thế, không dùng để chấm. Sửa đúng theo đề xuất của lượt rà → `build/final-candidate-6` (dataset sha256
`7baa06be7debc051022310e58f53b9958cfe4f1100207f699c4571beee3ea94d`); cam kết chỉ ghi lại khi user duyệt `review/audit5-fixes/`
không còn FIX.

### Thực hiện (khóa lại 04/11/2026 ở final-candidate-5) — SUPERSEDED cùng ngày

Bộ đã khóa: `D:/KLTN/benchmark-final-sealed/build/final-candidate-5`, cam kết ở
`data/benchmarks/final-benchmark-v1.commitment.json` (`status: LOCKED`; dataset sha256
`c188f59c1b0bf72d1d7b6d5cfbc8329528906430a5ff0676b13c419f3912c044`, manifest
`850da7c04a7ac07e28a9f46adf3083f1eb209891ca4445a4f4b7e3c7e51fe851`). Đúng mục 3 về số câu từng kiểu; 224/245 câu có căn cứ
chứa node chưa dùng. Ngoại lệ mục 3 vẫn áp dụng: 3079 100 / 5115 52 / 3626 62 / liên văn bản 31. Ngoài các bước rà của
bản 3 (bên dưới), user rà toàn bộ 300 câu và duyệt lại các câu sửa qua hai lượt đến khi không còn FIX (`review/full-audit-v3/`,
`review/audit3-fixes/`, `review/audit4-fixes/`); hash các hồ sơ này nằm trong cam kết. Các mục dưới đây là lịch sử.

### Thực hiện (03/11/2026) — SUPERSEDED 04/11

Bộ đã khóa: `D:/KLTN/benchmark-final-sealed/build/final-candidate-3`, cam kết ở
`data/benchmarks/final-benchmark-v1.commitment.json` (dataset sha256 `5cb04730717f3d91ff2f2b1f2318135bd8a2c29c820ae9fd6ad44911b3e9f879`).
Đúng mục 3 về số câu từng kiểu; 224/245 câu có căn cứ chứa node chưa dùng. **Ngoại lệ mục 3** (user chấp nhận 03/11):
phân bố câu có căn cứ theo văn bản là 3079 105 / 5115 48 / 3626 61 / liên văn bản 31, không "tương đối đều"; báo cáo phải
nêu giới hạn này và báo kết quả theo văn bản. Rà đã làm đủ mục 8: QC, 3 agent ngữ cảnh mới, user duyệt mẫu 60 câu (seed
20261103) và duyệt lại các câu sửa/thay đến khi không còn FIX.

### Cập nhật 04/11/2026 — rà toàn bộ v3 (đã khóa lại, xem trên)

Rà toàn bộ 300 câu của user trên `final-candidate-3` (`review/full-audit-v3/`): 239 ACCEPT, 61 FIX, 0 DROP. Bản khóa ở trên
và cam kết hiện tại bị thay thế, không dùng để chấm. Sửa thành `build/final-candidate-4` (dataset sha256
`dd3fc91646d05a2ac50325d00b8d8f2b127cf4793ff8c242a804cb3e6c634143`): đổi nhãn theo taxonomy khi bằng chứng không đủ cho nhãn
cũ, thay 10 câu cùng mã để giữ đúng mục 3; không nới thêm tính mới. Phân bố văn bản mới: 3079 100 / 5115 52 / 3626 62 /
liên văn bản 31 (vẫn là ngoại lệ đã chấp nhận). Cam kết chỉ ghi lại sau khi user duyệt `review/audit3-fixes/` không còn FIX.
Lượt duyệt đó: 56 ACCEPT, 5 FIX (thiếu câu dẫn nêu hậu quả/thời điểm ở 553, 659, 701, 706, 718). Sửa giữ nhãn thành
`build/final-candidate-5` (dataset sha256 `c188f59c1b0bf72d1d7b6d5cfbc8329528906430a5ff0676b13c419f3912c044`); chờ user duyệt
`review/audit4-fixes/` trước khi ghi cam kết. User ACCEPT 5/5 → khóa lại (mục "Thực hiện" hiện hành ở trên).

## Hệ quả

- Số trên v2.3 vẫn là số phát triển; số báo cáo cuối lấy từ bộ này, chạy Adaptive và hai baseline cùng LLM trả lời/judge.
- Bộ do agent soạn nên văn phong có thể đồng nhất hơn câu người dùng thật; ghi là giới hạn trong báo cáo.
- Mở niêm phong trước khi đóng băng (để tinh chỉnh) làm bộ mất hiệu lực; khi đó phải soạn bộ mới.
