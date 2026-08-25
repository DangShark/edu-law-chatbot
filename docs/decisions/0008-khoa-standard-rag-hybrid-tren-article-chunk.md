# ADR-0008: Khóa Standard RAG hybrid trên chunk cấp Điều

## Trạng thái

Đã chấp thuận.

## Ngày

2026-08-23

## Bối cảnh

T20 phải chọn một baseline Standard RAG trước khi xây Entity Graph. Việc chọn cấu
hình chỉ được dùng development set, không được nhìn benchmark test khoảng 150 câu.
Clean Tree hiện có 1.513 node thuộc đúng ba văn bản, trong đó có 164 node `ARTICLE`.

Pilot đầu tiên chỉ index nội dung cục bộ của node Điều nên nhiều chunk chỉ có tiêu đề.
Cách biểu diễn đó không đủ context để sinh câu trả lời. Pilot cuối vì vậy định nghĩa
chunk cấp Điều là nội dung Điều cộng tất cả Khoản/Điểm con theo thứ tự gốc; Tree và
provenance nguồn không bị sửa.

## Quyết định

1. Standard RAG dùng Qdrant local/on-disk và collection có hai named vector `dense`
   và `lexical`.
2. Dense encoder là
   `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, dimension 384,
   chạy bằng FastEmbed 0.8.0 với mean pooling.
3. Pilot dùng BM25 xác định trong process (`k1=1.5`, `b=0.75`). Index đã khóa dùng
   sparse encoder `Qdrant/bm25` qua FastEmbed; direct report trên chính index này
   xác nhận lại Recall@5 trước khi khóa cấu hình. Fusion dùng weighted RRF với
   trọng số dense 1, lexical 10, `candidateLimit=20`, `topK=5`.
4. Content strategy là `ARTICLE_ONLY` đã aggregate toàn bộ descendants pháp lý.
   Index hiện có 164 point thuộc đúng ba logical document.
5. Không dùng reranker ở baseline v1: token-overlap reranker thử nghiệm không tăng
   Recall@5 và làm giảm MRR; cross-encoder multilingual phù hợp có chi phí/kích thước
   và điều kiện giấy phép không cần thiết cho baseline khóa luận ở giai đoạn này.
6. `configs/retrieval/standard-v1.yaml` là cấu hình khóa. Manifest index lưu hash
   config, clean Tree, content, model và point count để rebuild có thể kiểm chứng.

## Kết quả pilot

Pilot chạy trên 16 câu `GROUNDED_ANSWER` của development set, tuyệt đối không dùng
benchmark test:

| Biến thể cấp Điều | Recall@5 | MRR | Median latency |
| --- | ---: | ---: | ---: |
| Dense | 0,5833 | 0,4969 | 89,47 ms |
| Lexical | 0,6042 | 0,4083 | 1,31 ms |
| RRF 1:1 | 0,7083 | 0,6146 | 90,97 ms |
| Weighted RRF 1:10 | **0,7708** | 0,4990 | 91,06 ms |
| Weighted RRF + token overlap | 0,7708 | 0,4885 | 95,04 ms |

Direct report trên Qdrant index đạt Recall@5 0,7708, MRR 0,4885 và median latency
93,98 ms. Có 13/16 câu lấy được ít nhất một evidence đúng trong top-5; ba ca miss
được giữ nguyên làm giới hạn baseline cho so sánh với Hierarchical RAG.

## Hệ quả

- Baseline đáp ứng RET-STD-001 vì luôn kết hợp dense và lexical; biến thể lexical-only
  không được chọn dù có độ trễ thấp.
- Chưa đạt checkpoint chất lượng cuối: ba direct development case miss top-5 phải
  được Hierarchical RAG xử lý tốt hơn hoặc được phân tích trong báo cáo.
- Model, FastEmbed version và pooling phải được ghi cùng kết quả để tránh thay đổi
  âm thầm khi tái lập thí nghiệm.

## Tài liệu triển khai chính thức

- FastEmbed supported models:
  <https://qdrant.github.io/fastembed/examples/Supported_Models/>
- FastEmbed Getting Started:
  <https://qdrant.github.io/fastembed/Getting%20Started/>
- Qdrant hybrid queries:
  <https://qdrant.tech/documentation/search/hybrid-queries/>
- Qdrant local mode:
  <https://qdrant.tech/documentation/quick-start/>
