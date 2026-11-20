# Trạng thái hiện tại (20/11/2026)

> **20/11/2026 — HỆ THỐNG ĐÓNG BĂNG `freeze-20261120` (F54.2, lượt chấm cuối cho khóa luận)**: code
> `freeze-20261118-k3` + gỡ Qdrant (profile 39 khóa, prompt và Graph r4e không đổi), test-v2 r3
> `data/benchmarks/test-v2-200.json` (`c93dfdc4…`). Manifest [freeze-20261120](../operations/freeze-20261120.md). **F54.8 (user chốt 20/11): khóa luận dùng LẦN 2** — Adaptive
> 0,863 (recall 0,890, 7,66 call/câu), ép Hybrid 0,802 (0,828; 5,24), ép Hier 0,868 (0,892; 12,44); Adaptive − ép Hybrid
> +0,062 [+0,022; +0,102], recall +0,063 [+0,023; +0,103]; Adaptive − ép Hier −0,005 [−0,040; +0,029] với −4,78 call/câu;
> đánh giá router 0,872. Kết quả chính thức trong Git: [final_result/](../../final_result/README.md). Lần 1, lần 3 và các trung bình chỉ tham khảo.
> F54.7 (lượt cuối): 3 lượt mỗi hệ thống trên freeze. Trung bình 3 lượt: Adaptive 0,855 (recall 0,890, 7,65 call/câu), ép
> Hybrid 0,806 (0,828; 5,18), ép Hier 0,867 (0,901; 12,46); Adaptive − ép Hybrid +0,049 [+0,018; +0,082], Adaptive − ép Hier
> −0,012 [−0,036; +0,010] với −4,81 call/câu. Từng lượt: `output/result/lan-{1,2,3}-freeze-20261120/`. Trước đó, F54.5 (trung bình 2 lượt): Adaptive 0,860 (recall 0,897, 7,71 call/câu),
> ép Hybrid 0,808 (0,828; 5,18), ép Hier 0,867 (0,890; 12,46); Adaptive − ép Hybrid Overall +0,052 [+0,015; +0,090], recall
> +0,069 [+0,035; +0,104]; Adaptive − ép Hier −0,007 [−0,035; +0,021] với −4,75 call/câu. Lượt 1:
> F54.3: Adaptive 0,857 (recall 0,903, 7,75 call/câu), ép Hybrid 0,815 (0,828; 5,12), ép Hier 0,865 (0,889; 12,47),
> router eval 0,858; Adaptive − ép Hybrid recall +0,075 [+0,036; +0,115]. Lỗi nhà cung cấp ở lượt đầu → chạy lại câu lỗi
> (user duyệt), ghép bằng `merge-runs`. Kết quả: `D:/KLTN/test-v2-final-20261120/RESULTS.md`. Không sửa code/data/config
> khi chưa mở băng.

> **19/11/2026 — DỌN `data/` (F54.1, phương án A, user chọn)**: mốc cuối F54 = code `freeze-20261118-k3` + gỡ
> Qdrant, data chính thức `data/benchmarks/test-v2-200.json` (r3). Audit lúc dựng runtime phục vụ và lượt chạy test suite có
> audit xác định file được đọc. 212 mục không ai đọc (4.791 file, 353 MB) đã chuyển sang `D:/KLTN/data-archive-20261119/`
> (giữ đường dẫn, `SHA256SUMS.txt`). Artifact phục vụ không đổi chỗ; test còn đọc artifact cũ thì giữ. Mặc định `--commitment`
> của CLI chấm đổi sang test-v2. Bản đồ dữ liệu: [data/README.md](../../data/README.md). Bước kế: đóng băng (F54.2), chờ user.

> **19/11/2026 (khuya) — test-v2 KHÓA r3 (benchmark chính)**: rà 200 câu bản làm việc (validator 0 FAIL, kiểm máy bổ
> sung, đọc nghĩa 13 lô) → 200/200 ACCEPT, khóa theo điều kiện user. r3 = r2 + errata-02 (sha `c93dfdc4…`); commitment
> repo r3 khai r1 `a96bc53a…`, r2 `654d3b3d…` là bộ cùng câu hỏi. Chấm phát lại 7 thư mục run dưới r3: 0 call, điểm trùng
> từng byte `scores-errata-01` (Adaptive r1 0,857, r2 0,855; ép Hybrid 0,820; ép Hier 0,805; LightRAG 0,647; RAPTOR
> 0,592). Các mục "MỞ KHÓA", "KHÓA r2" bên dưới là lịch sử.

> **19/11/2026 (khuya) — test-v2 MỞ KHÓA** (user): được sửa bộ câu qua plan/todo. Bản khóa cuối r2 (`654d3b3d…`)
> và commitment repo giữ nguyên làm mốc; bộ chấm chỉ nhận đúng byte r2 cho đến khi có phiên bản + commitment mới.
> `authored/test-v2-200.json` và `LOCK.json` (status UNLOCKED) đã bỏ read-only.

> **19/11/2026 — CODE HỆ THỐNG = `freeze-20261118-k3` + GỠ QDRANT** (user chốt, F53.6): `packages/rag_engine` trả về
> tag (profile phục vụ giống từng biến, 39 khóa), chỉ thêm: runtime mở Qdrant local khi Hybrid là ARTICLE_LEGACY
> (FAMILY_V1 phục vụ dùng `vectors.npz`), để các arm chạy song song. Gỡ: cờ C3 (`ADAPTIVE_ROUTER_NO_DIRECT`,
> `NoDirectRoute`), trace gói Hier (`hierarchical_pack.py`) và công cụ đo F49 trong eval_harness (`retrieval_probe.py`,
> `pack_replay.py`, `selection_replay.py`, `cli probe-hierarchical`/`replay-evidence-set`; còn ở commit `696be45`).
> Giữ: errata-01/test-v2 r2 trong eval_harness. Hành vi trả lời giống hai lượt Adaptive live F52/F53.5. Bản lưu trước
> khi trả về: `D:/KLTN/backup-before-freeze-revert-20261119/`. `uv run pytest -q` 3.255 passed; ruff + mypy sạch.

> **19/11/2026 — test-v2 KHÓA r2 (LOCK-R2, user chốt): benchmark chính** = r1 + errata-01, sha `654d3b3d…`
> (`D:/KLTN/benchmark-test-v2/authored/test-v2-200.json`, LOCK.json r2; bản sao `data/benchmarks/test-v2-200.json`).
> r1 `a96bc53a…` chuyển sang `history/lock-r1-20261118/`. Commitment r2 khai r1 là bộ cùng câu hỏi
> (`questionCompatibleDatasets`), nên run/subset làm trên r1 vẫn chấm được. Số chính thức trên r2 = điểm errata-01 bên
> dưới (chấm lại theo r2 phát lại trùng từng byte): Adaptive r1 0,857, r2 0,855; ép Hybrid 0,820; ép Hier 0,805;
> LightRAG 0,647; RAPTOR 0,592. Các mục "test-v2 r1" bên dưới là lịch sử.

> **19/11/2026 — test-v2 ERRATA-01** (rà người 200 câu, REVIEW-02): 21 REJECT phân xử theo corpus, 5 lỗi gold thật
> (test-027, 102, 209, 267, 268; 0 câu hỏi đổi) ghi errata riêng `D:/KLTN/benchmark-test-v2/errata/errata-01.json`, bản
> khóa r1 không đổi. Bộ chấm có `score --errata` (gold-only, giữ sha r1 làm khóa run). Chấm lại output đã có (24 judge,
> 195 câu phát lại trùng điểm cũ): Adaptive r1 0,857 → 0,857, r2 0,857 → 0,855, ép Hybrid 0,818 → 0,820, ép Hier
> 0,805, LightRAG 0,647, RAPTOR 0,592 không đổi; recall mọi hệ thống không đổi; không kết luận F52/F53.5 nào đổi chiều.
> Chi tiết `D:/KLTN/test-v2-runs/analysis-test-v2-200-errata01.md`.

> **19/11/2026 — ADR-0133 (C3) ĐÃ RÚT LẠI** (user chốt sau F53.4): profile phục vụ quay về luật ADR-0132
> (`ADAPTIVE_ROUTER_NO_DIRECT=HIERARCHICAL`); số live tham chiếu là F52 (Overall 0,857 / recall 0,890). Lượt lặp F53.5
> (`adaptive-k3-r2-200`, 1.604 Qwen): live 0,857 / recall 0,899 / 8,02 call; router đổi nhánh 31/200 câu so với F52;
> trung bình hai lượt 0,857 / recall 0,894 / 7,87 call, − ép Hybrid +0,038 [−0,004; +0,081] (recall +0,066 [+0,035;
> +0,101]), − ép Hier +0,052 [+0,006; +0,100].

> **19/11/2026 — (LỊCH SỬ) ADR-0133 (C3) vào profile phục vụ** (user chốt, rút lại cùng ngày): V11 không thấy Điều quyết định thì bỏ phiếu Hybrid
> (`ADAPTIVE_ROUTER_NO_DIRECT=HYBRID_V1`). Đánh giá router test-v2 200: Overall 0,850, − ép Hybrid +0,032 [−0,002;
> +0,067], − ép Hier +0,045 [+0,003; +0,090], recall − ép Hybrid +0,041 [+0,005; +0,082], 7,42 call/câu; dev-100
> 0,913 → 0,903 (1 câu A0). Lượt live C3 200 câu (F53.4, 1.513 Qwen): live Overall 0,858 / recall 0,870 / 7,57 call;
> đánh giá router theo quyết định live 0,830, − ép Hybrid +0,012 [−0,022; +0,046] (recall +0,037 [+0,007; +0,069]),
> − ép Hier +0,025 [−0,016; +0,069] với −4,82 call. Router live lệch luật C3 phát lại 35/200 câu. Số F52 bên dưới là luật cũ.

> **19/11/2026 — test-v2 ĐỦ 200 CÂU (F52, profile ADR-0132, K3 bật)**: Adaptive live Overall 0,857 / recall 0,890 /
> 7,72 call; ép Hybrid 0,818 / 0,828 / 5,14; ép Hier 0,805 / 0,865 / 12,51. Phép so chính là đánh giá router (quyết
> định router của lượt Adaptive áp lên câu trả lời arm ép; user chốt 19/11), báo kèm số live: đánh giá router − ép
> Hybrid recall +0,039 [+0,009; +0,073], Overall +0,018 [−0,020; +0,057]; − ép Hier Overall +0,032 [+0,002; +0,065],
> recall +0,002 [−0,039; +0,041], call −4,69. Chi tiết `tasks/plan.md` F52, số đo
> `D:/KLTN/test-v2-runs/analysis-test-v2-200.txt`. Runtime không mở Qdrant khi Hybrid là FAMILY_V1 (Qdrant chỉ phục vụ
> ARTICLE_LEGACY; F52, chưa commit). Thí nghiệm F49 B1/B2′, F50 rerank, F51 S2 đã đo, không đạt, đã gỡ.

> **18/11/2026 (khuya) — MỞ BĂNG HỆ THỐNG, test-v2 VẪN KHÓA** (F48.4, user quyết): bỏ đóng băng code, profile phục vụ,
> dữ liệu phục vụ và prompt từ tag `freeze-20261118-k3`. Hai tag `freeze-20261118` (K3 tắt, có số test-v2 100 câu
> F48.1) và `freeze-20261118-k3` (K3 bật, chưa đo, F48.3 user dừng) giữ làm mốc tái lập. Bộ test-v2 200 câu vẫn khóa
> r1 (`D:/KLTN/benchmark-test-v2/authored/test-v2-200.json`, sha `a96bc53a…`, commitment
> `data/benchmarks/test-v2.commitment.json`): không sửa câu/gold. Cải tiến hệ thống sau khi có kết quả test-v2 là hợp
> lệ (user + mentor thống nhất, `AGENTS.md`), miễn không hard-code theo câu/gold test. Profile hiện tại: ADR-0132, K3 bật.

> **18/11/2026 (tối) — K3 BẬT LẠI, ĐÓNG BĂNG MỚI `freeze-20261118-k3`** ([manifest](../operations/freeze-20261118-k3.md),
> F48.2, user quyết): profile như `freeze-20261118`, chỉ khác `ADAPTIVE_SELF_CONSISTENCY=USC_K3_V1` (K3 có từ ADR-0119).
> Lượt test-v2 100 câu với K3 tắt (F48.1, `freeze-20261118`): Adaptive 0,867 / 6,83 call, ép Hybrid 0,833 / 5,16, ép
> Hier 0,847 / 10,29; Adaptive − Hybrid +0,033 CI95 [−0,022; +0,094], − Hier +0,020 [−0,032; +0,072]; 0 lỗi. Bước kế:
> đo lại Adaptive + ép Hier với K3 trên cùng 100 câu (F48.3, user dừng trước khi chạy).

> **18/11/2026 — ĐÓNG BĂNG `freeze-20261118`** ([manifest](../operations/freeze-20261118.md)), LỊCH SỬ từ tối 18/11 (thay
> bởi `freeze-20261118-k3`, chỉ khác K3): profile ADR-0132 với K3 tắt, Graph v3 r4e, bộ test-v2 khóa (`a96bc53a…`).
> Lượt test-v2 100 câu của ba hệ thống đã chạy trên bản này (F48.1).

> **18/11/2026 — test-v2 KHÓA r1 + baseline FINAL (F47, user duyệt):** `D:/KLTN/benchmark-test-v2/authored/test-v2-200.json`
> sha `a96bc53a…` (từ byte round-4 đã kiểm), commitment `data/benchmarks/test-v2.commitment.json`. LightRAG/RAPTOR: 100 câu
> mới + 11 câu giữ lại đổi câu hỏi chạy mới, 89 câu giữ lại dùng lại lượt test-v1 (câu hỏi trùng chữ), ghép `merge-runs`.
> **LightRAG 0,647** (Macro 0,637), **RAPTOR 0,592** (Macro 0,575), Δ +0,055 CI95 [−0,002; +0,111]; recall căn cứ
> 0,743 / 0,606 (Δ +0,137, CI dương). Báo cáo `D:/KLTN/test-v2-scores/comparison-baselines-test-v2.md`. Adaptive và hai
> arm ép nhánh chưa chạy trên test-v2.

> **18/11/2026 — PROFILE PHỤC VỤ ĐỔI ([ADR-0132](../decisions/0132-router-v14-ensemble-6kb-graph-r4e.md), user chốt):**
> router `V14_ENSEMBLE` (V11_BINARY ∪ V13_TOC, 2 call song song), ngữ cảnh 6 KB, Graph v3 r4e, F46.2 `BOTH_V1` +
> F46.3 `KEEP_V1`, K3 tắt lúc chốt (F45.12: −0,010 trong nhiễu, −2,1 call/câu ở Hier; bật lại tối 18/11, xem đầu trang). Đo trước khi chốt (dev-100, mô phỏng từ arm ép 6 KB): V14 0,947 / 0,903 hai lần (TB 0,925),
> ~7,0 call/câu, so với ép Hybrid 0,877 / 4,4 và ép Hier 0,897 / 11,4; capability-v1 bắt 33/47 câu Hybrid thiếu căn
> cứ (V11 28–29). Số dev lạc quan (router chọn trên dev); F46.2/F46.3 chưa đo live. F46.1: user giữ r4e (cạnh r4a do
> user tự soạn từ quy chế; trùng gold là trùng hợp), không tách báo cáo. Adaptive/ép Hybrid/ép Hier 6 KB, LightRAG/RAPTOR
> 24 KB (user chốt). Code chưa commit.

> **18/11/2026 — F45.6 dev-100 ở 6 KB (một lượt):** Adaptive + router V11_BINARY Overall 0,890, 5,85 call/câu, 53 s,
> 22,7 nghìn token prompt; ép Hier 0,897 / 11,39 / 107 s / 45,4 nghìn; ép Hybrid 0,877 / 4,41 / 60 s / 17,2 nghìn;
> Adaptive + V10.1A 0,863 / 7,96. V11 ≈ ép Hier với khoảng nửa chi phí; hơn ép Hybrid +0,013 CI95 [−0,045; +0,069]
> (chưa ý nghĩa). LightRAG/RAPTOR (24 KB) thấp hơn V11 0,31/0,27 (có ý nghĩa). Chưa promote; chờ user.
> Phân tích: `D:/KLTN/dev100-f44/analysis-f45-6kb.md`.

> **17/11/2026 (sau) — F45, [ADR-0131](../decisions/0131-cost-quality-criterion-and-branch-contract.md) (user chốt):**
> tiêu chí = chất lượng theo chi phí (call, thời gian, kích thước ngữ cảnh). **Profile phục vụ đổi:** B4 chỉ áp cho
> nhánh Hierarchical (`ADAPTIVE_STRUCTURAL_PACKING=HIERARCHICAL_V1`; `V1` = mọi nhánh là đường quay về). Router
> `V11_BINARY` (thí nghiệm, phục vụ vẫn `V10_1A`) và log router/planner/mồi/nguồn (`traces.jsonl`) đã có code + test,
> chưa commit. F44.5 live 5 câu COUNTERFACTUAL: Overall 0,067 → 0,800. Ngân sách ngữ cảnh chọn sau quét offline
> (đang chạy); LightRAG/RAPTOR giữ 24 KB. Số dev-100 cấu hình E là hồ sơ; sẽ đo lại ba hệ thống theo cấu hình mới.

> **17/11/2026 — USER MỞ ĐÓNG BĂNG hệ thống và dữ liệu** để sửa sau phân tích dev-100 (F44): `freeze-20261116` và
> `freeze-20261116-graph` chỉ còn là hồ sơ của các lượt đã chạy; số test-v1 cũ đo trên bản đó. dev-100 là bộ dev (F43),
> số cuối lấy từ test-v2. **F44.5 đã sửa (code + test, chưa đo live):** câu COUNTERFACTUAL ("Em khóa 2016 …? Nếu theo
> Quy chế 2022 thì sao?") trước chỉ truy xuất quy chế được nêu tên; nay giữ cả quy chế theo khóa
> (`question_scope._retrieval_scope`, chế độ COMPARE). Chỉ 12/522 câu benchmark đổi phạm vi (đúng 12 câu COUNTERFACTUAL
> test-v1); kiểm offline 0 call: 5/5 câu dev đủ căn cứ cả hai quy chế trong evidence Hybrid. Phân tích F44:
> `D:/KLTN/test-v1-subset100/analysis-branch-disagreements.md`, `analysis-retrieval-difficulty.md`.

> **17/11/2026 — F41, baseline FINAL trên đủ 200 câu test-v1 r5:** chạy nốt 100 câu còn lại (`remaining-100.json`), ghép
> bằng `capability.cli merge-runs`, chấm 200 câu (100 câu cũ phát lại journal, điểm không đổi). **LightRAG 0,592**
> (Macro 0,573), **RAPTOR 0,615** (Macro 0,594), Δ −0,023 CI95 [−0,091; +0,045]. Recall căn cứ cuối LightRAG 0,743,
> RAPTOR 0,672 (Δ +0,070 CI95 [+0,006; +0,133]). RAPTOR có 77 câu đọc lại citation (nếu = 0: 0,395). Báo cáo:
> `D:/KLTN/test-v1-subset100/comparison-baselines-final.md`. Adaptive và hai arm ép nhánh chưa chạy trên test-v1.

> **16/11/2026 — F41, Adaptive trên cùng 100 câu test-v1 (user yêu cầu):** bản khóa `freeze-20261116` (cấu hình E,
> graph r4b), 100/100 câu, 0 lỗi, 7,9 call Qwen/câu. Cùng bộ chấm: **Adaptive Overall 0,893** (Macro 0,886), recall căn
> cứ 0,957, strict 0,860; hơn LightRAG +0,317 (CI95 [+0,232; +0,403]) và RAPTOR +0,273 ([+0,184; +0,362]). Điểm yếu:
> so hai quy chế (A6/COMPARE 0,641) và giả định trái thực tế (COUNTERFACTUAL, n=5). Ép Hybrid (F41.H) cùng 100 câu:
> **0,853**, recall 0,968; Adaptive − ép Hybrid +0,040, CI95 [−0,007; +0,092] (chưa có ý nghĩa), phần chênh nằm ở các
> câu cả hai cùng đi Hybrid với cùng ngữ cảnh (nhiễu sinh). Ép Hierarchical (F41.R, 17/11): **0,890**, recall 0,951,
> 12,2 call/câu; Adaptive − ép Hier +0,003 [−0,050; +0,056]. Oracle hai arm 0,930; router chọn đúng 5/17 câu có nhánh
> tốt hơn. Chưa chạy 100 câu còn lại. So sánh: `D:/KLTN/test-v1-subset100/comparison-adaptive.md`,
> `analysis-three-arms.md`.

> **16/11/2026 — F40, baseline trên 100 câu test-v1 r5 (user yêu cầu):** tập con phân tầng 100 câu
> (`D:/KLTN/test-v1-subset100/subset-100.json`, sha `dd30b8f9…`, đủ 15 tầng topology × operation, 15 cặp). Cùng bộ chấm,
> ngữ cảnh 24 KB: **LightRAG Overall 0,577** (Macro 0,583), **RAPTOR 0,620** (Macro 0,604); Δ −0,043, CI95
> [−0,145; +0,061]. RAPTOR: 44 câu chỉ lệch nhãn citation được đọc lại từ `rawAnswer` (user chọn; nếu tính = 0 thì
> 0,383). LightRAG: sửa bug trần 24 KB không có hiệu lực (prompt ~73 KB, F40.5) rồi chạy lại; lượt ~73 KB (0,613) chỉ là
> hồ sơ. Chưa chạy Adaptive và hai arm ép nhánh trên tập này; 100 câu còn lại chưa chạy. So sánh:
> `D:/KLTN/test-v1-subset100/comparison-baselines.md`.

> **16/11/2026 (cuối ngày) — USER CHỐT CẤU HÌNH ([ADR-0130](../decisions/0130-configuration-e-promoted.md)):** cấu hình E là
> cấu hình chính thức: profile phục vụ bật F38.1 (`ADAPTIVE_RETRIEVAL_QUERY=APPLICABILITY_STRIPPED_V1`), F38.2
> (`ADAPTIVE_HIER_TEXT_SEEDS=HYBRID_SEEDS_V1`), B4 (`ADAPTIVE_STRUCTURAL_PACKING=V1`); F38.5, calculator, conditional
> fallback đã đo, không promote — code gỡ khỏi main, giữ ở tag cục bộ `dev-history-20261116`. Router V10.1A, model `qwen3-5-4b`, 24 KB, Graph v3 r4b không đổi; áp như nhau cho Adaptive, ép
> Hybrid, ép Hierarchical. User chấp nhận trần bước sinh; giữ r4b và công bố 31 cạnh `report_quan_he.md` soạn từ chú
> thích bộ dev (F38.10). Sửa kèm: `config_sha256` chỉ băm cấu hình (F39.2). test-v1 đã khóa r4
> **r5** (user chốt 16/11: `D:/KLTN/benchmark-test-v1/authored/test-v1-200.json` sha256
> `b22e6d4e35ab42f74857abaefc3350bc3cf607f048be174f461f2f41144fcb88`; r1–r4 là lịch sử). Đã xong: dọn hệ thống, bộ
> chấm test-v1 (F34.4), chạy lại 50 câu dev sau dọn (Overall 0,813 vs 0,860, recall 0,978 không đổi; user coi là không
> đổi) và **đóng băng `freeze-20261116`** ([manifest](../operations/freeze-20261116.md), thay `freeze-20261114`). Bộ
> chấm F40 (lọc câu, ghép lượt chạy lại) và baseline LightRAG/RAPTOR bổ sung vào vùng khóa khi F40 xong. Bước kế: user
> duyệt ngân sách lượt test-v1.

> **15/11/2026 — F37/F38:** đã so ba hệ thống trên 100 câu dev (bỏ T7/T8: Adaptive 0,804, ép Hybrid 0,796, ép
> Hierarchical 0,776; `D:/KLTN/capability-v1-subset100/score-hier/comparison-3way.md`). User duyệt F38.1–F38.5
> ([ADR-0127](../decisions/0127-f38-retrieval-graph-and-condition-fixes.md)); code + test xong cho F38.1/F38.2/F38.5 và
> bước trích cạnh graph F38.4 (chưa chạy live); F38.3 dùng B4 có sẵn. Mọi flag mới OFF; cấu hình phục vụ không đổi.
> Chờ user duyệt ngân sách đo live và ngân sách DeepSeek cho F38.4.
>
> **15/11/2026 (sau) — user:** bỏ T7/T8 khỏi mọi phép đo ([ADR-0128](../decisions/0128-drop-t7-t8-from-evaluation.md));
> F35.4 chấm 81 câu (96 câu đã chạy trừ T7/T8); duyệt F38.4 trích cạnh graph, trần 300 call DeepSeek (đang chạy,
> `data/reports/f38-legal-rule-graph-pairs/`). Lượt đo A/B/D của F38 chưa duyệt. Graph ứng viên r4a
> (`data/indexes/legal-rule-graph-v3-curated-r4a-20261115/`, r3 + 20 cạnh user đã kiểm) đã tạo, chưa phục vụ; r3 vẫn mặc định.
>
> **16/11/2026 — F38.4/F38.6:** cạnh DeepSeek (472 cạnh mới) audit 43/60 = 0,717 < 0,90 → KHÔNG publish r4; r4a chưa
> phục vụ, r3 mặc định. Đo 50 câu: ép Hier + F38.1/F38.2/B4 (A, 2 lần) 0,873 TB, so Adaptive 14/11 +0,073 CI95
> [+0,010; +0,143], ép Hier r2 +0,093, ngang Fallback F35.4 (−0,007). Gói Adaptive + F38.5 + calculator (B) 0,793, không hơn
> Adaptive 14/11, kém Fallback −0,088 CI95 [−0,177; −0,014]; trên câu B đi Hier, B 0,741 so với A 0,821 dù đủ căn cứ →
> F38.5/calculator chưa giúp bước sinh. Chưa promote; D (graph) chờ user chọn r4a hay bỏ.
>
> **16/11/2026 — F38.7 (lượt E):** Adaptive + F38.1/F38.2/B4, graph r4b, 50 câu: 0,860, recall căn cứ 0,978,
> 8,1 Qwen/câu (rẻ nhất). So Adaptive 14/11 +0,060 CI95 [−0,033; +0,160], so A −0,013, so Fallback −0,020 — chưa có
> khác biệt ý nghĩa. Chưa promote. Phân tích router (F38.8, offline): 6/7 điểm E mất nằm ở câu đã đủ căn cứ (bước
> sinh), router không phải nguyên nhân chính; đề xuất giữ V10.1A.
>
> **16/11/2026 (sau) — graph ĐÓNG BĂNG:** user bỏ cạnh DeepSeek; Graph v3 phục vụ nay là **r4b**
> (`data/indexes/legal-rule-graph-v3-curated-r4b-20261116/`) = r3 + 20 cạnh `VNU_node_relations.md` + 31 cạnh
> `report_quan_he.md` = 1.724 cạnh ([ADR-0129](../decisions/0129-frozen-graph-v3-r4b.md)); Tree/LRG v1/GT-Link/aliases/
> equivalence giữ r3. Bộ Tree–Graph–Link đóng băng cho dev/test: [freeze-20261116-graph](../operations/freeze-20261116-graph.md).
> Router V10.1A nạp graph này chỉ để ghi trace, không dùng khi chọn nhánh. Các lượt trước 16/11 đo trên r3.

> **15/11/2026 — user mở khóa:** hệ thống và benchmark capability-v1 KHÔNG còn đóng băng (mentor góp ý cần chỉnh
> sửa). Tag/manifest `freeze-20261114` chỉ còn là hồ sơ lịch sử; các mục "đóng băng", "không tinh chỉnh thêm" và
> "bước kế" bên dưới là trạng thái 14/11, đã bị thay. Kết quả đã đo trước khi sửa: Adaptive trên 300 câu Overall
> 0.720 (Macro 0.682); so nhanh 100 câu phân tầng: Adaptive 0.700, ép Hybrid 0.700 (Δ 0.000, CI95 [−0.053, 0.054]).
> Run ép Hybrid đầy đủ dừng ở 58/300; ép Hierarchical, LightRAG, RAPTOR chưa chạy trên capability-v1. Sau khi sửa,
> số đo trên capability-v1 không còn là tập held-out.
>
> **15/11/2026 — user chốt (F34.1d):** capability-v1 là bộ **dev**; số cuối lấy từ bộ held-out mới `test-v1` (~200 câu,
> taxonomy 4 trục, NEW_SOURCE ≥ 50%, bỏ loại phủ toàn cục), soạn theo `D:/KLTN/benchmark-test-v1/AUTHORING_GUIDE.md`,
> chưa soạn. Conditional Fallback và sửa bước sinh đang chờ user chọn (xem F34 trong `tasks/plan.md`).
>
> **16/11/2026 — `test-v1` ĐÃ KHÓA r5 (bản hiện hành):** 200 câu, `D:/KLTN/benchmark-test-v1/authored/test-v1-200.json`,
> sha256 `b22e6d4e35ab42f74857abaefc3350bc3cf607f048be174f461f2f41144fcb88`. Đối soát lại đủ 200 câu: 200 ACCEPT / 0 FIX. NEW_SOURCE 121, OVERRIDE 11,
> APPLY 72. Chưa chạy hệ thống nào. Trước khi chạy cần F34.4 (bộ chấm cho schema test-v1, áp `a0Scoring`, bỏ qua claim
> OPTIONAL).
>
> **16/11/2026 (sau) — `test-v1` mở lại khóa r4 (ĐÃ XONG bằng khóa r5):** đối soát lại r4 cho 194 ACCEPT / 6 FIX
> MINOR (chỉ khai báo `usesFacts`/`usesCalculations`); cả 200 đáp án đúng. Vòng 12 sửa 7 câu (thêm 193 cùng lỗi);
> validator 0 FAIL. Chờ GPT kiểm 7 câu rồi khóa r5. r4 ở `history/lock-r4-20261116-superseded/`. Chưa chạy hệ thống nào.
>
> **16/11/2026 — `test-v1` ĐÃ KHÓA r4 (ĐÃ THAY, xem trên):** 200 câu, `D:/KLTN/benchmark-test-v1/authored/test-v1-200.json`,
> sha256 `4116e4e534faada9413a6ae5b8364338a39e24037508357b9fbe07e9f5f21f61`. Kiểm GPT 6.1 sol vòng 1–11 (không mù), lượt rà của user, lượt rà bản r2 và đối soát cuối r3.
> NEW_SOURCE 121, OVERRIDE 11, APPLY 72. Chưa chạy hệ thống nào. Trước khi chạy cần F34.4 (bộ chấm cho schema test-v1,
> áp `a0Scoring`, bỏ qua claim OPTIONAL).
>
> **16/11/2026 — `test-v1` mở lại khóa r3 (ĐÃ XONG bằng khóa r4):** đối soát cuối r3 cho 158 ACCEPT / 42 FIX.
> Chưa hệ thống nào chạy trên r3. Bản r3 giữ ở `D:/KLTN/benchmark-test-v1/history/lock-r3-20261115-superseded/`.
> Vòng 10 (`drafts/patch_round10.py`) sửa 43 câu; validator 0 FAIL, NEW_SOURCE 121, OVERRIDE 11, APPLY 72.
> GPT vòng 10: 41 ACCEPT / 2 FIX MINOR. Vòng 11 sửa `usesFacts` ở 143/144/189. Chờ GPT kiểm 3 câu rồi khóa r4.
>
> **15/11/2026 — `test-v1` ĐÃ KHÓA r3 (ĐÃ THAY 16/11, xem trên):** 200 câu, `D:/KLTN/benchmark-test-v1/authored/test-v1-200.json`,
> sha256 `ea2d330426929f68389a8a9ee44a7dab22b5c3ac247358a6a17fa68deaa1b087`. Kiểm GPT 6.1 sol vòng 1–9 (không mù), lượt rà của user và lượt rà bản khóa r2. Chưa chạy hệ thống nào.
> Trước khi chạy cần mở rộng bộ chấm `edu_law_eval.capability` cho schema test-v1 (áp quy ước chấm A0 `a0Scoring`, bỏ qua
> claim OPTIONAL).
>
> **15/11/2026 (sau) — `test-v1` mở lại khóa r2 (vòng 7–9, ĐÃ XONG bằng khóa r3):** lượt rà bản khóa tìm lỗi quy ước độ mới A0 và
> một số nhãn/claim; chưa chạy hệ thống nào. Bản r2 bên dưới đã bị thay, giữ ở
> `D:/KLTN/benchmark-test-v1/history/lock-r2-20261115-superseded/`. Vòng 7 đã áp (200 câu, validator 0 FAIL,
> NEW_SOURCE 121). GPT vòng 7: 10 ACCEPT / 3 FIX; vòng 8 sửa 3 FIX và các câu cùng lỗi (18 câu); GPT vòng 8: 16 ACCEPT /
> 2 FIX; vòng 9 sửa 121/122 và 134; chờ GPT kiểm 3 câu rồi khóa r3.
>
> **15/11/2026 — `test-v1` khóa r2 (ĐÃ THAY):** 200 câu, `D:/KLTN/benchmark-test-v1/authored/test-v1-200.json`,
> sha256 `fd071671c0cb92e176c5255ca3700fe427e1db0bb2fa7e0185af47fc36b0134d`. Quy ước A4 cấp Điều/khoản do user xác nhận.
> Kiểm 6 vòng GPT 6.1 sol (không mù) và một lượt rà của user. Chưa chạy hệ thống nào. Trước khi chạy cần mở rộng bộ chấm
> `edu_law_eval.capability` cho schema test-v1.
>
> **15/11/2026 (sau) — `test-v1` MỞ LẠI KHÓA r1 (F34.3f, đã xong bằng khóa r2):** user rà trước khi chạy (15 câu, cân A4/A5). Bản khóa r1 bên dưới
> đã bị thay, giữ làm lịch sử ở `D:/KLTN/benchmark-test-v1/history/lock-r1-20261115-superseded/`. Vòng 5 đã áp (200 câu,
> validator 0 FAIL); chờ kiểm 15 câu mới/sửa rồi khóa r2. Chưa chạy hệ thống nào.
>
> **15/11/2026 — `test-v1` khóa r1 (F34.3, ĐÃ THAY):** 200 câu, `D:/KLTN/benchmark-test-v1/authored/test-v1-200.json`, sha256
> `2fb0db5f758545281b51b95bbe94efb7865620b09be635f6bef51f2cb8c6222f`. `LOCK.json` ghi số câu theo ô/trục/quy chế,
> lịch sử 4 vòng kiểm (GPT 6.1 sol, không mù) và giới hạn đã biết. Chưa chạy hệ thống nào trên bộ này. Trước khi chạy
> cần mở rộng bộ chấm `edu_law_eval.capability` cho schema test-v1.

## Hệ thống

- Hệ thống chính: Adaptive Tree–Graph RAG, cấu hình đóng băng `RESEARCH_PROFILE_ENVIRONMENT`
  ([ADR-0120](../decisions/0120-retrieval-reading-router-v10-1.md) + sửa nhận năm nhập học F22.1) cộng bước phạm vi
  văn bản regex + Qwen luôn cùng chạy (`QWEN_ALWAYS_V2`, [ADR-0122](../decisions/0122-scope-extraction-regex-and-qwen.md),
  14/11, sửa hai lỗi smoke F28.1) và router V10.1A ([ADR-0123](../decisions/0123-router-v10-1a-no-article-rule.md), 14/11:
  router không nêu Điều nào thì đi Hierarchical). Không tinh chỉnh thêm trước lượt chạy cuối.
- App (`apps/api`, `apps/web`) chạy đúng cấu hình này; mô tả trong
  [system-overview](../architecture/system-overview.md).

## Đánh giá cuối

- Benchmark **capability-v1**: 300 câu, khóa 13/11/2026 (sha256 `2202fbec…89f0`), nằm ngoài repo;
  commitment ở [data/benchmarks](../../data/benchmarks/README.md).
- Hệ thống so sánh: Adaptive, ép nhánh Hybrid, ép nhánh Hierarchical, LightRAG, RAPTOR
  ([ADR-0121](../decisions/0121-capability-benchmark-and-final-baselines.md)).
- Bộ chấm chung `edu_law_eval.capability` đã viết và kiểm offline; judge live đã chạy thử 43 call (JSON hợp lệ 100%);
  adapter cho cả năm hệ thống đã viết và kiểm offline.
- Chưa chạy hệ thống nào trên bộ capability-v1.

## Bước kế

1. ~~Đóng băng~~: xong 14/11/2026, tag `freeze-20261114`, [manifest](../operations/freeze-20261114.md); LightRAG và
   RAPTOR đóng băng tại máy (commit + tag cục bộ, không push), [biên nhận](../operations/freeze-20261114-baselines.md).
2. Chạy năm hệ thống đúng một lần trên bộ khóa, chấm bằng bộ chấm chung.
3. Ghi kết quả vào khóa luận.

## Dọn repo 13/11/2026

Lịch sử phát triển (harness thí nghiệm T140–T167, ADR lịch sử, nhật ký đo, bộ v2.x) nằm trong tag Git
`dev-history-20261113`; dữ liệu cục bộ đi kèm (thư mục `tmp/`, bản scan bộ cũ) được chuyển sang kho ngoài repo có
manifest sha256. Receipt: [repo-cleanup-20261113](../operations/repo-cleanup-20261113.md).

## Dọn repo 14/11/2026 (F30)

Mã thí nghiệm F28/F29 không chạy trong bản phục vụ (router V10.2/V10.2B, các biến thể bước phạm vi, công cụ đo và bộ
`scope-probe`) nằm trong tag Git `dev-history-20261114`; biên nhận `tmp/` F26–F29 ở `D:/archive-KLTN/edu-law-chatbot-dev-20261114/` có manifest sha256. Receipt:
[repo-cleanup-20261114](../operations/repo-cleanup-20261114.md).
