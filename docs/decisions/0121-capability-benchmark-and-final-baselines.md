# ADR-0121: Benchmark cuối là capability-v1; baseline cuối là hai nhánh ép của Adaptive, LightRAG và RAPTOR (F26)

Trạng thái: ACCEPTED (user 13/11/2026: baseline, benchmark; sau đó duyệt hướng chấm, khóa bộ và yêu cầu làm bộ chấm). Bộ
câu khóa 13/11/2026 (sha256 `2202fbec…89f0`). Bộ chấm đã triển khai theo
[spec chấm](../specs/capability-v1-scoring-spec.md); user xem lại spec 14/11/2026 và sửa ba điểm (F31.3: nhắc Điều để nói không
áp dụng không bị kiểm ngữ cảnh; ghi rõ Adaptive không hỏi lại; bỏ McNemar và Bonferroni) và chốt bản cuối cùng ngày. Thay phần benchmark cuối của [ADR-0118](0118-final-report-benchmark-sealed.md) và các mục
benchmark/baseline cuối của [ADR-0119](0119-final-research-configuration-and-metrics.md). Không đổi kiến trúc Adaptive, hai
nhánh, router V10.1 ([ADR-0120](0120-retrieval-reading-router-v10-1.md)), corpus hay cây văn bản.

## Bối cảnh

- `final-candidate-10` (265 câu, khóa 08/11) theo taxonomy cũ. Căn cứ của phần lớn câu nằm trong top-5 Hybrid nên bộ này
  không phân biệt được hai nhánh.
- Bộ capability-v1 (300 câu, `D:/KLTN/benchmark-capability-v1/`, ngoài repo) đo từng năng lực T1–T9 và trục ẨN/LỘ. Bộ
  soạn xong 13/11, chưa khóa.
- Baseline HybridRAG-only độc lập (`D:/base_line_KLTN/hybrid_RAG`, T167) đã được đổi dần bước trả lời cho giống Adaptive
  (`GROUNDED_V1`, 10/11). Ép nhánh Hybrid của Adaptive cô lập cùng câu hỏi đó trực tiếp hơn: cùng mọi bước, chỉ bỏ router.

## Quyết định

1. **Hệ thống chính:** Adaptive đóng băng đúng `RESEARCH_PROFILE_ENVIRONMENT` (ADR-0120 + F22.1), không chỉnh thêm.
   *Cập nhật 14/11/2026:* user duyệt sửa trước đóng băng sau smoke F28; profile nay gồm thêm bước phạm vi
   ([ADR-0122](0122-scope-extraction-regex-and-qwen.md)) và router V10.1A ([ADR-0123](0123-router-v10-1a-no-article-rule.md)).
2. **Baseline cuối (4):**
   - ép nhánh `HYBRID_RAG` của Adaptive;
   - ép nhánh `HIERARCHICAL_RAG` của Adaptive;
   - LightRAG (`D:/LightRAG`);
   - RAPTOR (`D:/raptor`).

   Cả năm hệ thống được chấm bằng một bộ chấm chung.
3. **Bỏ HybridRAG-only độc lập** (`D:/base_line_KLTN/hybrid_RAG`) khỏi phép so cuối; ép nhánh Hybrid của Adaptive thay vai trò
   này. Số T167/T167-B/T167-C trên v2.3 là lịch sử phát triển. Checkout và code không xóa nếu user chưa yêu cầu riêng.
4. **Bỏ `final-candidate-10`** khỏi phép đo cuối, không chạy làm bộ phụ. Không sửa
   `data/benchmarks/final-benchmark-v1.commitment.json` hay `D:/KLTN/benchmark-final-sealed/` (hồ sơ đã khóa); việc bỏ được
   ghi ở ADR này.
5. **Benchmark cuối:** capability-v1, 300 câu. Chạy sau khi khóa sha256 và đóng băng hệ thống, mỗi hệ thống đúng một lần.
   Không dùng phiên đã đọc bộ này để tinh chỉnh hệ thống.

## Hệ quả

- Đã làm 13/11: khóa bộ (`data/benchmarks/capability-v1.commitment.json`, `LOCK.json` cạnh bộ câu); bộ chấm chung
  `edu_law_eval.capability` (kiểm offline, chưa chạy live).
- User chốt cách chấm 13/11:
  - chỉ số chính là judge ADR-0119 (citation, reasoning, conclusion; Overall = trung bình), dùng chung cho cả 5 hệ thống;
  - judge nhận thêm danh sách claim REQUIRED (F09), qua profile mới `REQUIRED_CLAIMS_V1`; prompt LEGACY không đổi;
  - T9 chấm 1 khi câu trả lời mang nghĩa không đủ căn cứ, ngược lại 0;
  - bỏ F11, coi đáp án mẫu là đúng.
  Bản chấm theo claim (fullyCorrect) viết trước đó đã bị thay.
- 13/11: chạy thử judge live (43 call) xong; adapter cho 5 hệ thống xong và kiểm offline; mọi hệ thống chỉ nhận
  `question`.
- User chốt 13/11: LightRAG dùng ngữ cảnh 24 000 byte như Adaptive và RAPTOR; dùng index `legal-v1` đã seal, chỉ đổi các khóa
  áp dụng lúc truy vấn (spec mục 10).
- Còn mở (F26): dọn repo, đóng băng, chạy.
- Không dùng End-to-End, CLARIFICATION, OUT_OF_SCOPE của v2.3; Overall/strict giữ như ADR-0119.
