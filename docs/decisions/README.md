# Quyết định kiến trúc (ADR) còn hiệu lực

Thư mục này chỉ giữ các ADR mô tả hệ thống hoàn thiện đang đóng băng (`RESEARCH_PROFILE_ENVIRONMENT`, ADR-0120).
Các ADR khác của quá trình phát triển (thí nghiệm đã thay, profile OFF, provider/hạ tầng cũ) nằm trong tag Git
`dev-history-20261113`; số ADR được giữ nguyên nên khi một ADR dưới đây nhắc số không có trong danh sách, đó là
quyết định lịch sử.

| ADR | Nội dung | Vai trò trong hệ thống cuối |
|---|---|---|
| [0001](0001-khoa-pham-vi-corpus-quy-che-dao-tao-dai-hoc.md) | Phạm vi corpus: ba quy chế 3079/2010, 5115/2014, 3626/2022 | Corpus |
| [0002](0002-giu-kien-truc-adaptive-tree-graph-rag.md) | Giữ kiến trúc Adaptive Tree–Graph RAG | Kiến trúc |
| [0035](0035-chuyen-sang-deepseek-v4-1-flash-chinh-thuc.md) | DeepSeek V4.1 Flash cho dựng graph và judge | Dữ liệu offline, chấm điểm |
| [0041](0041-chuyen-sang-aiteamvn-vietnamese-embedding.md) | Dense embedding `AITeamVN/Vietnamese_Embedding` | Nhánh Hybrid |
| [0043](0043-khoi-phuc-adaptive-hybrid-bookrag.md) | Router LLM chọn Hybrid hoặc Hierarchical (BookRAG) | Kiến trúc |
| [0063](0063-empiriolabs-small-model-evaluation-scope.md) | Qwen3.5-4B qua EmpirioLabs cho bước trả lời | Mô hình trả lời |
| [0092](0092-full-source-reviewed-bookrag-graph.md) | Graph BookRAG đã rà toàn bộ theo nguồn | Dữ liệu |
| [0097](0097-remove-training-acd-scope.md) | Bỏ hẳn fine-tune và ACD | Phạm vi |
| [0098](0098-adaptive-bottleneck-remediation.md) | Hybrid theo family Khoản/Điểm (`FAMILY_V1`) | Nhánh Hybrid |
| [0099](0099-article-merge-and-multi-query-hybrid.md) | Gộp Điều ngắn khi trình bày (`ARTICLE_MERGE_V1`) | Nhánh Hybrid |
| [0101](0101-bookrag-graph-usage-and-ranking.md) | Graph làm prior có giới hạn (`GRAPH_PRIOR_V1`) | Nhánh Hierarchical |
| [0104](0104-legal-rule-graph-v1.md) | Legal Rule Graph v1 | Dữ liệu nhánh Hierarchical |
| [0109](0109-bookindex-v3-paper-bookrag.md) | BookIndex v3: Tree + Legal Rule Graph + GT-Link | Nhánh Hierarchical |
| [0112](0112-legal-rule-graph-v2-rule-chain.md) | Graph v3 dựng chuỗi lập luận | Dữ liệu nhánh Hierarchical |
| [0114](0114-branch-separation-hierarchical-tree-graph-link.md) | Phân vai nhánh: Hierarchical duyệt Tree + Graph + Link | Kiến trúc |
| [0115](0115-text-free-hierarchical-retrieval.md) | Hierarchical neo bằng Graph + Tree + Link (`GRAPH_NATIVE_V1`) | Nhánh Hierarchical |
| [0116](0116-graph-concept-layer-and-coverage-context.md) | Lớp khái niệm, quan hệ DEFINES, context theo độ phủ | Nhánh Hierarchical |
| [0117](0117-retrieval-recall-only-node-or-ancestor.md) | Chấm retrieval bằng recall theo node hoặc node cha | Đánh giá |
| [0118](0118-final-report-benchmark-sealed.md) | Nguyên tắc bộ đánh giá cuối soạn ngoài repo (phần bộ niêm phong đã được 0121 thay) | Đánh giá |
| [0119](0119-final-research-configuration-and-metrics.md) | Cấu hình nghiên cứu cuối, app dùng đúng cấu hình đã đo, chỉ số báo cáo | Cấu hình, đánh giá |
| [0120](0120-retrieval-reading-router-v10-1.md) | Router V10.1 đọc câu hỏi + kết quả truy xuất (profile phục vụ đã được 0123 thay bằng V10.1A) | Router |
| [0121](0121-capability-benchmark-and-final-baselines.md) | Benchmark cuối capability-v1 và bốn baseline | Đánh giá |
| [0122](0122-scope-extraction-regex-and-qwen.md) | Phạm vi văn bản: regex và Qwen luôn cùng chạy (`QWEN_ALWAYS_V2`) | Cấu hình đóng băng |
| [0123](0123-router-v10-1a-no-article-rule.md) | Router V10.1A: không nêu Điều nào thì đi Hierarchical | Router (cấu hình đóng băng) |
